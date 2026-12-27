import re
from collections import Counter

from cfdi_mcp import db, ingesta


def ids(ruta):
    return [r[0] for r in db.conectar(ruta).execute("select id from fragmentos order by rowid")]


def test_ids_estables(ruta_db, tmp_path, falsos):
    otra = tmp_path / "otra.db"
    ingesta.construir(otra, falsos)
    todos = ids(ruta_db)
    assert ids(otra) == todos
    # 288 + 128 de la guía de Pagos 2.0 + 103 de su matriz + 157 de la guía de Nómina 1.2 + 57 de sus apéndices
    assert len(todos) == 733
    # AC-5: las fuentes nuevas van al final; los 288 anteriores conservan su rowid
    assert todos[287] == "anexo20:ap6/B/II"
    assert all(i.startswith(("pagos20:", "matrizpagos20:")) for i in todos[288:519])
    assert todos[518] == "matrizpagos20:CRP20999"
    assert all(i.startswith(("nomina12:I/", "nomina12:II/")) or i in ("nomina12:I", "nomina12:II")
               for i in todos[519:675])
    assert todos[675] == "nomina12:intro"
    assert all(re.match("nomina12:ap[136]", i) for i in todos[676:])


def test_contenido(ruta_db):
    con = db.conectar(ruta_db)
    assert Counter(con.execute("select documento, tipo from fragmentos").fetchall()) == {
        ("anexo20", "campo"): 75, ("anexo20", "nodo"): 26, ("faq", "pregunta"): 42, ("matriz", "error"): 129,
        ("anexo20", "apéndice"): 16, ("pagos20", "campo"): 96, ("pagos20", "nodo"): 31, ("pagos20", "sección"): 1,
        ("matrizpagos20", "error"): 103, ("nomina12", "campo"): 118, ("nomina12", "nodo"): 36,
        ("nomina12", "sección"): 3, ("nomina12", "apéndice"): 32, ("nomina12", "pregunta"): 25}
    assert con.execute("select count(*) from catalogos").fetchone()[0] == 25
    todos = set(ids(ruta_db))
    assert {"anexo20:I/Impuestos/Traslados/Traslado/Base",
            "anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado/Base",
            "anexo20:ap5/I", "anexo20:ap6/A/III", "pagos20:I/Impuestos", "pagos20:I/Conceptos/Concepto/Impuestos",
            "pagos20:intro", "matrizpagos20:CRP20101", "nomina12:I/Receptor/UsoCFDI",
            "nomina12:II/Receptor/Curp", "nomina12:intro", "nomina12:ap1/13", "nomina12:ap3/25",
            "nomina12:ap6/sueldos/percepciones"} <= todos


def test_documentos(ruta_db):
    con = db.conectar(ruta_db)
    docs = {r[0]: r for r in con.execute("select * from documentos")}
    assert set(docs) == {"anexo20", "faq", "matriz", "pagos20", "matrizpagos20", "nomina12"}
    assert docs["anexo20"][2:4] == ("4.0 rev. 3", "2026-01-16")
    assert docs["pagos20"][2:4] == ("2.0 rev. 4", "2026-01-16")
    assert docs["nomina12"][2:4] == ("1.2 rev. 8", "2026-01-16")
    assert docs["faq"][3] is None and docs["matriz"][3] is None and docs["matrizpagos20"][3] is None
    huerfanos = "select count(*) from fragmentos where documento not in (select id from documentos)"
    assert con.execute(huerfanos).fetchone()[0] == 0


def test_modelo(ruta_db):
    con = db.conectar(ruta_db)
    assert db.modelo(con) == "falso"
    assert con.execute("select valor from meta where clave = 'dimensiones'").fetchone()[0] == "3"
