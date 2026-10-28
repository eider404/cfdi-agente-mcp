from cfdi_mcp import busqueda, db
from cfdi_mcp.fragmento import Fragmento


class EmbeddingsFalsos:
    modelo = "falso"
    dimensiones = 3

    def vectorizar(self, textos):
        def uno(t):
            t = t.lower()
            if "uso" in t:
                return [1.0, 0.0, 0.0]
            if "régimen" in t or "regimen" in t:
                return [0.0, 1.0, 0.0]
            return [0.0, 0.0, 1.0]
        return [uno(t) for t in textos]


def base(tmp_path):
    frs = [Fragmento("a", "anexo20", "A", "campo", "Régimen fiscal del receptor"),
           Fragmento("b", "matriz", "B", "error", "Código CFDI40147"),
           Fragmento("c", "anexo20", "C", "campo", "Uso del CFDI")]
    falsos = EmbeddingsFalsos()
    con = db.crear(tmp_path / "t.db", 3)
    db.guardar(con, frs, falsos.vectorizar([f.texto for f in frs]), falsos.modelo)
    return con, falsos


def test_consulta_fts():
    assert busqueda.consulta_fts("¿Qué es el CFDI40147?") == '"Qué" OR "es" OR "el" OR "CFDI40147"'
    assert busqueda.consulta_fts("¿?") == ""


def test_fusionar():
    assert busqueda.fusionar([[1, 2, 3], [3, 1]]) == [1, 3, 2]


def test_buscar(tmp_path):
    con, falsos = base(tmp_path)
    assert busqueda.buscar(con, falsos, "regimen")[0].id == "a"
    assert busqueda.buscar(con, falsos, "CFDI40147")[0].id == "b"
    assert db.modelo(con) == "falso"


def test_por_palabras_sin_palabras(tmp_path):
    con, _ = base(tmp_path)
    assert busqueda.por_palabras(con, "¿?") == []
