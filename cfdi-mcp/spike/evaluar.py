"""Corre spike/preguntas.yaml contra las dos variantes de la sección I y escribe spike/resultados.md.

Uso: uv run --env-file .env python spike/evaluar.py   (desde cfdi-mcp/)
"""
from pathlib import Path

import yaml

from cfdi_mcp import db
from cfdi_mcp.busqueda import fusionar, por_palabras, por_significado
from cfdi_mcp.embeddings import OpenAIEmbeddings

AQUI = Path(__file__).resolve().parent
VARIANTES = [("campo", "cfdi.db"), ("nodo", "cfdi-nodo.db")]
TOP = 5


def ids(con, rowids):
    return [db.fragmento(con, r).id for r in rowids]


def posicion(lista, esperado, vacio):
    return lista.index(esperado) + 1 if esperado in lista else vacio


def efectivo(esperado, variante):
    # En la variante nodo, un campo acierta con su nodo padre directo.
    return esperado.rsplit("/", 1)[0] if variante == "nodo" and esperado.startswith("anexo20:") else esperado


def evaluar(variante, ruta, preguntas):
    con = db.conectar(ruta)
    emb = OpenAIEmbeddings(modelo=db.modelo(con))
    filas = []
    for p in preguntas:
        fts = por_palabras(con, p["pregunta"])
        vec = por_significado(con, emb, p["pregunta"])
        top = ids(con, fusionar([fts, vec])[:TOP])
        esp = efectivo(p["esperado"], variante)
        filas.append({
            "pos": posicion(top, esp, "no salió"),
            "fts": posicion(ids(con, fts), esp, "—"),
            "vec": posicion(ids(con, vec), esp, "—"),
            "top": top,
        })
    return filas


def main():
    preguntas = yaml.safe_load((AQUI / "preguntas.yaml").read_text(encoding="utf-8"))
    res = {v: evaluar(v, AQUI.parent / r, preguntas) for v, r in VARIANTES}
    acierta = {v: [isinstance(f["pos"], int) for f in res[v]] for v, _ in VARIANTES}

    md = ["# Spike T-1 — resultados", "",
          f"Posición del id esperado entre los {TOP} primeros de la búsqueda combinada (RRF de BM25 + vector).",
          "Entre paréntesis, posición en FTS / vector (top 20) como diagnóstico. En la variante nodo, un campo",
          "esperado acierta con su nodo padre.", "",
          "| # | categoría | pregunta | esperado | campo: top 5 (FTS / vec) | nodo: top 5 (FTS / vec) |",
          "|---|---|---|---|---|---|"]
    for i, p in enumerate(preguntas):
        celdas = [f"{res[v][i]['pos']} ({res[v][i]['fts']} / {res[v][i]['vec']})" for v, _ in VARIANTES]
        md.append(f"| {p['id']} | {p['categoria']} | {p['pregunta']} | `{p['esperado']}` | {celdas[0]} | {celdas[1]} |")

    md += ["", "## Resumen", "", "| variante | total | llenado | errores | coloquial | sección I |", "|---|---|---|---|---|---|"]
    for v, _ in VARIANTES:
        def cuenta(filtro, v=v):
            sel = [a for a, p in zip(acierta[v], preguntas, strict=True) if filtro(p)]
            return f"{sum(sel)}/{len(sel)}"
        md.append(f"| {v} | {cuenta(lambda p: True)} | "
                  + " | ".join(cuenta(lambda p, c=c: p["categoria"] == c) for c in ("llenado", "errores", "coloquial"))
                  + f" | {cuenta(lambda p: p['esperado'].startswith('anexo20:'))} |")

    md += ["", f"## Los {TOP} primeros por pregunta", ""]
    for i, p in enumerate(preguntas):
        md.append(f"**{p['id']}.** {p['pregunta']} — esperado `{p['esperado']}`")
        for v, _ in VARIANTES:
            md.append(f"- {v}: " + ", ".join(f"`{x}`" for x in res[v][i]["top"]))
        md.append("")

    md += ["## Texto de los fragmentos esperados de la sección I (variante campo)", ""]
    con = db.conectar(AQUI.parent / "cfdi.db")
    for p in preguntas:
        if p["esperado"].startswith("anexo20:"):
            texto = con.execute("select texto from fragmentos where id = ?", (p["esperado"],)).fetchone()[0]
            md += [f"### `{p['esperado']}`", "", "```", texto, "```", ""]

    (AQUI / "resultados.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[: 8 + len(preguntas) + 7]))


if __name__ == "__main__":
    main()
