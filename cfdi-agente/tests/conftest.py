import json

import pytest
from pydantic_ai import ModelRetry
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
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
    "faq:26": {
        "id": "faq:26", "documento": "faq", "tipo": "pregunta",
        "seccion": "Preguntas frecuentes Anexo 20 v4.0 › Pregunta 26",
        "texto": "Pregunta 26. … La clave de productos o servicios que pueden utilizar es la “84121500” "
                 "(Instituciones bancarias), contenida en el catálogo c_ClaveProdServ del Anexo 20."},
    "nomina12:II/Percepciones/TotalExento": {
        "id": "nomina12:II/Percepciones/TotalExento", "documento": "nomina12", "tipo": "campo",
        "seccion": "Guía de llenado Nómina 1.2, II. Complemento de nómina › Percepciones › TotalExento",
        "texto": "Es la suma de todas las percepciones exentas que se relacionan en el comprobante.\n"
                 "TipoPercepcion= 002 | Concepto= Gratificación Anual (Aguinaldo) | ImporteExento= 100.00"},
    "nomina12:II/Nomina/TipoNomina": {
        "id": "nomina12:II/Nomina/TipoNomina", "documento": "nomina12", "tipo": "campo",
        "seccion": "Guía de llenado Nómina 1.2, II. Complemento de nómina › Nomina › TipoNomina",
        "texto": "Ejemplo: TipoNomina= O\nc_TipoNomina | Descripción\nO | Nómina ordinaria\nE | Nómina extraordinaria"},
    "nomina12:II/Receptor/PeriodicidadPago": {
        "id": "nomina12:II/Receptor/PeriodicidadPago", "documento": "nomina12", "tipo": "campo",
        "seccion": "Guía de llenado Nómina 1.2, II. Complemento de nómina › Receptor › PeriodicidadPago",
        "texto": "… · Nodo Receptor · Campo PeriodicidadPago\nSi el tipo de nómina es extraordinaria, se debe registrar la clave 99 "
                 "(Otra Periodicidad)."},
    "nomina12:II/Receptor/Banco": {
        "id": "nomina12:II/Receptor/Banco", "documento": "nomina12", "tipo": "campo",
        "seccion": "Guía de llenado Nómina 1.2, II. Complemento de nómina › Receptor › Banco",
        "texto": "Ejemplo:Banco=002\nc_Banco | Descripción | Nombre o razón social\n002 | BANAMEX | Banco Nacional de "
                 "México, S.A."},
    "nomina12:ap3/24": {
        "id": "nomina12:ap3/24", "documento": "nomina12", "tipo": "pregunta",
        "seccion": "Guía de llenado Nómina 1.2, Apéndice 3 Preguntas y respuestas sobre el Complemento de nómina versión "
                   "1.2 › Pregunta 24",
        "texto": "Pregunta 24. Cuando se deba emitir un CFDI que sustituye a otro CFDI, ¿Qué debo hacer?\n1. Se debe "
                 "emitir el comprobante que contiene los datos correctos, registrando la clave “04” (Sustitución de los "
                 "CFDI previos).\n2. Al registrar la solicitud de cancelación se debe seleccionar la opción “01” "
                 "Comprobante emitido con errores con relación."},
}
CATALOGOS = {"c_UsoCFDI": {"G03": "Gastos en general."},
             "c_TipoRelacion": {"04": "Sustitución de los CFDI previos."}}
TROZO = 20  # caracteres por trozo de streaming: la salida llega en partes, como con un modelo real


def buscar(consulta: str, n: int = 8) -> list[dict]:
    return list(FRAGMENTOS.values())[:n]


def leer_fragmento(id: str) -> dict:
    if id not in FRAGMENTOS:  # MCPToolset entrega así el error de herramienta de cfdi-mcp
        raise ModelRetry(f"No existe el fragmento {id}; los ids salen de buscar.")
    return FRAGMENTOS[id]


def consultar_catalogo(catalogo: str, clave: str | None = None, texto: str | None = None) -> dict:
    nombre = next((n for n in CATALOGOS if n.lower() == catalogo.strip().lower()), None)
    if nombre is None:  # MCPToolset entrega así el error de herramienta de cfdi-mcp
        raise ModelRetry(f"El catálogo {catalogo} no está cargado.")
    entradas = [{"clave": c, "descripcion": d, "atributos": {}} for c, d in CATALOGOS[nombre].items()
                if clave is None or c == clave.strip()]
    return {"catalogo": nombre, "total": len(entradas), "entradas": entradas,
            "mensaje": None if entradas else f"La clave {clave} no existe en {nombre}."}


def listar_catalogos() -> list[dict]:
    return [{"nombre": n, "entradas": len(e)} for n, e in CATALOGOS.items()]


class Herramientas(FunctionToolset):
    """FunctionToolset con direct_call_tool, como MCPToolset: el validador llama así a cfdi-mcp."""

    async def direct_call_tool(self, name, args):
        return self.tools[name].function(**args)


@pytest.fixture
def agente_falso():
    """Fábrica: un agente cuyo modelo hace `llamadas` [(herramienta, args)] en orden y luego entrega `salidas`, una
    por intento (la última se repite si el validador la sigue rechazando); también en streaming. La salida que no
    dice su `comprobante` va como "general"."""
    def crear(llamadas, *salidas):
        salidas = [{"comprobante": "general", **s} for s in salidas]

        def modelo(mensajes, info):
            i = len(mensajes) // 2  # pedido, respuesta, pedido…: una vuelta por llamada o por intento rechazado
            if i < len(llamadas):
                return ModelResponse(parts=[ToolCallPart(*llamadas[i])])
            salida = salidas[min(i - len(llamadas), len(salidas) - 1)]
            return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, salida)])

        async def flujo(mensajes, info):  # lo mismo en streaming: run lo pide cuando hay event_stream_handler
            parte = modelo(mensajes, info).parts[0]
            args = json.dumps(parte.args)
            yield {0: DeltaToolCall(parte.tool_name, args[:TROZO], tool_call_id=parte.tool_call_id)}
            for i in range(TROZO, len(args), TROZO):
                yield {0: DeltaToolCall(json_args=args[i:i + TROZO])}
        return agente.crear(FunctionModel(modelo, stream_function=flujo),
                            Herramientas([buscar, leer_fragmento, consultar_catalogo, listar_catalogos]))
    return crear


@pytest.fixture(autouse=True)
def sin_registro(monkeypatch):
    """Las pruebas no escriben registro salvo que lo enciendan ellas."""
    monkeypatch.delenv("CFDI_REGISTRO", raising=False)
