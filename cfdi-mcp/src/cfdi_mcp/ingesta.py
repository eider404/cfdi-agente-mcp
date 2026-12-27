"""Reconstruye una base (cfdi.db) desde docs/fuentes/ y docs/catalogos/.

Uso: uv run --env-file .env python -m cfdi_mcp.ingesta [--granularidad campo|nodo] [--db cfdi.db]
"""
import argparse
from collections import Counter
from pathlib import Path

from cfdi_mcp import catalogos, db
from cfdi_mcp.embeddings import Embeddings, OpenAIEmbeddings
from cfdi_mcp.parsers import anexo20, apendices, faq, matriz, matrizpagos20, nomina12, nomina12_apendices, pagos20

ROOT = Path(__file__).resolve().parents[3]
FUENTES = ROOT / "docs/fuentes"
CATALOGOS = ROOT / "docs/catalogos"
LOTE = 100


def construir(ruta, emb: Embeddings, granularidad="campo"):
    """Reconstruye la base en `ruta` desde cero. Devuelve (fragmentos, catálogos leídos)."""
    # Parsear y leer catálogos antes de llamar a la API: si una fuente falla, no se gasta.
    fragmentos = (anexo20.parsear(FUENTES / anexo20.DOCUMENTO.archivo, granularidad)
                  + faq.parsear(FUENTES / faq.DOCUMENTO.archivo)
                  + matriz.parsear(FUENTES / matriz.DOCUMENTO.archivo)
                  # al final: no mueve los rowid de los fragmentos anteriores
                  + apendices.parsear(FUENTES / anexo20.DOCUMENTO.archivo)
                  + pagos20.parsear(FUENTES / pagos20.DOCUMENTO.archivo)
                  + matrizpagos20.parsear(FUENTES / matrizpagos20.DOCUMENTO.archivo)
                  + nomina12.parsear(FUENTES / nomina12.DOCUMENTO.archivo)
                  + nomina12_apendices.parsear(FUENTES / nomina12.DOCUMENTO.archivo))
    leidos = catalogos.leer(CATALOGOS)

    vectores = []
    for i in range(0, len(fragmentos), LOTE):
        vectores += emb.vectorizar([f.texto for f in fragmentos[i:i + LOTE]])

    con = db.crear(ruta, emb.dimensiones)
    db.guardar_documentos(con, [anexo20.DOCUMENTO, faq.DOCUMENTO, matriz.DOCUMENTO,  # antes de guardar: hace commit
                                pagos20.DOCUMENTO, matrizpagos20.DOCUMENTO, nomina12.DOCUMENTO])
    db.guardar(con, fragmentos, vectores, emb.modelo)
    catalogos.guardar(con, leidos)
    con.close()
    return fragmentos, leidos


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--granularidad", choices=["campo", "nodo"], default="campo")
    ap.add_argument("--db", default="cfdi.db")
    args = ap.parse_args()

    fragmentos, leidos = construir(args.db, OpenAIEmbeddings(), args.granularidad)
    for (documento, tipo), n in Counter((f.documento, f.tipo) for f in fragmentos).items():
        print(f"{documento:13} {tipo:10} {n:>5}")
    for c, entradas in leidos:
        print(f"{c.nombre:22} {len(entradas):>7}")


if __name__ == "__main__":
    main()
