"""cfdi.db: fragmentos + FTS5 + sqlite-vec (provisional, T-1) y catálogos (T-2)."""
import sqlite3
from pathlib import Path

import sqlite_vec

from cfdi_mcp.fragmento import Fragmento


def conectar(ruta) -> sqlite3.Connection:
    con = sqlite3.connect(ruta)
    con.enable_load_extension(True)
    sqlite_vec.load(con)
    con.enable_load_extension(False)
    return con


def crear(ruta: Path, dimensiones: int) -> sqlite3.Connection:
    Path(ruta).unlink(missing_ok=True)  # la ingesta reconstruye desde cero
    con = conectar(ruta)
    con.executescript(f"""
        create table meta (clave text primary key, valor text not null);
        create table fragmentos (id text primary key, documento text not null, seccion text not null,
                                 tipo text not null, texto text not null);
        create virtual table fragmentos_fts using fts5(texto, tokenize = 'unicode61 remove_diacritics 2');
        create virtual table fragmentos_vec using vec0(embedding float[{dimensiones}]);
        create table catalogos (nombre text primary key, version integer not null, revision integer not null,
                                publicacion text, vigencia_inicio text, vigencia_fin text);
        create table entradas (catalogo text not null references catalogos (nombre), clave text not null,
                               descripcion text, atributos text not null);  -- atributos: JSON
        create index entradas_catalogo_clave on entradas (catalogo, clave);
    """)
    return con


def guardar(con, fragmentos: list[Fragmento], vectores: list[list[float]], modelo: str):
    for f, v in zip(fragmentos, vectores, strict=True):
        rowid = con.execute("insert into fragmentos (id, documento, seccion, tipo, texto) values (?, ?, ?, ?, ?)",
                            (f.id, f.documento, f.seccion, f.tipo, f.texto)).lastrowid
        con.execute("insert into fragmentos_fts (rowid, texto) values (?, ?)", (rowid, f.texto))
        con.execute("insert into fragmentos_vec (rowid, embedding) values (?, ?)",
                    (rowid, sqlite_vec.serialize_float32(v)))
    con.execute("insert into meta values ('modelo_embeddings', ?)", (modelo,))
    con.execute("insert into meta values ('dimensiones', ?)", (str(len(vectores[0])),))
    con.commit()


def modelo(con) -> str:
    return con.execute("select valor from meta where clave = 'modelo_embeddings'").fetchone()[0]


def fragmento(con, rowid) -> tuple[str, str, str]:
    """(id, documento, seccion) del fragmento."""
    return con.execute("select id, documento, seccion from fragmentos where rowid = ?", (rowid,)).fetchone()
