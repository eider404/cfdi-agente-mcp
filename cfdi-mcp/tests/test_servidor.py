import anyio
import pytest
from mcp.client import Client

from cfdi_mcp import servidor


@pytest.fixture
def srv(ruta_db, falsos):
    return servidor.crear(ruta_db, falsos)


def con_cliente(srv, accion):
    """Corre accion(cliente) contra el servidor en memoria (sin red)."""
    async def main():
        async with Client(srv) as c:
            return await accion(c)
    return anyio.run(main)


def llamar(srv, nombre, args):
    return con_cliente(srv, lambda c: c.call_tool(nombre, args))


def test_herramientas(srv):
    r = con_cliente(srv, lambda c: c.list_tools())
    assert {"buscar", "leer_fragmento", "consultar_catalogo", "listar_catalogos"} <= {t.name for t in r.tools}


def test_buscar(srv):
    r = llamar(srv, "buscar", {"consulta": "CFDI40147"})
    assert not r.is_error
    res = r.structured_content["result"]
    assert "matriz:CFDI40147" in [x["id"] for x in res]
    assert all(set(x) == {"id", "documento", "seccion", "tipo", "texto"} for x in res)


def test_buscar_pagos(srv):
    """AC-3: un código CRP; AC-4: la forma sin el "1" de CFDI1402xx. Ambos entre los 5 primeros."""
    for consulta, esperado in [("CRP20101", "matrizpagos20:CRP20101"), ("CFDI40226", "matriz:CFDI140226")]:
        r = llamar(srv, "buscar", {"consulta": consulta})
        assert esperado in [x["id"] for x in r.structured_content["result"]], consulta


def test_buscar_vacia(srv):
    assert llamar(srv, "buscar", {"consulta": " "}).is_error


def test_buscar_n_fuera(srv):
    assert llamar(srv, "buscar", {"consulta": "uso", "n": 21}).is_error


def test_leer_fragmento(srv):
    r = llamar(srv, "leer_fragmento", {"id": "faq:12"})
    assert not r.is_error
    assert r.structured_content["id"] == "faq:12" and r.structured_content["texto"].startswith("Pregunta 12.")


def test_leer_inexistente(srv):
    r = llamar(srv, "leer_fragmento", {"id": "faq:99"})
    assert r.is_error and "faq:99" in r.content[0].text and "buscar" in r.content[0].text


def test_consultar_catalogo(srv):
    r = llamar(srv, "consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G03"})
    assert not r.is_error
    assert r.structured_content["entradas"][0]["descripcion"] == "Gastos en general."


def test_clave_inexistente(srv):
    r = llamar(srv, "consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"})
    assert not r.is_error
    assert r.structured_content["entradas"] == [] and r.structured_content["mensaje"]


def test_catalogo_no_cargado(srv):
    r = llamar(srv, "consultar_catalogo", {"catalogo": "c_TipoCadenaPago"})
    assert r.is_error and "c_UsoCFDI" in r.content[0].text


def test_listar_catalogos(srv):
    r = llamar(srv, "listar_catalogos", {})
    assert len(r.structured_content["result"]) == 25


def test_claves_del_validador(srv):
    """El validador de cfdi-agente pregunta catalogo + clave y da por válida la clave si total > 0 (AC-3)."""
    for catalogo, clave in [("c_Colonia", "0001"), ("c_Municipio", "010"), ("c_Localidad", "01"),
                            ("c_CodigoPostal", "01000"), ("c_ClaveProdServ", "84121500"),
                            ("c_NumPedimentoAduana", "10  47  3807  8003832")]:
        r = llamar(srv, "consultar_catalogo", {"catalogo": catalogo, "clave": clave})
        assert not r.is_error and r.structured_content["total"] > 0, (catalogo, clave)
    r = llamar(srv, "consultar_catalogo", {"catalogo": "c_Colonia", "clave": "99999"})
    assert r.structured_content["total"] == 0 and r.structured_content["mensaje"]
