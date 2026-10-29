import pytest
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.toolsets import FunctionToolset

from cfdi_agente import agente

# Misma forma que las herramientas reales de cfdi-mcp (reportes de T-2 y T-3).
FRAGMENTOS = {
    "anexo20:I/Receptor/UsoCFDI": {
        "id": "anexo20:I/Receptor/UsoCFDI", "documento": "anexo20", "tipo": "campo",
        "seccion": "Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI",
        "texto": "UsoCFDI: clave del uso que dará el receptor al comprobante (c_UsoCFDI)."},
    "faq:12": {
        "id": "faq:12", "documento": "faq", "tipo": "pregunta",
        "seccion": "Preguntas frecuentes Anexo 20 v4.0 › Pregunta 12", "texto": "Pregunta 12. …"},
}


def buscar(consulta: str, n: int = 5) -> list[dict]:
    return list(FRAGMENTOS.values())[:n]


def leer_fragmento(id: str) -> dict:
    return FRAGMENTOS[id]


def consultar_catalogo(catalogo: str, clave: str | None = None, texto: str | None = None) -> dict:
    return {"catalogo": catalogo, "total": 1, "mensaje": None,
            "entradas": [{"clave": "G03", "descripcion": "Gastos en general.", "atributos": {}}]}


@pytest.fixture
def agente_falso():
    """Fábrica: un agente cuyo modelo hace `llamadas` [(herramienta, args)] en orden y luego entrega `salida`."""
    def crear(llamadas, salida):
        def modelo(mensajes, info):
            i = len(mensajes) // 2  # pedido, respuesta, pedido…: una vuelta por llamada
            if i < len(llamadas):
                return ModelResponse(parts=[ToolCallPart(*llamadas[i])])
            return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, salida)])
        return agente.crear(FunctionModel(modelo), FunctionToolset([buscar, leer_fragmento, consultar_catalogo]))
    return crear
