from contextlib import closing

from cfdi_agente import conversaciones

RESPUESTA = {"tipo": "respuesta", "texto": "Usa G03 › Gastos en general.", "citas": [], "claves": [],
             "aviso": "Verifica con tu contador."}


def test_guardar_y_leer(tmp_path):
    with closing(conversaciones.conectar(tmp_path / "c.db")) as con:
        assert conversaciones.guardar(con, None, " ¿Qué uso pongo? ", "¿Qué uso pongo?", RESPUESTA) == (1, 1)
        assert conversaciones.guardar(con, 1, "¿y para persona moral?", "¿Qué uso pongo si es persona moral?",
                                      {"tipo": "repregunta", "texto": "¿Qué compraste?"}) == (1, 2)
        c = conversaciones.una(con, 1)
    assert c["titulo"] == "¿Qué uso pongo?"
    assert [t["numero"] for t in c["turnos"]] == [1, 2]
    assert c["turnos"][0]["pregunta"] == " ¿Qué uso pongo? " and c["turnos"][0]["respuesta"] == RESPUESTA
    assert c["turnos"][1]["pregunta"] == "¿y para persona moral?"
    assert c["turnos"][1]["completa"] == "¿Qué uso pongo si es persona moral?"


def test_lista_recientes_primero(tmp_path, monkeypatch):
    fechas = iter(["2026-11-03T10:00:00", "2026-11-03T11:00:00", "2026-11-03T12:00:00"])
    monkeypatch.setattr(conversaciones, "ahora", lambda: next(fechas))
    with closing(conversaciones.conectar(tmp_path / "c.db")) as con:
        a, _ = conversaciones.guardar(con, None, "¿A?", "¿A?", RESPUESTA)
        b, _ = conversaciones.guardar(con, None, "¿B?", "¿B?", RESPUESTA)
        conversaciones.guardar(con, a, "¿y A2?", "¿A2?", RESPUESTA)
        filas = conversaciones.lista(con)
    assert [c["id"] for c in filas] == [a, b]
    assert filas[0]["actualizada"] > filas[0]["creada"]


def test_una_inexistente(tmp_path):
    with closing(conversaciones.conectar(tmp_path / "c.db")) as con:
        assert conversaciones.una(con, 99) is None


def test_reabrir_archivo(tmp_path):
    with closing(conversaciones.conectar(tmp_path / "c.db")) as con:
        conversaciones.guardar(con, None, "¿P?", "¿P?", RESPUESTA)
    with closing(conversaciones.conectar(tmp_path / "c.db")) as con:
        assert len(conversaciones.lista(con)) == 1 and len(conversaciones.una(con, 1)["turnos"]) == 1


def test_columnas(tmp_path):
    with closing(conversaciones.conectar(tmp_path / "c.db")) as con:
        columnas = {t: {f["name"] for f in con.execute(f"pragma table_info({t})")}
                    for t in ("turnos", "conversaciones")}
    assert columnas["turnos"] == {"conversacion", "numero", "pregunta", "completa", "respuesta", "fecha"}
    assert columnas["conversaciones"] == {"id", "titulo", "creada", "actualizada"}
