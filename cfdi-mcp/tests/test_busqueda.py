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
    assert busqueda.consulta_fts("¿Qué es el CFDI40147?") == '"CFDI40147"'
    assert busqueda.consulta_fts("¿Qué UsoCFDI y qué G03 pongo?") == '"UsoCFDI" OR "G03" OR "pongo"'
    assert busqueda.consulta_fts("Tipo de comprobante E") == '"Tipo" OR "comprobante" OR "E"'  # "e" no es vacía
    assert busqueda.consulta_fts("¿Cómo DEL Él?") == ""  # sin acentos ni mayúsculas
    assert busqueda.consulta_fts("¿?") == ""


def test_solo_vacias(tmp_path, falsos):
    con = base(tmp_path, falsos)
    assert busqueda.por_palabras(con, "¿Qué es el de la?") == []
    vector = [db.fragmento(con, r).id for r in busqueda.por_significado(con, falsos, "¿Qué es el de la?")]
    assert [f.id for f in busqueda.buscar(con, falsos, "¿Qué es el de la?")] == vector[:busqueda.POR_OMISION]


def test_n_por_omision(ruta_db, falsos):
    """T-13: buscar devuelve 8 fragmentos por omisión (con 5, matriz:CFDI40169 no llegaba al modelo)."""
    con = db.conectar(ruta_db)
    assert busqueda.POR_OMISION == 8
    assert len(busqueda.buscar(con, falsos, "¿Qué UsoCFDI pongo?")) == 8
    assert len(busqueda.buscar(con, falsos, "¿Qué UsoCFDI pongo?", n=3)) == 3


def test_codigos_y_campos(ruta_db):
    con = db.conectar(ruta_db)

    def ids(texto):
        return [db.fragmento(con, r).id for r in busqueda.por_palabras(con, texto, 5)]
    assert ids("¿Qué significa el error CFDI40147?")[0] == "matriz:CFDI40147"
    assert ids("¿Qué es el CRP20101?") == ["matrizpagos20:CRP20101"]
    assert "anexo20:I/Receptor/UsoCFDI" in ids("¿Qué pongo en el UsoCFDI?")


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
