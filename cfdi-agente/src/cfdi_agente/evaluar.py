"""Runner de evaluación: corre preguntas.yaml con el agente y deja un Markdown para la revisión pasa/falla.

Uso: uv run --env-file .env python -m cfdi_agente.evaluar [--ids 3,7,12]
Requisito: cfdi-mcp corriendo. Con CFDI_REGISTRO, cada pregunta también queda en el registro JSONL.
"""
import argparse
import asyncio
from datetime import datetime
from pathlib import Path

import yaml

from cfdi_agente import preguntar
from cfdi_agente.agente import Ejecucion

PREGUNTAS = Path(__file__).resolve().parents[3] / "preguntas.yaml"
CARPETA = Path("evaluaciones")  # relativa al directorio actual (cfdi-agente/); fuera de git


def recuperado(p, e: Ejecucion) -> str:
    """¿Devolvieron buscar o leer_fragmento alguno de los ids esperados? "—" si la pregunta no espera ninguno."""
    if not p["esperados"]:
        return "—"
    return "sí" if set(p["esperados"]) & set(e.recuperados) else "no"


def validador(e: Ejecucion) -> str:
    """¿Se aceptó la salida final, con o sin reintentos? "no": se agotaron y la respuesta es NO_VERIFICADA."""
    if not e.verificada:
        return "no"
    n = len(e.rechazos)
    return f"sí ({n} rechazo{'s' if n > 1 else ''})" if n else "sí"


def archivo(ahora: datetime) -> Path:
    """Resultados de una corrida, nombrados por segundo: dos corridas en el mismo minuto no se pisan."""
    return CARPETA / f"{ahora:%Y-%m-%d-%H%M%S}.md"


def seccion(p, e: Ejecucion) -> str:
    """Una pregunta en el Markdown de resultados."""
    return "\n".join([
        f"## {p['id']} · {p['categoria']} · recuperado: {recuperado(p, e)} · validador: {validador(e)}",
        "",
        f"**Pregunta:** {p['pregunta']}",
        "",
        f"**Esperado:** [{p['tipo']}] {p['respuesta']}",
        "",
        f"**Ids esperados:** {', '.join(p['esperados']) or '—'}",
        "",
        "**Agente:**",
        "",
        preguntar.mostrar(e.respuesta),
        "",
        "Revisión: [ ] pasa  [ ] falla",
        "",
    ])


async def evaluar(ag, url, preguntas, archivo: Path):
    """Responde cada pregunta en orden y escribe su sección al terminarla: un corte no pierde lo ya corrido."""
    archivo.parent.mkdir(parents=True, exist_ok=True)
    entrada = salida = 0
    razonamiento = (ag.model_settings or {}).get("thinking", "el del modelo")
    with open(archivo, "w", encoding="utf-8") as f:
        f.write(f"# Evaluación {datetime.now():%Y-%m-%d %H:%M}\n\n"
                f"Modelo: {ag.model.model_name} · Razonamiento: {razonamiento} · Preguntas: {len(preguntas)}\n\n")
        for i, p in enumerate(preguntas, start=1):
            e = await preguntar.responder(ag, url, p["pregunta"])
            f.write(seccion(p, e) + "\n")
            f.flush()
            entrada, salida = entrada + e.tokens["entrada"], salida + e.tokens["salida"]
            print(f"{i}/{len(preguntas)} · {p['id']} · recuperado: {recuperado(p, e)} · validador: {validador(e)} · "
                  f"tokens: {e.tokens['entrada']} + {e.tokens['salida']}", flush=True)
    print(f"Resultados: {archivo} · tokens: {entrada} de entrada, {salida} de salida")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ids", type=lambda s: {int(i) for i in s.split(",")},
                    help="solo estas preguntas, separadas por coma (p. ej. 3,7,12)")
    args = ap.parse_args()
    preguntas = yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8"))
    if args.ids:
        if faltan := args.ids - {p["id"] for p in preguntas}:
            ap.error(f"no existen en preguntas.yaml: {sorted(faltan)}")
        preguntas = [p for p in preguntas if p["id"] in args.ids]
    ag, url = preguntar.desde_entorno()
    try:
        asyncio.run(evaluar(ag, url, preguntas, archivo(datetime.now())))
    except ConnectionError as e:
        raise SystemExit(str(e)) from e  # a stderr, código 1


if __name__ == "__main__":
    main()
