import pytest

from cfdi_mcp import ingesta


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


@pytest.fixture(scope="session")
def falsos():
    return EmbeddingsFalsos()


@pytest.fixture(scope="session")
def ruta_db(tmp_path_factory, falsos):
    """Base temporal completa (corpus real + 25 catálogos) con embeddings falsos: sin red. Una por sesión (tarda
    ~5 s); las pruebas solo la leen."""
    ruta = tmp_path_factory.mktemp("db") / "t.db"
    ingesta.construir(ruta, falsos)
    return ruta
