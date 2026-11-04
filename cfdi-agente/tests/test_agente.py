import anyio
import pytest
from pydantic_ai.messages import ModelRequest, ToolReturnPart
from pydantic_ai.messages import FunctionToolCallEvent, FunctionToolResultEvent, OutputToolCallEvent, ToolCallPart

from cfdi_agente import agente
from conftest import FRAGMENTOS

USO = "anexo20:I/Receptor/UsoCFDI"
G03 = {"catalogo": "c_UsoCFDI", "clave": "G03"}


def correr(ag):
    """Corre el agente y devuelve (salida, rechazos): lo que el validador le contestó al modelo en cada intento."""
    r = anyio.run(ag.run, "¿…?")
    rechazos = [p.content for m in r.all_messages() for p in m.parts if isinstance(p, ToolReturnPart)
                and p.tool_name == "final_result" and p.content != "Final result processed."]
    return r.output, rechazos


def test_cita_con_seccion(agente_falso):
    ag = agente_falso(
        [("buscar", {"consulta": "uso de CFDI"}), ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G03"})],
        {"tipo": "respuesta", "texto": "Usa G03…", "citas": [USO], "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}]},
    )
    r = anyio.run(agente.ejecutar, ag, "¿Qué uso de CFDI pongo si compro papelería?").respuesta
    assert r.tipo == "respuesta"
    assert r.citas == [agente.Cita(USO, "Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI")]
    assert r.claves == [agente.Clave("c_UsoCFDI", "G03")]
    assert r.aviso == agente.AVISO


def test_cita_de_leer_fragmento(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:12"})],
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    r = anyio.run(agente.ejecutar, ag, "¿…?").respuesta
    assert r.citas[0].seccion == FRAGMENTOS["faq:12"]["seccion"]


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
        anyio.run(agente.ejecutar, ag, "  ")


def test_prompt():
    for s in ("Ingreso", "Egreso", "Pago", "estrategia", "contador", "repregunta", "no_encontrado", "seccion",
              "consultar_catalogo",
              # AC-2: lo que cubre buscar y lo que termina en no_encontrado sin pedir datos
              "apéndices", "preguntas frecuentes", "matriz de errores", "Pagos 2.0", "CRP", "nómina",
              "comercio exterior", "Carta Porte", "demás complementos", "timbrar", "XML", "nunca repregunta",
              "no los pidas",
              # AC-3 y GATE 2
              "Toda clave de catálogo que aparezca en `texto` va en `claves`",
              "no está cargado (p. ej. c_TipoCadenaPago)", "Llámala siempre antes de responder",
              "tal como la hizo el usuario",
              # T-13: reglas de búsqueda y de consulta de catálogo
              "copiada y pegada palabra por palabra", "Nunca repitas la consulta de la primera búsqueda",
              "no entregues la respuesta sin haber llamado antes consultar_catalogo",
              # T-14: atribución por ruta de sección, comprobante de retenciones, forma de la respuesta
              "tiene que terminar exactamente en el campo", "No cites un fragmento que no usaste",
              "llama otra vez a buscar con X", "repítelo con sus palabras",
              "comprobante de retenciones e información de pagos", "no es de Ingreso, Egreso o Pago",
              "no está dentro de lo que cubro", "no pidas datos ni ofrezcas revisarlo", "la primera palabra es",
              "nunca abras con una"):
        assert s in agente.PROMPT, s
    assert "no está cargado (p. ej. c_ClaveProdServ)" not in agente.PROMPT


def test_valida_a_la_primera(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"}), ("consultar_catalogo", G03)],
                      {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": [G03]})
    salida, rechazos = correr(ag)
    assert rechazos == []
    assert salida.claves == [agente.Clave("c_UsoCFDI", "G03")]


def test_cita_inventada(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"})],
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:99"], "claves": []},
                      {"tipo": "respuesta", "texto": "x", "citas": [USO], "claves": []})
    salida, rechazos = correr(ag)
    assert salida.citas == [USO]
    assert len(rechazos) == 1 and "faq:99" in rechazos[0]


def test_clave_inventada(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"})],
                      {"tipo": "respuesta", "texto": "x", "citas": [USO],
                       "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}]},
                      {"tipo": "respuesta", "texto": "x", "citas": [USO], "claves": [G03]})
    _, rechazos = correr(ag)
    assert rechazos == ["Corrige la salida: La clave G99 no existe en c_UsoCFDI."]


def test_catalogo_inexistente(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"})],
                      {"tipo": "respuesta", "texto": "x", "citas": [USO],
                       "claves": [{"catalogo": "c_Inventado", "clave": "X1"}]},
                      {"tipo": "respuesta", "texto": "x", "citas": [USO], "claves": []})
    _, rechazos = correr(ag)
    assert len(rechazos) == 1
    assert "c_Inventado" in rechazos[0] and "no está cargado" in rechazos[0]


def test_clave_de_catalogo_no_cargado(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:26"})],
                      {"tipo": "respuesta", "texto": "Usa 84121500.", "citas": ["faq:26"],
                       "claves": [{"catalogo": "c_ClaveProdServ", "clave": "84121500"}]})
    _, rechazos = correr(ag)
    assert rechazos == []


def test_clave_no_cargada_sin_evidencia(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:12"})],
                      {"tipo": "respuesta", "texto": "Usa 84121500.", "citas": ["faq:12"],
                       "claves": [{"catalogo": "c_ClaveProdServ", "clave": "84121500"}]},
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    _, rechazos = correr(ag)
    assert len(rechazos) == 1 and "84121500" in rechazos[0]


def test_agotado(agente_falso):
    ag = agente_falso([], {"tipo": "respuesta", "texto": "x", "citas": ["faq:99"], "claves": []})
    e = anyio.run(agente.ejecutar, ag, "¿…?")
    assert e.respuesta == agente.Respuesta("no_encontrado", agente.NO_VERIFICADA, [], [])
    assert not e.verificada


def test_avance():
    def f(nombre, args=None):
        return agente.avance(FunctionToolCallEvent(ToolCallPart(nombre, args)))
    assert f("buscar", {"consulta": "G99"}) == "Buscando en la documentación…"
    assert f("leer_fragmento", {"id": "faq:12"}) == "Leyendo un fragmento…"
    assert f("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"}) == "Consultando c_UsoCFDI…"
    assert f("consultar_catalogo", {"catalogo": "G03"}) == "Consultando un catálogo…"
    assert f("consultar_catalogo", {"catalogo": "c_UsoCFDI G03"}) == "Consultando un catálogo…"
    assert f("consultar_catalogo", "{no es json") == "Consultando un catálogo…"
    assert f("listar_catalogos") == "Revisando qué catálogos hay…"
    assert f("otra") is None
    salida = ToolCallPart("final_result", {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    assert agente.avance(OutputToolCallEvent(salida)) == "Revisando citas y claves…"
    assert agente.avance(FunctionToolResultEvent(ToolReturnPart("buscar", [], tool_call_id="1"))) is None


AVANCE_GUION = [("buscar", {"consulta": "uso G99"}), ("leer_fragmento", {"id": "faq:12"}),
                ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"})]
AVANCE_SALIDAS = ({"tipo": "respuesta", "texto": "Usa G99.", "citas": ["faq:99"],
                   "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}]},
                  {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": [G03]})


def test_ejecutar_con_eventos(agente_falso):
    mensajes = []

    async def eventos(m):
        mensajes.append(m)

    e = anyio.run(agente.ejecutar, agente_falso(AVANCE_GUION, *AVANCE_SALIDAS), "¿Qué uso pongo?", eventos)
    assert mensajes == ["Buscando en la documentación…", "Leyendo un fragmento…", "Consultando c_UsoCFDI…",
                        "Revisando citas y claves…", "Revisando citas y claves…"]
    for m in mensajes:
        assert not any(x in m for x in ("G99", "faq:99", "faq:12", "G03", "anexo20"))
    assert e.verificada and len(e.rechazos) == 1
    sin = anyio.run(agente.ejecutar, agente_falso(AVANCE_GUION, *AVANCE_SALIDAS), "¿Qué uso pongo?")
    assert e.respuesta == sin.respuesta
