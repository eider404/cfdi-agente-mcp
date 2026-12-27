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
POR_ID = {  # solo los da leer_fragmento
    "nomina12:II/OtrosPagos/OtroPago/TipoOtroPago": {
        "id": "nomina12:II/OtrosPagos/OtroPago/TipoOtroPago", "documento": "nomina12", "tipo": "campo",
        "seccion": "Guía de llenado Nómina 1.2, II. Complemento de nómina › OtrosPagos › OtroPago › TipoOtroPago",
        "texto": "… · Nodo OtrosPagos/OtroPago · Campo TipoOtroPago\nc_TipoOtroPago | Descripción\n002 | Subsidio para el "
                 "empleo (efectivamente entregado al trabajador).\n003 | Viáticos.\n007 | ISR ajustado por subsidio.\n"
                 "008 | Subsidio efectivamente entregado que no correspondía.\n999 | Pagos distintos a los listados.\n"
                 "Del Apéndice 1 de la guía: Nota 13: Subsidio para el empleo efectivamente entregado: …"},
    "nomina12:ap6/sueldos/deducciones": {
        "id": "nomina12:ap6/sueldos/deducciones", "documento": "nomina12", "tipo": "apéndice",
        "seccion": "Guía de llenado Nómina 1.2, Apéndice 6 … › Régimen de sueldos › Deducciones",
        "texto": "… · Catálogo c_TipoDeduccion\nTipo Deduccion | Descripción\n004 | Otros\n071 | Ajuste en Subsidio para "
                 "el empleo (efectivamente entregado al trabajador)\n107 | Ajuste al Subsidio Causado\nDel Apéndice 1 de "
                 "la guía: Nota 13: Subsidio para el empleo efectivamente entregado: …"},
    "nomina12:ap6/sueldos/percepciones": {
        "id": "nomina12:ap6/sueldos/percepciones", "documento": "nomina12", "tipo": "apéndice",
        "seccion": "Guía de llenado Nómina 1.2, Apéndice 6 … › Régimen de sueldos › Percepciones",
        "texto": "… · Catálogo c_TipoPercepcion\nTipo Percepción | Descripción\n014 | Subsidios por incapacidad | Gravado"},
}
CATALOGOS = {"c_UsoCFDI": {"G03": "Gastos en general."},
             "c_TipoRelacion": {"04": "Sustitución de los CFDI previos."}}
TROZO = 20  # caracteres por trozo de streaming: la salida llega en partes, como con un modelo real


def buscar(consulta: str, n: int = 8) -> list[dict]:
    return list(FRAGMENTOS.values())[:n]


def leer_fragmento(id: str) -> dict:
    vistos = FRAGMENTOS | POR_ID
    if id not in vistos:  # MCPToolset entrega así el error de herramienta de cfdi-mcp
        raise ModelRetry(f"No existe el fragmento {id}; los ids salen de buscar.")
    return vistos[id]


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


OTRO_PAGO = "nomina12:II/OtrosPagos/OtroPago/TipoOtroPago"
DEDUCCIONES = "nomina12:ap6/sueldos/deducciones"


def de_nomina(texto, cita=OTRO_PAGO, clave=None, catalogo="c_TipoOtroPago", **otros) -> dict:
    """Una salida del modelo sobre el recibo de nómina."""
    return {"tipo": "respuesta", "comprobante": "nomina", "citas": [cita],
            "claves": [{"catalogo": catalogo, "clave": clave}] if clave else [], "texto": texto, **otros}


# Un texto que nombra el subsidio tarde y sin clave: el aviso no se puede decidir con el primer trozo.
SIN_CLAVE = de_nomina("El monto entregado va en el campo Importe del nodo OtroPago y se suma en TotalOtrosPagos. Así se "
                      "registra el subsidio para el empleo en el recibo.")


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
