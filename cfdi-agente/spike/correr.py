"""Spike T-1 (chat con memoria): 5 conversaciones de 2 turnos con el reescritor; escribe spike/resultados.md.

Uso, desde cfdi-agente/ con cfdi-mcp corriendo:
  CFDI_REGISTRO=registro.jsonl uv run --env-file .env python spike/correr.py                # ronda 1
  CFDI_REGISTRO=registro.jsonl uv run --env-file .env python spike/correr.py --seguimientos  # ronda 2
La ronda 1 corre los turnos 1 (tal cual) y los guarda en spike/primeros.json; --seguimientos los reutiliza y
repite solo reescritor + agente en los seguimientos.
"""
import argparse
import asyncio
import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import yaml

from cfdi_agente import reescritor  # desde T-3 vive en src/; las rondas 1 y 2 guardan su prompt en resultados.md
from cfdi_agente import preguntar

AQUI = Path(__file__).resolve().parent
CONVERSACIONES = AQUI / "conversaciones.yaml"
PRIMEROS = AQUI / "primeros.json"
RESULTADOS = AQUI / "resultados.md"
# Precio supuesto de gpt-5.4-mini (pre-revisión del 2026-11-02, sin confirmar), US$ por millón de tokens.
PRECIO = {"entrada": 0.75, "salida": 4.50}
GASTO = {"entrada": 0, "salida": 0}  # tokens pagados en esta ronda: agente + reescritor


def costo(tokens) -> float:
    """US$ de unos tokens {entrada, salida} con PRECIO."""
    return (tokens["entrada"] * PRECIO["entrada"] + tokens["salida"] * PRECIO["salida"]) / 1_000_000


def sumar(tokens):
    """Suma los tokens de una llamada al gasto de la ronda."""
    GASTO["entrada"] += tokens["entrada"]
    GASTO["salida"] += tokens["salida"]


async def responder(ag, url, pregunta):
    """preguntar.responder, sumando sus tokens al gasto."""
    e = await preguntar.responder(ag, url, pregunta)
    sumar(e.tokens)
    return e


def sale(c, e) -> str:
    """¿Salió lo esperado? Sin esperados: no_encontrado; con esperados: alguno en recuperados."""
    if not c["esperados"]:
        return "sí" if e.respuesta.tipo == "no_encontrado" else "no"
    return "sí" if set(c["esperados"]) & set(e.recuperados) else "no"


async def primer_turno(ag, url, c) -> dict:
    """El turno 1, tal cual al agente; si pide un tipo1 y no sale, se repite una sola vez."""
    e = await responder(ag, url, c["turno1"])
    repetido = False
    if c.get("tipo1") and e.respuesta.tipo != c["tipo1"]:
        print(f"{c['id']} · turno 1 · salió {e.respuesta.tipo}, se esperaba {c['tipo1']}: se repite una vez", flush=True)
        e, repetido = await responder(ag, url, c["turno1"]), True
    print(f"{c['id']} · turno 1 · {e.respuesta.tipo} · tokens: {e.tokens['entrada']} + {e.tokens['salida']}", flush=True)
    return {"pregunta": c["turno1"], "respuesta": asdict(e.respuesta), "repetido": repetido}


async def seguimiento(ag, url, rees, c, primero) -> dict:
    """Reescritor (ve la pregunta, tipo y texto del turno 1) y luego el agente con la pregunta reescrita."""
    reescrita, tokens = await reescritor.reescribir(rees, [(primero["pregunta"], primero["respuesta"])],
                                                    c["seguimiento"])
    sumar(tokens)
    e = await responder(ag, url, reescrita)
    print(f"{c['id']} · seguimiento · reescrita: {reescrita} · {e.respuesta.tipo} · esperado: {sale(c, e)} · "
          f"reescritor: {tokens['entrada']} + {tokens['salida']}", flush=True)
    return {"c": c, "reescrita": reescrita, "tokens": tokens, "e": e}


def encabezado() -> str:
    """Título, pregunta del spike y regla de decisión."""
    return "\n".join([
        "# Spike T-1 (chat con memoria) — resultados",
        "",
        "**Pregunta:** ¿la reescritura convierte los seguimientos del MVP (PRD › 7.3) en una pregunta completa que "
        "recupera el fragmento correcto, y deja intactos la primera pregunta y el cambio de tema?",
        "",
        "**Regla:** reescritura (enfoque A) si en ≥ 4 de 5 la pregunta reescrita queda bien según el autor y sale lo "
        "esperado (un id esperado en `recuperados`; `no_encontrado` en el de nómina); si no, se ajusta una vez el "
        "prompt del reescritor y se repiten los seguimientos; si sigue fallando → historial al agente (enfoque B).",
        "",
        "El turno 1 va al agente tal cual (sin reescritor). `recuperados` = los del registro JSONL de esa ejecución.",
        "",
        "Conversaciones: `cfdi-agente/spike/conversaciones.yaml` · turnos 1: `cfdi-agente/spike/primeros.json`",
        "",
    ])


def ronda(n, ag, rees, primeros, filas) -> str:
    """La sección de una ronda: tablas AC-3 y AC-5 y una subsección por conversación."""
    razonamiento = (ag.model_settings or {}).get("thinking", "el del modelo")
    lineas = [
        f"## Ronda {n} · {datetime.now():%Y-%m-%d %H:%M}",
        "",
        f"Agente: {ag.model.model_name} · razonamiento: {razonamiento} · reescritor: {rees.model.model_name}, "
        "sin razonamiento",
        "",
        "Prompt del reescritor:",
        "",
        "```text",
        reescritor.PROMPT.rstrip(),
        "```",
        "",
        "| # | caso | seguimiento escrito | reescrita | tipo | recuperados | ¿esperado? | revisión |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for f in filas:
        c, e = f["c"], f["e"]
        rec = ", ".join(f"`{i}`" for i in e.recuperados) or "—"
        lineas.append(f"| {c['id']} | {c['caso']} | {c['seguimiento']} | {f['reescrita']} | {e.respuesta.tipo} | "
                      f"{rec} | {sale(c, e)} | pendiente |")
    lineas += ["", "| # | reescritor: tokens entrada | tokens salida | US$ |", "|---|---|---|---|"]
    for f in filas:
        t = f["tokens"]
        lineas.append(f"| {f['c']['id']} | {t['entrada']} | {t['salida']} | {costo(t):.5f} |")
    prom = {k: sum(f["tokens"][k] for f in filas) / len(filas) for k in ("entrada", "salida")}
    lineas += [
        "",
        f"Promedio por seguimiento: {prom['entrada']:.0f} + {prom['salida']:.0f} tokens ≈ US${costo(prom):.5f} "
        "(precio supuesto: US$0.75/M de entrada, US$4.50/M de salida; sin confirmar).",
        "",
        f"Gasto de la ronda (agente + reescritor): {GASTO['entrada']} + {GASTO['salida']} tokens ≈ "
        f"US${costo(GASTO):.4f}.",
        "",
    ]
    for f in filas:
        c, e = f["c"], f["e"]
        p = primeros[str(c["id"])]
        r = p["respuesta"]
        lineas += [f"### {c['id']} · {c['caso']}", "", f"**Turno 1:** {p['pregunta']}", "", f"[{r['tipo']}] {r['texto']}", ""]
        if p.get("repetido"):
            lineas += ["(el turno 1 se repitió una vez)", ""]
        if c.get("tipo1") and r["tipo"] != c["tipo1"]:
            lineas += [f"tipo1 esperado: {c['tipo1']} · salió: {r['tipo']}", ""]
        lineas += [
            f"**Seguimiento escrito:** {c['seguimiento']}", "",
            f"**Reescrita esperada (autor):** {c['reescrita']}", "",
            f"**Reescrita:** {f['reescrita']}", "",
        ]
        if c["caso"] == "tema":
            igual = "sí" if f["reescrita"] == c["seguimiento"].strip() else "no"
            lineas += [f"**Igual a la escrita:** {igual}", ""]
        lineas += [
            f"**Ids esperados:** {', '.join(c['esperados']) or '— (espera no_encontrado)'}", "",
            "**Agente:**", "", preguntar.mostrar(e.respuesta), "",
            "**Revisión:** pendiente", "",
        ]
    return "\n".join(lineas)


async def correr(solo_seguimientos):
    """Ronda 1 (turnos 1 + seguimientos) o ronda n (solo seguimientos, con los turnos 1 guardados)."""
    conversaciones = yaml.safe_load(CONVERSACIONES.read_text(encoding="utf-8"))
    ag, url = preguntar.desde_entorno()
    rees = reescritor.crear(os.environ.get("CFDI_MODELO", preguntar.MODELO))
    if solo_seguimientos:
        primeros = json.loads(PRIMEROS.read_text(encoding="utf-8"))
    else:
        primeros = {str(c["id"]): await primer_turno(ag, url, c) for c in conversaciones}
        PRIMEROS.write_text(json.dumps(primeros, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    filas = [await seguimiento(ag, url, rees, c, primeros[str(c["id"])]) for c in conversaciones]
    if solo_seguimientos:
        previo = RESULTADOS.read_text(encoding="utf-8")
        n = previo.count("\n## Ronda ") + 1
        RESULTADOS.write_text(previo.rstrip() + "\n\n" + ronda(n, ag, rees, primeros, filas), encoding="utf-8")
    else:
        RESULTADOS.write_text(encabezado() + "\n" + ronda(1, ag, rees, primeros, filas), encoding="utf-8")
    print(f"Resultados: {RESULTADOS} · gasto de la ronda: {GASTO['entrada']} + {GASTO['salida']} tokens ≈ "
          f"US${costo(GASTO):.2f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seguimientos", action="store_true",
                    help="repetir solo reescritor + agente en los seguimientos, con los turnos 1 de primeros.json")
    args = ap.parse_args()
    if not os.environ.get("CFDI_REGISTRO"):
        ap.error("enciende el registro: CFDI_REGISTRO=registro.jsonl uv run --env-file .env python spike/correr.py")
    if args.seguimientos and not (PRIMEROS.exists() and RESULTADOS.exists()):
        ap.error("--seguimientos necesita spike/primeros.json y spike/resultados.md de la ronda 1")
    try:
        asyncio.run(correr(args.seguimientos))
    except ConnectionError as e:
        raise SystemExit(str(e)) from e  # a stderr, código 1


if __name__ == "__main__":
    main()
