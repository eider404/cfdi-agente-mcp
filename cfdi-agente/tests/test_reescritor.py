import anyio
from pydantic_ai.messages import ModelResponse, TextPart, UserPromptPart
from pydantic_ai.models.function import FunctionModel

from cfdi_agente import reescritor

USO = "anexo20:I/Receptor/UsoCFDI"
TURNOS = [("¿Qué uso de CFDI pongo si le vendo papelería a un cliente en RESICO?",
           {"tipo": "respuesta", "texto": "Pon G01.", "citas": [{"id": USO, "seccion": "Receptor › UsoCFDI"}],
            "claves": [{"catalogo": "c_UsoCFDI", "clave": "G01"}], "aviso": "Verifica con tu contador."}),
          ("¿y si es PPD?", {"tipo": "repregunta", "texto": "¿Qué compraste?", "citas": [], "claves": [],
                             "aviso": "Verifica con tu contador."})]
ULTIMA = "¿y para persona moral?"


def test_entrada():
    texto = reescritor.entrada(TURNOS, ULTIMA)
    for pregunta, respuesta in TURNOS:
        assert pregunta in texto and respuesta["tipo"] in texto and respuesta["texto"] in texto
    assert ULTIMA in texto
    assert USO not in texto and "c_UsoCFDI" not in texto  # sin fragmentos, citas ni claves


def test_reescribir():
    visto = {}

    def modelo(mensajes, info):
        visto["prompt"] = next(p.content for m in mensajes for p in m.parts if isinstance(p, UserPromptPart))
        visto["instrucciones"], visto["herramientas"] = info.instructions, info.function_tools
        return ModelResponse(parts=[TextPart("  ¿Pregunta completa?  ")])

    completa, tokens = anyio.run(reescritor.reescribir, reescritor.crear(FunctionModel(modelo)), TURNOS, ULTIMA)
    assert completa == "¿Pregunta completa?"
    assert visto["prompt"] == reescritor.entrada(TURNOS, ULTIMA)
    assert visto["instrucciones"] == reescritor.PROMPT.strip() and visto["herramientas"] == []
    assert set(tokens) == {"entrada", "salida"}


def test_crear_sin_razonamiento():
    assert reescritor.crear("test").model_settings is None
