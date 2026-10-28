import pytest

from cfdi_mcp import busqueda, db
from cfdi_mcp.fragmento import Fragmento


def base(tmp_path, falsos):
    frs = [Fragmento("a", "anexo20", "A", "campo", "Régimen fiscal del receptor"),
           Fragmento("b", "matriz", "B", "error", "Código CFDI40147"),
           Fragmento("c", "anexo20", "C", "campo", "Uso del CFDI")]
    con = db.crear(tmp_path / "t.db", 3)
    db.guardar(con, frs, falsos.vectorizar([f.texto for f in frs]), falsos.modelo)
    return con


def test_consulta_fts():
    assert busqueda.consulta_fts("¿Qué es el CFDI40147?") == '"Qué" OR "es" OR "el" OR "CFDI40147"'
    assert busqueda.consulta_fts("¿?") == ""


def test_fusionar():
    assert busqueda.fusionar([[1, 2, 3], [3, 1]]) == [1, 3, 2]


def test_buscar(tmp_path, falsos):
    con = base(tmp_path, falsos)
    assert busqueda.buscar(con, falsos, "regimen")[0].id == "a"
    assert busqueda.buscar(con, falsos, "CFDI40147")[0].id == "b"
    assert db.modelo(con) == "falso"


def test_buscar_valida(tmp_path, falsos):
    con = base(tmp_path, falsos)
    for texto, n in [("  ", 5), ("uso", 0), ("uso", 21)]:
        with pytest.raises(ValueError):
            busqueda.buscar(con, falsos, texto, n)
    assert busqueda.buscar(con, falsos, "uso", 20)


def test_leer(tmp_path, falsos):
    con = base(tmp_path, falsos)
    assert busqueda.leer(con, "b").texto == "Código CFDI40147"
    assert busqueda.leer(con, " b ").id == "b"
    with pytest.raises(LookupError):
        busqueda.leer(con, "zzz")


def test_buscar_corpus(ruta_db, falsos):
    con = db.conectar(ruta_db)
    res = busqueda.buscar(con, falsos, "¿Qué significa el error CFDI40147?")
    f = next(f for f in res if f.id == "matriz:CFDI40147")
    assert f.tipo == "error" and f.texto


def test_por_palabras_sin_palabras(tmp_path, falsos):
    con = base(tmp_path, falsos)
    assert busqueda.por_palabras(con, "¿?") == []
