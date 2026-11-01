"""Búsqueda combinada: BM25 (FTS5) + vector (sqlite-vec), fusionados por rango (RRF)."""
import re

import sqlite_vec

from cfdi_mcp import db
from cfdi_mcp.catalogos import sin_acentos
from cfdi_mcp.embeddings import Embeddings
from cfdi_mcp.fragmento import Fragmento

PROFUNDIDAD = 20
K_RRF = 60
# Fragmentos que devuelve buscar por omisión. Con 5, matriz:CFDI40169 quedaba en el 8.º lugar con la
# pregunta tal cual y no llegaba al modelo (T-1 lo fichó, T-13 lo midió): sobre preguntas.yaml, 8
# recupera 55/57 contra 53/57 de 5, y 10 no agrega nada.
POR_OMISION = 8
# Palabras vacías del español, sin acentos: diluyen BM25 y desplazan claves y nombres de campo. Corta y escrita a
# mano (lista B); sin "e", que también es el tipo de comprobante Egreso.
VACIAS = set("""
a al ante bajo con contra de del desde durante en entre hacia hasta mediante para por segun sin sobre tras
el la lo los las un una unos unas
y o ni pero sino que porque pues como cuando donde cual cuales quien quienes cuanto cuanta cuantos cuantas
me te se nos le les mi mis tu tus su sus yo ella ellos ellas usted ustedes
este esta esto estos estas ese esa eso esos esas
es son ser era fue hay ha han he debo debe deben tengo tiene puedo puede si no ya muy mas tambien otra otro cada
""".split())


def consulta_fts(texto):
    # "¿", "?", ":" y comillas rompen la sintaxis de FTS5: solo palabras entre comillas, sin las vacías.
    palabras = [p for p in re.findall(r"\w+", texto) if sin_acentos(p) not in VACIAS]
    return " OR ".join(f'"{p}"' for p in palabras)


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


def buscar(con, embeddings: Embeddings, texto, n=POR_OMISION) -> list[Fragmento]:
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
