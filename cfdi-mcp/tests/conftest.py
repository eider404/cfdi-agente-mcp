import pytest

from cfdi_mcp import catalogos, db
from cfdi_mcp.ingesta import CATALOGOS


@pytest.fixture
def ruta_db(tmp_path):
    """Base temporal solo con catálogos (sin fragmentos ni embeddings)."""
    ruta = tmp_path / "t.db"
    con = db.crear(ruta, 3)
    catalogos.guardar(con, catalogos.leer(CATALOGOS))
    con.close()
    return ruta
