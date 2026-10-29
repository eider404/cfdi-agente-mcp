import anyio
import pytest
from pydantic_ai.messages import ModelRequest, ToolReturnPart

from cfdi_agente import agente
from conftest import FRAGMENTOS

USO = "anexo20:I/Receptor/UsoCFDI"


def test_cita_con_seccion(agente_falso):
    ag = agente_falso(
        [("buscar", {"consulta": "uso de CFDI"}), ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G03"})],
        {"tipo": "respuesta", "texto": "Usa G03…", "citas": [USO], "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}]},
    )
    r = anyio.run(agente.preguntar, ag, "¿Qué uso de CFDI pongo si compro papelería?")
    assert r.tipo == "respuesta"
    assert r.citas == [agente.Cita(USO, "Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI")]
    assert r.claves == [agente.Clave("c_UsoCFDI", "G03")]
    assert r.aviso == agente.AVISO


def test_cita_de_leer_fragmento(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:12"})],
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    r = anyio.run(agente.preguntar, ag, "¿…?")
    assert r.citas[0].seccion == FRAGMENTOS["faq:12"]["seccion"]


def test_cita_que_no_salio(agente_falso):
    ag = agente_falso([], {"tipo": "respuesta", "texto": "x", "citas": ["faq:99"], "claves": []})
    r = anyio.run(agente.preguntar, ag, "¿…?")
    assert r.citas == [agente.Cita("faq:99", None)]


def test_secciones():
    mensajes = [ModelRequest(parts=[
        ToolReturnPart("buscar", [FRAGMENTOS["faq:12"]], tool_call_id="1"),
        ToolReturnPart("leer_fragmento", "Error executing tool leer_fragmento: No existe el fragmento faq:99; …",
                       tool_call_id="2"),
        ToolReturnPart("consultar_catalogo", {"catalogo": "c_UsoCFDI", "total": 0, "entradas": []}, tool_call_id="3"),
    ])]
    assert agente.secciones(mensajes) == {"faq:12": "Preguntas frecuentes Anexo 20 v4.0 › Pregunta 12"}


def test_pregunta_vacia(agente_falso):
    ag = agente_falso([], {"tipo": "respuesta", "texto": "x", "citas": [], "claves": []})
    with pytest.raises(ValueError):
        anyio.run(agente.preguntar, ag, "  ")


def test_prompt():
    for s in ("Ingreso", "Egreso", "Pago", "estrategia", "contador", "repregunta", "no_encontrado", "seccion",
              "consultar_catalogo"):
        assert s in agente.PROMPT
