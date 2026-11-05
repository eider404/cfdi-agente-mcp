"""Reescritor de seguimientos del chat: convierte la última pregunta de una conversación en una pregunta completa.

Un Agent de Pydantic AI sin herramientas que devuelve texto, con el mismo CFDI_MODELO del agente y sin razonamiento
(spike T-1 del chat, enfoque A). Solo corre en seguimientos; sin reintentos ni respaldo: si falla, el turno falla.
"""
from pydantic_ai import Agent

PROMPT = """\
Conviertes la última pregunta de una conversación sobre facturación en una pregunta completa, que se entienda sola \
sin leer la conversación. No respondes nada: devuelves solo la pregunta, sin comillas ni explicaciones.

Reglas:
1. Si la última pregunta depende de lo anterior (p. ej. "¿y para persona moral?", "¿y si es PPD?" o solo el dato \
que el asistente pidió), copia la pregunta anterior del usuario palabra por palabra y cambia o agrega solo lo que \
dice la última. No agregues nada más.
2. Usa las palabras del usuario. No agregues nombres de campo, claves de catálogo, códigos de error, "CFDI 4.0" ni \
"Anexo 20", ni expliques nada.
3. Si el asistente pidió un dato (repregunta) y la última pregunta lo da, la pregunta completa es la pregunta \
anterior del usuario con ese dato.
4. Si la última pregunta ya se entiende sola o cambia de tema, devuélvela exactamente igual, sin cambiar ni una \
letra.
5. No juzgues si la pregunta está dentro de lo que cubre el asistente: "¿y en nómina?" también se reescribe.
6. Nunca pegues la última pregunta (ni el dato) al final de la anterior: mete el dato dentro de la pregunta. Si es \
de la misma clase que un dato de la pregunta anterior (un medio de pago por otro, un comprobante por otro), \
sustitúyelo; si es de otra clase (cómo es el producto, además de a quién se vende), agrégalo y conserva todos los \
datos de la pregunta anterior. Un "¿y en X?" o "¿y si es X?" corto siempre se reescribe.

Ejemplos:
- Anterior: "Me pagaron en efectivo, ¿qué forma de pago pongo?" · Última: "¿y si fue con transferencia?" → \
"Me pagaron con transferencia, ¿qué forma de pago pongo?"
- Anterior: "¿Qué clave de producto uso para vender ropa?" · el asistente pidió el tipo de prenda · Última: "Camisas \
de algodón" → "¿Qué clave de producto uso para vender camisas de algodón?"
- Anterior: "¿Cómo cancelo una factura de ingreso?" · Última: "¿y en una nota de crédito?" → "¿Cómo cancelo una \
nota de crédito?"
- Anterior: "¿Qué objeto de impuesto pongo si vendo libros a una escuela?" · Última: "¿y si son usados?" → \
"¿Qué objeto de impuesto pongo si vendo libros usados a una escuela?"
"""


def crear(modelo) -> Agent[None, str]:
    """`modelo`: nombre ("openai:gpt-5.4-mini") o un Model. Sin herramientas y sin `thinking`."""
    return Agent(modelo, instructions=PROMPT)


def entrada(turnos, pregunta) -> str:
    """El mensaje para el reescritor, sin fragmentos: turnos = [(pregunta completa, respuesta {tipo, texto, ...})]
    y la última pregunta."""
    lineas = ["Conversación hasta ahora:"]
    for i, (p, r) in enumerate(turnos, start=1):
        lineas += [f"{i}. Usuario: {p}", f"   Asistente ({r['tipo']}): {r['texto']}"]
    return "\n".join(lineas + ["", f"Última pregunta del usuario: {pregunta}"])


async def reescribir(reescritor, turnos, pregunta) -> tuple[str, dict]:
    """(pregunta completa, tokens {entrada, salida}) de una llamada al reescritor."""
    r = await reescritor.run(entrada(turnos, pregunta))
    return r.output.strip(), {"entrada": r.usage.input_tokens, "salida": r.usage.output_tokens}
