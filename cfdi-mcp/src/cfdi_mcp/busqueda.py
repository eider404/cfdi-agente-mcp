"""Búsqueda combinada: BM25 (FTS5) + vector (sqlite-vec), fusionados por rango (RRF)."""
import re
from dataclasses import dataclass

import sqlite_vec

from cfdi_mcp import db
from cfdi_mcp.embeddings import Embeddings

PROFUNDIDAD = 20
K_RRF = 60


@dataclass
class Resultado:
    id: str
    documento: str
    seccion: str


def consulta_fts(texto):
    # "¿", "?", ":" y comillas rompen la sintaxis de FTS5: solo palabras entre comillas.
    return " OR ".join(f'"{p}"' for p in re.findall(r"\w+", texto))


def por_palabras(con, texto, n=PROFUNDIDAD) -> list[int]:
    q = consulta_fts(texto)
    if not q:
        return []
    sql = "select rowid from fragmentos_fts where fragmentos_fts match ? order by bm25(fragmentos_fts) limit ?"
    return [r[0] for r in con.execute(sql, (q, n))]


def por_significado(con, embeddings: Embeddings, texto, n=PROFUNDIDAD) -> list[int]:
    vector = sqlite_vec.serialize_float32(embeddings.vectorizar([texto])[0])
    sql = "select rowid from fragmentos_vec where embedding match ? and k = ? order by distance"
    return [r[0] for r in con.execute(sql, (vector, n))]


def fusionar(listas: list[list[int]], k=K_RRF) -> list[int]:
    puntos = {}
    for lista in listas:
        for rango, rowid in enumerate(lista, start=1):
            puntos[rowid] = puntos.get(rowid, 0) + 1 / (k + rango)
    return sorted(puntos, key=lambda r: -puntos[r])  # sorted es estable: empate → primera aparición


def buscar(con, embeddings: Embeddings, texto, n=5) -> list[Resultado]:
    rowids = fusionar([por_palabras(con, texto), por_significado(con, embeddings, texto)])[:n]
    return [Resultado(*db.fragmento(con, r)) for r in rowids]
