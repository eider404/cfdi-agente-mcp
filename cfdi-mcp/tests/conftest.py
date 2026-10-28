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


@pytest.fixture
def falsos():
    return EmbeddingsFalsos()


@pytest.fixture
def ruta_db(tmp_path, falsos):
    """Base temporal completa (corpus real + catálogos) con embeddings falsos: sin red."""
    ruta = tmp_path / "t.db"
    ingesta.construir(ruta, falsos)
    return ruta
