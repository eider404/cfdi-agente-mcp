"""conversaciones.db: las conversaciones del chat y sus turnos ya validados (SQLite local, fuera de git)."""
import json
import sqlite3
from datetime import datetime

ESQUEMA = """
    create table if not exists conversaciones (id integer primary key, titulo text not null,  -- la primera pregunta
                                               creada text not null, actualizada text not null);
    create table if not exists turnos (conversacion integer not null references conversaciones (id),
                                       numero integer not null,
                                       pregunta text not null,   -- como la escribió el usuario
                                       completa text not null,   -- la que respondió el agente (reescrita en seguimientos)
                                       respuesta text not null,  -- JSON con la forma de Respuesta, ya validada
                                       fecha text not null,
                                       primary key (conversacion, numero));
"""


def ahora() -> str:
    """Fecha ISO al segundo (aparte para que las pruebas la fijen)."""
    return datetime.now().isoformat(timespec="seconds")


def conectar(ruta) -> sqlite3.Connection:
    """Abre (o crea) conversaciones.db con su esquema. El que llama la cierra: `with closing(conectar(ruta))`."""
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    return con


def lista(con) -> list[dict]:
    """Las conversaciones, la más reciente primero."""
    filas = con.execute("select id, titulo, creada, actualizada from conversaciones "
                        "order by actualizada desc, id desc")
    return [dict(f) for f in filas]


def una(con, id) -> dict | None:
    """La conversación con sus turnos en orden, o None si no existe."""
    c = con.execute("select id, titulo, creada, actualizada from conversaciones where id = ?", (id,)).fetchone()
    if c is None:
        return None
    filas = con.execute("select numero, pregunta, completa, respuesta, fecha from turnos "
                        "where conversacion = ? order by numero", (id,))
    return dict(c) | {"turnos": [dict(f) | {"respuesta": json.loads(f["respuesta"])} for f in filas]}


def guardar(con, id, pregunta, completa, respuesta: dict) -> tuple[int, int]:
    """Guarda un turno ya validado (y la conversación si `id` es None) en una transacción; devuelve (id, numero)."""
    fecha = ahora()
    with con:  # commit o rollback; no cierra
        if id is None:
            id = con.execute("insert into conversaciones (titulo, creada, actualizada) values (?, ?, ?)",
                             (pregunta.strip(), fecha, fecha)).lastrowid
        numero = con.execute("select coalesce(max(numero), 0) + 1 from turnos where conversacion = ?",
                             (id,)).fetchone()[0]
        con.execute("insert into turnos values (?, ?, ?, ?, ?, ?)",
                    (id, numero, pregunta, completa, json.dumps(respuesta, ensure_ascii=False), fecha))
        con.execute("update conversaciones set actualizada = ? where id = ?", (fecha, id))
    return id, numero
