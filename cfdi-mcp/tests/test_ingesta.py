from collections import Counter

from cfdi_mcp import db, ingesta


def ids(ruta):
    return [r[0] for r in db.conectar(ruta).execute("select id from fragmentos order by rowid")]


def test_ids_estables(ruta_db, tmp_path, falsos):
    otra = tmp_path / "otra.db"
    ingesta.construir(otra, falsos)
    assert ids(otra) == ids(ruta_db)
    assert len(ids(ruta_db)) == 288


def test_contenido(ruta_db):
    con = db.conectar(ruta_db)
    assert Counter(con.execute("select documento, tipo from fragmentos").fetchall()) == {
        ("anexo20", "campo"): 75, ("anexo20", "nodo"): 26, ("faq", "pregunta"): 42, ("matriz", "error"): 129,
        ("anexo20", "apéndice"): 16}
    assert con.execute("select count(*) from catalogos").fetchone()[0] == 25
    todos = set(ids(ruta_db))
    assert {"anexo20:I/Impuestos/Traslados/Traslado/Base",
            "anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado/Base",
            "anexo20:ap5/I", "anexo20:ap6/A/III"} <= todos


def test_documentos(ruta_db):
    con = db.conectar(ruta_db)
    docs = {r[0]: r for r in con.execute("select * from documentos")}
    assert set(docs) == {"anexo20", "faq", "matriz"}
    assert docs["anexo20"][2:4] == ("4.0 rev. 3", "2026-01-16")
    assert docs["faq"][3] is None and docs["matriz"][3] is None
    huerfanos = "select count(*) from fragmentos where documento not in (select id from documentos)"
    assert con.execute(huerfanos).fetchone()[0] == 0


def test_modelo(ruta_db):
    con = db.conectar(ruta_db)
    assert db.modelo(con) == "falso"
    assert con.execute("select valor from meta where clave = 'dimensiones'").fetchone()[0] == "3"
