import json

import anyio
import pytest
from mcp.client import Client
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.function import FunctionModel

from cfdi_agente import agente, preguntar
from conftest import OTRO_PAGO, SIN_CLAVE, Herramientas

CAIDA = "http://127.0.0.1:1/mcp"  # nadie escucha en el puerto 1: conexión rechazada al momento, sin red externa
SALIDA = {"tipo": "respuesta", "texto": "Usa G03.", "citas": ["anexo20:I/Receptor/UsoCFDI"],
          "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}]}


def llamar(srv, args):
    """Llama preguntar en el servidor en memoria (sin red)."""
    async def main():
        async with Client(srv) as c:
            return await c.call_tool("preguntar", args)
    return anyio.run(main)


def herramientas(srv):
    async def main():
        async with Client(srv) as c:
            return (await c.list_tools()).tools
    return anyio.run(main)


def test_herramienta(agente_falso):
    srv = preguntar.servidor(agente_falso([("buscar", {"consulta": "uso"})], SALIDA), preguntar.URL)
    ts = herramientas(srv)
    assert [t.name for t in ts] == ["preguntar"]
    assert ts[0].output_schema
    r = llamar(srv, {"pregunta": "¿Qué uso de CFDI pongo?"})
    assert not r.is_error
    s = r.structured_content
    assert set(s) == {"tipo", "texto", "citas", "claves", "aviso"}
    assert s["citas"] == [{"id": "anexo20:I/Receptor/UsoCFDI",
                           "seccion": "Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI"}]
    assert s["aviso"] == agente.AVISO


def test_registro_por_mcp(agente_falso, monkeypatch, tmp_path):
    archivo = tmp_path / "r.jsonl"
    monkeypatch.setenv("CFDI_REGISTRO", str(archivo))
    r = llamar(preguntar.servidor(agente_falso([("buscar", {"consulta": "uso"})], SALIDA), preguntar.URL),
               {"pregunta": "¿Qué uso de CFDI pongo?"})
    assert not r.is_error
    lineas = archivo.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 1 and json.loads(lineas[0])["pregunta"] == "¿Qué uso de CFDI pongo?"


def test_pregunta_vacia(agente_falso):
    r = llamar(preguntar.servidor(agente_falso([], SALIDA), preguntar.URL), {"pregunta": " "})
    assert r.is_error
    assert "vacía" in r.content[0].text


def test_cfdi_mcp_caido():
    r = llamar(preguntar.servidor(agente.crear("test", MCPToolset(CAIDA)), CAIDA), {"pregunta": "¿Qué uso pongo?"})
    assert r.is_error
    texto = r.content[0].text
    assert "cfdi-mcp" in texto and CAIDA in texto and "cfdi_mcp.servidor" in texto


def test_error_del_modelo():
    def falla(mensajes, info):
        raise RuntimeError("fallo del modelo")
    ag = agente.crear(FunctionModel(falla), Herramientas([]))
    with pytest.raises(RuntimeError, match="fallo del modelo"):  # ConnectionError no es RuntimeError
        anyio.run(preguntar.responder, ag, preguntar.URL, "¿…?")


def test_cli_cfdi_mcp_caido(monkeypatch):
    monkeypatch.setenv("CFDI_MODELO", "test")
    monkeypatch.setenv("CFDI_MCP_URL", CAIDA)
    monkeypatch.setattr("sys.argv", ["preguntar", "¿Qué uso de CFDI pongo?"])
    with pytest.raises(SystemExit) as e:
        preguntar.main()
    assert "cfdi-mcp" in str(e.value.code) and CAIDA in str(e.value.code)


def test_mostrar():
    r = agente.Respuesta("respuesta", "Usa G03.", [
        agente.Cita("anexo20:I/Receptor/UsoCFDI", "Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI"),
        agente.Cita("faq:99", None),
    ], [agente.Clave("c_UsoCFDI", "G03")])
    texto = preguntar.mostrar(r)
    assert "[respuesta]" in texto
    assert "- Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI (anexo20:I/Receptor/UsoCFDI)" in texto
    assert "- faq:99 (sección no encontrada)" in texto
    assert "- c_UsoCFDI: G03" in texto
    assert texto.endswith(agente.AVISO)


def test_aviso_subsidio_por_mcp_y_cli(agente_falso, monkeypatch, capsys):
    esperado = f"{agente.AVISO_SUBSIDIO}\n\n{SIN_CLAVE['texto']}"
    ag = agente_falso([("leer_fragmento", {"id": OTRO_PAGO})], SIN_CLAVE)
    r = llamar(preguntar.servidor(ag, preguntar.URL), {"pregunta": "¿Cómo registro el subsidio?"})
    assert r.structured_content["texto"] == esperado
    assert set(r.structured_content) == {"tipo", "texto", "citas", "claves", "aviso"}
    monkeypatch.setattr(preguntar, "desde_entorno", lambda: (ag, preguntar.URL))
    monkeypatch.setattr("sys.argv", ["preguntar", "¿Cómo registro el subsidio?"])
    preguntar.main()
    assert capsys.readouterr().out.startswith(f"[respuesta]\n{esperado}\n")
