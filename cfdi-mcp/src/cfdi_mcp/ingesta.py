"""Reconstruye una base (cfdi.db) desde docs/fuentes/.

Uso: uv run --env-file .env python -m cfdi_mcp.ingesta [--granularidad campo|nodo] [--db cfdi.db]
"""
import argparse
from collections import Counter
from pathlib import Path

from cfdi_mcp import db
from cfdi_mcp.embeddings import OpenAIEmbeddings
from cfdi_mcp.parsers import anexo20, faq, matriz

ROOT = Path(__file__).resolve().parents[3]
FUENTES = ROOT / "docs/fuentes"
LOTE = 100


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--granularidad", choices=["campo", "nodo"], default="campo")
    ap.add_argument("--db", default="cfdi.db")
    args = ap.parse_args()

    # Parsear antes de llamar a la API: si una fuente falla, no se gasta.
    fragmentos = (anexo20.parsear(FUENTES / "anexo20-guia-llenado.html", args.granularidad)
                  + faq.parsear(FUENTES / "cfdv40-preguntas-frecuentes.html")
                  + matriz.parsear(FUENTES / "cfdv40-matriz-errores.html"))

    emb = OpenAIEmbeddings()
    vectores = []
    for i in range(0, len(fragmentos), LOTE):
        vectores += emb.vectorizar([f.texto for f in fragmentos[i:i + LOTE]])

    con = db.crear(args.db, emb.dimensiones)
    db.guardar(con, fragmentos, vectores, emb.modelo)
    for (documento, tipo), n in Counter((f.documento, f.tipo) for f in fragmentos).items():
        print(f"{documento:10} {tipo:10} {n:>5}")


if __name__ == "__main__":
    main()
