"""Búsqueda combinada: BM25 (FTS5) + vector (sqlite-vec), fusionados por rango (RRF)."""
import re

import sqlite_vec

from cfdi_mcp import db
from cfdi_mcp.embeddings import Embeddings
from cfdi_mcp.fragmento import Fragmento

PROFUNDIDAD = 20
K_RRF = 60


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


def buscar(con, embeddings: Embeddings, texto, n=5) -> list[Fragmento]:
    if not texto.strip():  # antes de vectorizar: la API rechaza texto vacío
        raise ValueError("La consulta está vacía.")
    if not 1 <= n <= PROFUNDIDAD:
        raise ValueError(f"n debe estar entre 1 y {PROFUNDIDAD}.")
    rowids = fusionar([por_palabras(con, texto), por_significado(con, embeddings, texto)])[:n]
    return [db.fragmento(con, r) for r in rowids]


def leer(con, id) -> Fragmento:
    fila = con.execute("select rowid from fragmentos where id = ?", (id.strip(),)).fetchone()
    if fila is None:
        raise LookupError(f"No existe el fragmento {id}; los ids salen de buscar.")
    return db.fragmento(con, fila[0])
