import anyio
from mcp.client import Client

from cfdi_mcp import servidor


def con_cliente(ruta_db, accion):
    """Corre accion(cliente) contra el servidor en memoria (sin red)."""
    async def main():
        async with Client(servidor.crear(ruta_db)) as c:
            return await accion(c)
    return anyio.run(main)


def llamar(ruta_db, nombre, args):
    return con_cliente(ruta_db, lambda c: c.call_tool(nombre, args))


def test_herramientas(ruta_db):
    r = con_cliente(ruta_db, lambda c: c.list_tools())
    assert {"consultar_catalogo", "listar_catalogos"} <= {t.name for t in r.tools}


def test_consultar_catalogo(ruta_db):
    r = llamar(ruta_db, "consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G03"})
    assert not r.is_error
    assert r.structured_content["entradas"][0]["descripcion"] == "Gastos en general."


def test_clave_inexistente(ruta_db):
    r = llamar(ruta_db, "consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"})
    assert not r.is_error
    assert r.structured_content["entradas"] == [] and r.structured_content["mensaje"]


def test_catalogo_no_cargado(ruta_db):
    r = llamar(ruta_db, "consultar_catalogo", {"catalogo": "c_ClaveProdServ"})
    assert r.is_error and "c_UsoCFDI" in r.content[0].text


def test_listar_catalogos(ruta_db):
    r = llamar(ruta_db, "listar_catalogos", {})
    assert len(r.structured_content["result"]) == 16
