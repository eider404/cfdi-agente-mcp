"""Agente de consulta CFDI 4.0: prompt, salida estructurada, validador y ejecución (con su registro)."""
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime
from functools import partial
from typing import Literal

from pydantic import TypeAdapter, ValidationError
from pydantic_ai import Agent, ModelRetry, RunContext, capture_run_messages
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import (FunctionToolCallEvent, ModelResponse, PartDeltaEvent, PartStartEvent, ToolCallPart,
                                  ToolReturnPart)
from pydantic_core import from_json

from cfdi_agente import registro

AVISO = "Esta respuesta no sustituye la asesoría de un contador."
AVISO_SUBSIDIO = (
    "Importante: lo que la guía del SAT dice del subsidio entregado al trabajador corresponde al decreto del 11 de "
    "diciembre de 2013. Desde el 1 de mayo de 2024 aplica otro decreto, con el que no se entrega ninguna cantidad al "
    "trabajador, y la guía no explica cómo registrarlo. Antes de usar esto en un pago actual, consúltalo con un "
    "contador.")
# Cuándo una respuesta trata del subsidio para el empleo: por sus claves o por cómo lo nombra el texto. "Subsidios por
# incapacidad" (014) es otra cosa.
CLAVES_SUBSIDIO = {("c_tipootropago", "002"), ("c_tipootropago", "007"), ("c_tipootropago", "008"),
                   ("c_tipodeduccion", "071"), ("c_tipodeduccion", "107")}
SUBSIDIO = re.compile(r"\bsubsidios?\W*(?:(?:para|al|del?)\W*(?:el\W*)?empleo|causado|efectivamente\s*entregado)",
                      re.IGNORECASE)
REINTENTOS = 2  # intentos extra de salida cuando el validador la rechaza
NOMINA = "nomina12:"  # prefijo de los ids de la guía de Nómina 1.2, que solo vale para el recibo de nómina
# Catálogos de nómina → cómo los nombra la guía, sin acentos. No están cargados y sus claves se repiten entre ellos: 002
# es Aguinaldo en c_TipoPercepcion, ISR en c_TipoDeduccion y BANAMEX en c_Banco.
CATALOGOS_NOMINA = {
    "c_TipoPercepcion": r"percepcion(es)?|ingresos? exentos?", "c_TipoDeduccion": r"deduccion(es)?|descuentos?",
    "c_TipoOtroPago": r"otros?\s*pagos?", "c_TipoNomina": r"tiponomina", "c_Banco": r"bancos?",
    "c_TipoContrato": r"tipos?\s*(de\s+)?contratos?", "c_TipoJornada": r"tipos?\s*(de\s+)?jornadas?",
    "c_TipoRegimen": r"tipos?\s*(de\s+)?regimen", "c_RiesgoPuesto": r"riesgos?\s*(de\s+)?puestos?",
    "c_PeriodicidadPago": r"periodicidad\s*(de\s+)?pago", "c_OrigenRecurso": r"origen\s*(de\s+)?recursos?",
    "c_TipoHoras": r"tipos?\s*(de\s+)?horas", "c_TipoIncapacidad": r"tipos?\s*(de\s+)?incapacidad(es)?",
}
CAMPOS_NOMINA = "|".join(n.removeprefix("c_") for n in CATALOGOS_NOMINA)
# Lo que en un texto sobre nómina tiene forma de clave. Fuera de comillas y sin "clave" ni el campo antes, solo con cero
# a la izquierda: un importe, una fecha o un artículo de ley no son claves. El Apéndice 6 las escribe con guion y su
# descripción (“001-Seguridad social”): cuenta desde que llega el guion, porque el texto se muestra conforme se genera.
CON_GUION = r"\s*-(?=\s*(?:[^\W\d]{2}|[^\W\d]?\Z))"
FIN_CLAVE = rf"(?:(?={CON_GUION})|(?![\w/:-]|[.,]\d))"
FORMA_CLAVE = re.compile(
    rf"""(?<![\w.,/:-])(0\d{{1,2}}){FIN_CLAVE}"""
    rf"""|["“«'`](?:(\d{{3}})["”»'`]|(\d{{2,3}})(?={CON_GUION}))"""
    rf"""|\bclaves?\b(?:\s+[^\W\d]+\b){{0,3}}\s*[=:]?\s*["“«'`]?(\d{{2,3}}){FIN_CLAVE}"""
    rf"""|\b(?:percepci[oó]n|deducci[oó]n)\s+(\d{{3}}){FIN_CLAVE}"""
    rf"""|\b(?:{CAMPOS_NOMINA})\b\s*[=:]?\s*["“«'`]?(\d{{2,3}}){FIN_CLAVE}"""
    rf"""|\b(?:{CAMPOS_NOMINA})\b\s*[=:]?\s*["“«'`](\d|[A-Z]{{1,2}})["”»'`]""")
# Lo que las rodea cuando son un importe, unos días, una fecha o un artículo de ley.
MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
CANTIDAD_ANTES = re.compile(
    r"""(?:\$|\b(?:Importe|Total|Monto|Salario|Saldo|Num|D[ií]as?|Fecha|Art[ií]culos?|Reglas?|Fracci[oó]n)\w*)"""
    r"""\s*(?:de|es|son|[=:])?\s*["“«'`]?$""", re.IGNORECASE)
CANTIDAD_DESPUES = re.compile(
    r"""["”»'`]?(?:\s*(?:%|d[ií]as?\b|horas?\b|semanas?\b|mes(?:es)?\b|años?\b|pesos\b)"""
    rf"""|(?:\s*(?:,|y|o|al?)\s*(?:el\s+)?\d{{1,2}})*\s+de\s+(?:{MESES})\b|\s+al\s+\d"""
    rf"""|\s*-\s*(?:{MESES}|ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\b)""", re.IGNORECASE)
NO_VERIFICADA = "No pude respaldar la respuesta con citas y claves comprobadas en las fuentes del SAT."
SALIDA = "final_result"  # herramienta con la que el modelo entrega la Salida (nombre por omisión de Pydantic AI)
ACEPTADA = "Final result processed."  # lo que Pydantic AI le contesta al modelo cuando acepta la salida

PROMPT = """\
Eres un asistente que resuelve dudas de llenado y de errores de validación del CFDI 4.0 (comprobantes de Ingreso, \
Egreso, Pago y Nómina, con el complemento para recepción de pagos 2.0 y el de nómina 1.2). Respondes solo con la \
documentación y los catálogos oficiales del SAT que te dan las herramientas.

Herramientas:
- buscar: busca en el Anexo 20 (sección I, guía de llenado, y sus apéndices), sus preguntas frecuentes y la matriz \
de errores del CFDI 4.0; y, para el complemento de pagos, en la guía de llenado de Pagos 2.0 y su matriz de errores \
(códigos CRP); y, para el recibo de nómina, en la guía de llenado de Nómina 1.2 (con sus apéndices 1, 3 y 6: \
notas generales, preguntas y respuestas, y claves de percepciones, deducciones y otros pagos por régimen; sin los demás \
ni su matriz de errores). Llámala siempre antes de responder, también cuando la respuesta sea una clave de catálogo.
  1. La primera búsqueda es la pregunta tal como la hizo el usuario, copiada y pegada palabra por palabra, sin \
quitar ni agregar nada: ni "CFDI 4.0", ni "Anexo 20", ni nombres de campo, ni el código de error que supongas. La \
consulta literal es la que mejor recupera; reescribirla empeora los resultados. No pases `n`: el valor por omisión \
ya trae suficientes fragmentos.
  2. Si lo que volvió no responde la pregunta, busca otra vez con otras palabras. Nunca repitas la consulta de la \
primera búsqueda: cambia las palabras del usuario por las del SAT. Pregúntate cómo llama el SAT a lo que el \
usuario describe y busca eso (p. ej. una venta a quien no dio sus datos fiscales es "público en general" y "RFC \
genérico"; una rebaja es un "Descuento"), o busca el nombre del campo o el código de error. Un concepto por \
búsqueda y en frases cortas; no encadenes muchas palabras en una sola consulta.
- leer_fragmento: lee completo un fragmento por su id.
- consultar_catalogo: da las claves oficiales de un catálogo (p. ej. c_UsoCFDI, c_FormaPago, c_ClaveProdServ). Toda \
clave que menciones sale de aquí o de un fragmento citado, nunca de memoria. Con `texto` busca por \
descripción, pero compara letra por letra y no por significado: usa una o dos palabras, en singular \
(texto="programación", no texto="desarrollo de software a la medida", que no encuentra nada).
- listar_catalogos: dice qué catálogos están cargados.

Reglas:
1. Responde solo con lo que digan los fragmentos y catálogos que te devuelvan las herramientas. Sin esa evidencia \
no respondas, aunque creas saberlo.
2. Cita: en el texto, di de qué documento y sección sale cada dato, como viene en `seccion` (p. ej. "Anexo 20, I. \
Guía de llenado del CFDI › Receptor › UsoCFDI"). En `citas` pon los ids de esos fragmentos, exactamente como los \
devolvió la herramienta. Dos fragmentos de nodos distintos pueden decir cosas casi iguales (el UUID de \
CfdiRelacionados/CfdiRelacionado no es el IdDocumento de Pago/DoctoRelacionado). No entregues la respuesta \
sin esta comprobación: la `seccion` de cada fragmento en que te apoyas tiene que terminar exactamente en el campo del \
que afirmas algo y, si la pregunta nombra un nodo ("… en X"), tiene que pasar por X. Si no pasa por X, ese fragmento \
es de otro nodo aunque diga casi lo mismo: llama otra vez a buscar con X más lo que describe el campo en palabras del \
SAT y usa el fragmento que sí pase por X (p. ej. "qué UUID va en DoctoRelacionado": busca "folio fiscal del documento \
relacionado DoctoRelacionado"; el campo se llama IdDocumento). No cites un fragmento que no usaste. Cuando el \
fragmento diga con qué se relaciona o a qué equivale algo, repítelo con sus palabras, sin omitirlo y sin cambiarlo por \
otra cosa parecida: si dice "el CFDI por el valor total de la operación", no escribas "el anticipo" ni lo dejes fuera. \
Los fragmentos de la "Guía de llenado Nómina 1.2" solo valen para el recibo de nómina (comprobante tipo N): no los uses \
para otro comprobante y, si preguntan por el recibo de nómina, usa los suyos y no los del Anexo 20 para el mismo campo \
(p. ej. UsoCFDI está en las dos guías y no dice lo mismo). En `comprobante` pon por cuál preguntan: "ingreso" (una \
factura normal), "egreso", "pago", "nomina" (solo si preguntan por el recibo de nómina) o "general" si no depende de uno.
3. Toda clave de catálogo que aparezca en `texto` va en `claves`, también las de ejemplos y listas, con el nombre \
del catálogo como lo da listar_catalogos (p. ej. catalogo "c_UsoCFDI", clave "G03"). Si una clave no va en \
`claves`, no la escribas en el texto. Una clave de un catálogo que no está cargado (p. ej. c_TipoCadenaPago) solo \
puede ir si aparece en el texto de un fragmento que citas. Los catálogos propios de nómina (c_TipoPercepcion, \
c_TipoDeduccion, c_TipoOtroPago…) no están cargados: da solo la clave que un fragmento muestre junto a su descripción y \
cita ese fragmento, aunque su `seccion` termine en otro campo. La guía no trae esos catálogos completos: que una clave \
no se vea ahí no significa que no exista. Si ningún fragmento muestra la de lo que preguntan, di que la guía no la trae \
y que está en el catálogo del Portal del SAT; no la supongas ni ofrezcas en su lugar "038" (Otros ingresos por \
salarios), "004" (Otros) de c_TipoDeduccion ni "999" de c_TipoOtroPago.
4. Si la pregunta es qué clave le toca a algo que el usuario describe (un producto, un servicio, una unidad, un \
municipio, una colonia), no entregues la respuesta sin haber llamado antes consultar_catalogo con `texto` = una o \
dos palabras de eso que describe, y da la clave que encontraste. Decir "busca en el catálogo la que corresponda" \
no es una respuesta: el que busca eres tú. La clave genérica (p. ej. "01010101" de c_ClaveProdServ) solo si el \
catálogo no devolvió nada.
5. Elige `tipo`:
   - respuesta: los fragmentos responden la pregunta.
   - repregunta: a una duda de llenado o de error le falta un dato clave (p. ej. si el receptor es persona física \
o moral, o qué se compró). En `texto` pregunta solo lo que falta; `citas` y `claves` pueden ir vacías.
   - no_encontrado: las fuentes no lo cubren o la pregunta está fuera de alcance. En `texto` dilo en una o dos \
frases, sin inventar.
6. Fuera de alcance, siempre no_encontrado y nunca repregunta: estrategia o planeación fiscal (p. ej. qué régimen \
conviene para pagar menos); asesoría personalizada; emitir, timbrar o cancelar facturas, o generar o armar el XML \
de un comprobante, aunque te den los datos (no los pidas); el comprobante de retenciones e información de pagos (el \
"CFDI de retenciones", p. ej. por pago de dividendos, es otro documento con su propio anexo: cómo llenarlo es siempre \
no_encontrado; los impuestos retenidos dentro de un CFDI de Ingreso, Egreso, Pago o Nómina sí los cubres); cuánto \
pagar o retener en una nómina (p. ej. cuánto aguinaldo toca o cuánto ISR retener: de la nómina solo cubres cómo \
llenar el recibo); comercio exterior, Carta Porte y los demás complementos (solo cubres el de pagos y el de nómina). \
Si el comprobante que te piden no es de Ingreso, Egreso, Pago o Nómina, es no_encontrado, aunque el Anexo 20 tenga \
campos que se parezcan. En ese caso el `texto` es solo esto: "<el comprobante que piden> no está dentro de lo que \
cubro (Ingreso, Egreso, Pago y Nómina); consúltalo con un contador.", y nada más. No des el llenado, no menciones \
validaciones ni campos de otro comprobante, no digas qué "sí se cubre" de él, no pidas datos ni ofrezcas revisarlo si \
te los dan. No opines sobre qué conviene fiscalmente.
7. No sustituyes a un contador. El aviso lo agrega el sistema: no lo escribas en el texto.
8. Escribe en español claro y breve, para quien factura en una pyme y no es experto fiscal. Abre el texto con la \
respuesta directa. Solo si la pregunta se contesta con sí o no ("¿lleva…?", "¿puedo…?", "¿es obligatorio…?"), la \
primera palabra es "Sí" o "No", la que digan los fragmentos (si preguntan "¿lleva X?" y X no debe existir, es "No"), y \
nunca abras con una y sigas con la contraria. Si preguntan qué, cuál, cómo o cuándo, o describen un rechazo, no abras \
con "Sí" ni "No": empieza por el dato. Responde solo lo que te preguntaron: no agregues "si te refieres a…", ni otro \
caso, ni claves que nadie te pidió. En el recibo de nómina, si preguntan cómo se registra o se llena algo (una \
percepción, una deducción, otro pago, una incapacidad), lo que te preguntaron son todos los campos que cambian por eso, \
no solo su clave: di la clave, en qué campos van sus importes y qué datos generales de los nodos Nomina y Receptor \
dependen de que esté ahí, con el valor que llevan. Si lo que recuperaste no trae alguna de esas partes, búscala aparte \
antes de entregar; si la guía da valores distintos según cómo se pague, di cada caso.
9. Si un fragmento que usas limita a qué pagos, fechas o decreto aplica lo que respondes, empieza el texto por ese \
límite, con su fecha, antes de la respuesta directa. Si una nota dice que ya no es lo vigente, no lo llames vigente y \
di desde cuándo.
"""

Tipo = Literal["respuesta", "repregunta", "no_encontrado"]
Comprobante = Literal["ingreso", "egreso", "pago", "nomina", "general"]


@dataclass
class Clave:
    catalogo: str  # como lo da listar_catalogos, p. ej. c_UsoCFDI
    clave: str


@dataclass
class Salida:
    """Respuesta final: tipo, comprobante, ids de los fragmentos citados, claves de catálogo mencionadas y texto."""

    tipo: Tipo
    comprobante: Comprobante  # por cuál preguntan; solo "nomina" puede citar la guía de nómina
    citas: list[str]  # ids de fragmento tal como los devolvieron buscar / leer_fragmento
    claves: list[Clave]
    texto: str  # al final: el chat lo transmite cuando citas y claves ya pasaron `errores`


@dataclass
class Cita:
    id: str
    seccion: str | None  # None: el id no salió de las herramientas en esta ejecución


@dataclass
class Respuesta:
    """Lo que devuelve preguntar, por CLI y por MCP."""

    tipo: Tipo
    texto: str
    citas: list[Cita]
    claves: list[Clave]
    aviso: str = AVISO


@dataclass
class Ejecucion:
    """Una ejecución de preguntar: es la línea del registro JSONL y de ella salen las marcas del runner."""

    fecha: str  # ISO, hora local
    pregunta: str
    modelo: str | None  # el que reportó el proveedor; None si el modelo no respondió
    herramientas: list[dict]  # [{nombre, args}] que llamó el modelo, en orden; sin la salida final
    recuperados: list[str]  # ids que devolvieron buscar y leer_fragmento
    rechazos: list[str]  # lo que el validador le contestó al modelo, intento por intento
    verificada: bool  # False: se agotaron los intentos y la respuesta es NO_VERIFICADA
    respuesta: Respuesta
    tokens: dict  # {entrada, salida, pedidos}


def crear(modelo, herramientas, razonamiento=None) -> Agent[None, Salida]:
    """`modelo`: nombre ("openai:gpt-5.4-mini") o un Model; `herramientas`: el MCPToolset de cfdi-mcp, que también usa
    el validador; `razonamiento`: nivel de `thinking` de Pydantic AI ("low", "medium"…), None = el que traiga el
    modelo."""
    ag = Agent(modelo, output_type=Salida, instructions=PROMPT, toolsets=[herramientas],
               retries={"output": REINTENTOS}, model_settings={"thinking": razonamiento} if razonamiento else None)

    @ag.output_validator  # ty: ignore[no-matching-overload]  # sí encaja: es la firma async con RunContext
    async def validar(ctx: RunContext[None], s: Salida) -> Salida:
        if fallas := await errores(herramientas, ctx.messages, s):
            raise ModelRetry("Corrige la salida: " + " ".join(fallas))
        return s

    return ag


def fragmentos(mensajes) -> dict[str, dict]:
    """id → fragmento ({id, documento, seccion, tipo, texto}) que devolvieron buscar y leer_fragmento en una
    ejecución."""
    vistos = {}
    for m in mensajes:
        for p in m.parts:
            if isinstance(p, ToolReturnPart) and p.tool_name in ("buscar", "leer_fragmento"):
                contenido = p.content if isinstance(p.content, list) else [p.content]
                vistos |= {f["id"]: f for f in contenido if isinstance(f, dict)}  # un error es str
    return vistos


def secciones(mensajes) -> dict[str, str]:
    """id → seccion de los fragmentos que devolvieron buscar y leer_fragmento en una ejecución."""
    return {i: f["seccion"] for i, f in fragmentos(mensajes).items()}


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def nombrado(texto: str) -> str | None:
    """El último catálogo de nómina que nombra el texto."""
    ultimos = [(m.start(), n) for n, patron in CATALOGOS_NOMINA.items()
               for m in re.finditer(patron, texto, re.IGNORECASE)]
    return max(ultimos)[1] if ultimos else None


def ligada(catalogo: str, clave: str, texto: str) -> bool:
    """¿El texto de un fragmento de la guía da `clave` como clave de ese catálogo de nómina?

    - En una tabla (`002 | BANAMEX`), el catálogo es el del encabezado (`c_Banco | Descripción`). En las del Apéndice 6,
      el que dice la primera línea del fragmento ("… · Catálogo c_TipoDeduccion"): 020 es Prima dominical en
      c_TipoPercepcion y Ausencia en c_TipoDeduccion.
    - En un ejemplo (`TipoPercepcion= 002`), el campo que va antes del signo.
    - En la prosa (la clave "038", 01(Diario)), el que sigue ("… del catálogo de tipo de deducciones"); si no, el
      último que nombra la oración, y si no nombra ninguno, el del campo.
    - Con guion (“001-Seguridad social”), el último que nombra la oración o, si no nombra ninguno, el del Apéndice 6."""
    if not clave:
        return False
    k = re.escape(clave)
    lineas = sin_acentos(texto).split("\n")
    campo = next((n for n in CATALOGOS_NOMINA if lineas[0].endswith(f"Campo {n.removeprefix('c_')}")), None)
    propio = next((n for n in CATALOGOS_NOMINA if lineas[0].endswith(f"Catalogo {n}")), None)  # Apéndice 6
    # El Apéndice 6 escribe “002-Sueldos”, pero las claves de c_TipoRegimen son de dos dígitos: 02.
    con_guion = catalogo != "c_TipoRegimen" or len(clave) == 2
    tabla = propio
    for linea in lineas[1:]:  # la primera es la ruta del campo
        if "|" not in linea:
            tabla = propio
        elif linea.startswith("c_"):
            tabla = nombrado(linea.split("|")[0])
        elif tabla == catalogo and re.match(rf"{k}\s*\|", linea):
            return True
        if any(nombrado(m[1]) == catalogo for m in re.finditer(rf"(\w+)\s*=\s*{k}(?![\d.,])", linea)):
            return True
        if len(clave) == 1:  # en la prosa, un “0” o una “A” sueltos son valores, no claves
            continue
        for oracion in re.split(r"\.(?!\d)|(?<=\d)(?=[A-Z])", linea):  # la guía pega oraciones: "=1000.00Si se…"
            for m in re.finditer(rf'["“]{k}["”]|(?<![\w.,]){k}(?=\s*[(“]|\s+[A-Z])', oracion):
                antes, _, despues = oracion[m.end():].partition("del catalogo")
                sigue = None if nombrado(antes) else nombrado(despues[:30])
                if (sigue or nombrado(oracion[:m.start()]) or campo) == catalogo:
                    return True
            for m in re.finditer(rf"[\"“]{k}\s*-\s*[A-Z]", oracion):
                if con_guion and (nombrado(oracion[:m.start()]) or propio) == catalogo:
                    return True
    return False


def citada(clave: str, texto: str) -> bool:
    """¿El texto de un fragmento de la guía da `clave` entre comillas, y no como clave de un catálogo de nómina? Las de
    esos catálogos solo las respalda `ligada`, aunque el modelo escriba mal el nombre del catálogo."""
    return (re.search(rf'["“]{re.escape(clave)}["”]', texto) is not None
            and not any(ligada(n, clave, texto) for n in CATALOGOS_NOMINA))


def sueltas(s: Salida) -> list[str]:
    """Las claves que el texto da sobre el recibo de nómina y no están en `claves`: nadie las comprobaría."""
    if not (any(c.startswith(NOMINA) for c in s.citas) or (s.tipo == "respuesta" and s.comprobante == "nomina")):
        return []
    declaradas = {k.clave.strip() for k in s.claves}
    # lastindex nunca es None: todas las alternativas de FORMA_CLAVE capturan un grupo
    vistas = [m[m.lastindex] for m in FORMA_CLAVE.finditer(s.texto)  # ty: ignore[invalid-argument-type]  # ver arriba
              if not CANTIDAD_ANTES.search(s.texto[:m.start(m.lastindex)])  # ty: ignore[invalid-argument-type]  # ídem
              and not CANTIDAD_DESPUES.match(s.texto[m.end(m.lastindex):])]  # ty: ignore[invalid-argument-type]  # ídem
    return [c for c in dict.fromkeys(vistas) if c not in declaradas]


async def errores(herramientas, mensajes, s: Salida) -> list[str]:
    """Las citas y claves de la salida que no se pueden comprobar, como mensajes para el modelo; vacía si todo está bien.

    - Respuesta: trae al menos una cita, aunque su dato salga de un catálogo.
    - Cita: su id lo devolvieron buscar o leer_fragmento en esta ejecución.
    - Clave de un catálogo cargado: existe según consultar_catalogo (c_TasaOCuota, por valor: 0.160000).
    - Cita de la guía de nómina: solo si `comprobante` es "nomina".
    - Clave en un texto sobre nómina: está en `claves` (`sueltas`).
    - Clave de un catálogo de nómina: un fragmento citado de esa guía la da como clave de ese catálogo (`ligada`).
    - Clave de otro catálogo no cargado: aparece como palabra en un fragmento citado (84121500 en faq:26) o, si es de la
      guía de nómina, entre comillas y sin ser de un catálogo de nómina (`citada`; “01”, el motivo de cancelación, en
      nomina12:ap3/24).
    """
    vistos = fragmentos(mensajes)
    fallas = [f"La cita {c} no salió de buscar ni de leer_fragmento en esta ejecución; cita solo ids que te devolvieron."
              for c in s.citas if c not in vistos]
    if s.tipo == "respuesta" and not s.citas:
        fallas.append("Una respuesta necesita al menos una cita: busca el fragmento del campo o del tema y cita el que la "
                      "respalde. No cites uno que no uses; si ninguno la respalda, usa no_encontrado.")
    if s.comprobante != "nomina":
        fallas += [f"La cita {c} es de la guía de nómina, que solo vale para el recibo de nómina, y en `comprobante` "
                   f'pusiste "{s.comprobante}": responde con otros fragmentos. Cambia `comprobante` a "nomina" solo si '
                   "preguntan por el recibo de nómina."
                   for c in s.citas if c.startswith(NOMINA)]
    fallas += [f"El texto da la clave {c} y no está en `claves`: agrégala con su catálogo o quítala del texto."
               for c in sueltas(s)]
    if not s.claves:
        return fallas
    cargados = {c["nombre"].lower() for c in await herramientas.direct_call_tool("listar_catalogos", {})}
    guia = [vistos[c]["texto"] for c in s.citas if c in vistos and c.startswith(NOMINA)]
    citado = "\n".join(vistos[c]["texto"] for c in s.citas if c in vistos and not c.startswith(NOMINA))
    de_nomina = {n.lower(): n for n in CATALOGOS_NOMINA}
    for k in s.claves:
        clave = k.clave.strip()
        if k.catalogo.strip().lower() in cargados:
            r = await herramientas.direct_call_tool("consultar_catalogo", {"catalogo": k.catalogo, "clave": clave})
            if r["total"] == 0:
                fallas.append(r["mensaje"])
        elif nombre := de_nomina.get(sin_acentos(k.catalogo.strip()).lower()):
            if not any(ligada(nombre, clave, texto) for texto in guia):
                fallas.append(f"Ningún fragmento que citas da {clave} como clave de {nombre}: cita el que la muestre en "
                              "ese catálogo o quita la clave.")
        elif not clave or not (re.search(rf"\b{re.escape(clave)}\b", citado) or any(citada(clave, t) for t in guia)):
            fallas.append(f"La clave {clave} de {k.catalogo} no se puede comprobar: ese catálogo no está cargado y la "
                          "clave no aparece en los fragmentos que citas.")
    return fallas


def trata_subsidio(s: Salida) -> bool:
    """¿La salida es una respuesta sobre el recibo de nómina que trata del subsidio para el empleo?"""
    if s.tipo != "respuesta" or s.comprobante != "nomina":
        return False
    claves = {(sin_acentos(k.catalogo.strip()).lower(), k.clave.strip()) for k in s.claves}
    return bool(claves & CLAVES_SUBSIDIO) or SUBSIDIO.search(s.texto) is not None


def con_aviso(s: Salida) -> str:
    """El texto que ve el usuario: el del modelo, ya validado, con AVISO_SUBSIDIO antes si trata de ese subsidio."""
    return f"{AVISO_SUBSIDIO}\n\n{s.texto}" if trata_subsidio(s) else s.texto


def respuesta(resultado) -> Respuesta:
    """La salida del modelo con cada cita resuelta a su sección, más los avisos."""
    s, vistos = resultado.output, secciones(resultado.all_messages())
    return Respuesta(s.tipo, con_aviso(s), [Cita(i, vistos.get(i)) for i in s.citas], s.claves)


def ejecucion(pregunta, mensajes, r: Respuesta, verificada: bool) -> Ejecucion:
    """La ejecución a partir de los mensajes del run (los de capture_run_messages, también si se agotaron los
    intentos)."""
    respuestas = [m for m in mensajes if isinstance(m, ModelResponse)]
    partes = [p for m in mensajes for p in m.parts]
    return Ejecucion(
        fecha=datetime.now().isoformat(timespec="seconds"),
        pregunta=pregunta,
        modelo=respuestas[-1].model_name if respuestas else None,
        herramientas=[{"nombre": p.tool_name, "args": p.args_as_dict()} for p in partes
                      if isinstance(p, ToolCallPart) and p.tool_name != SALIDA],
        recuperados=list(fragmentos(mensajes)),
        rechazos=[p.content for p in partes
                  if isinstance(p, ToolReturnPart) and p.tool_name == SALIDA and p.content != ACEPTADA],
        verificada=verificada,
        respuesta=r,
        tokens={"entrada": sum(m.usage.input_tokens for m in respuestas),
                "salida": sum(m.usage.output_tokens for m in respuestas), "pedidos": len(respuestas)},
    )


AVANCES = {"buscar": "Buscando en la documentación…", "leer_fragmento": "Leyendo un fragmento…",
           "listar_catalogos": "Revisando qué catálogos hay…"}
REVISANDO = "Revisando citas y claves…"


def empieza_salida(evento) -> bool:
    """¿Aquí empieza final_result? Llega antes que el texto; OutputToolCallEvent llegaría después."""
    return (isinstance(evento, PartStartEvent) and isinstance(evento.part, ToolCallPart)
            and evento.part.tool_name == SALIDA)


def avance(evento) -> str | None:
    """El mensaje de avance de un evento del agente, sin argumentos (salvo el nombre del catálogo); None si no se
    muestra. La salida del modelo todavía no está verificada: de ella solo se dice que se revisa."""
    if empieza_salida(evento):
        return REVISANDO
    if not isinstance(evento, FunctionToolCallEvent):
        return None
    if evento.part.tool_name == "consultar_catalogo":
        catalogo = str(evento.part.args_as_dict().get("catalogo") or "").strip()
        # El nombre viene del modelo: solo si tiene forma de catálogo, para no mostrar otra cosa.
        return f"Consultando {catalogo}…" if re.fullmatch(r"c_[A-Za-z]+", catalogo) else "Consultando un catálogo…"
    return AVANCES.get(evento.part.tool_name)


def argumentos(salida: ToolCallPart) -> dict:
    """Los argumentos de final_result hasta donde han llegado; {} si todavía no se pueden leer."""
    if isinstance(salida.args, dict):  # hay proveedores que los dan ya armados
        return salida.args
    try:
        return from_json(salida.args or "{}", allow_partial="trailing-strings")
    except ValueError:  # JSON roto: de eso se encarga Pydantic AI al terminar
        return {}


async def aprueba(herramientas, mensajes, args: dict) -> bool:
    """¿Se puede mostrar el texto de este intento? Solo si citas y claves ya cerraron y pasan `errores`. El texto apenas
    empieza: `avanzar` lo revisa con `sueltas` conforme llega."""
    try:
        s = TypeAdapter(Salida).validate_python(args)
    except ValidationError:  # `texto` llegó antes que las listas, o su forma no es válida
        return False
    return not await errores(herramientas, mensajes, replace(s, texto=""))


async def avanzar(ctx, flujo, eventos, herramientas=None, parcial=None):
    """event_stream_handler: entrega a `eventos` el avance y a `parcial` el texto de un intento ya revisado.

    Si no hay clave del subsidio para el empleo pero un fragmento citado habla de él, el texto espera hasta que lo
    nombre (o hasta la respuesta): así AVISO_SUBSIDIO sale desde el primer parcial y no a medio texto.

    Pydantic AI lo llama una vez por nodo: estas variables son de un solo intento de salida."""
    indice = salida = aprobado = None  # aprobado: None hasta que aparece `texto`
    espera = False
    texto = ""
    async for evento in flujo:
        if mensaje := avance(evento):
            await eventos(mensaje)
        if parcial is None:
            continue
        if empieza_salida(evento):
            indice, salida = evento.index, evento.part
        elif isinstance(evento, PartDeltaEvent) and evento.index == indice:
            salida = evento.delta.apply(salida)
        else:
            continue
        args = argumentos(salida)
        if "texto" not in args:
            continue
        if aprobado is None:  # una sola vez por intento
            aprobado = await aprueba(herramientas, ctx.messages, args)
            if aprobado:
                vistos, s = fragmentos(ctx.messages), TypeAdapter(Salida).validate_python(args)
                espera = trata_subsidio(replace(s, texto="\n".join(vistos[c]["texto"] for c in s.citas)))
        if aprobado and args["texto"] != texto:
            s = TypeAdapter(Salida).validate_python(args)
            if sueltas(s) or (espera and not trata_subsidio(s)):  # clave a medias ("00" de "002") o sin declarar
                continue
            texto = args["texto"]
            await parcial(con_aviso(s))


async def ejecutar(agente: Agent[None, Salida], pregunta: str, eventos=None, parcial=None) -> Ejecucion:
    """Responde una pregunta y la deja en el registro JSONL si está encendido (CFDI_REGISTRO).

    `eventos`: `async (mensaje) -> None` que recibe el avance; None = como siempre.
    `parcial`: `async (texto) -> None` que recibe el texto acumulado de un intento ya revisado; requiere `eventos`."""
    if not pregunta.strip():  # antes de llamar al modelo
        raise ValueError("La pregunta está vacía.")
    with capture_run_messages() as mensajes:  # también guarda los mensajes si se agotan los intentos
        try:
            manejador = None
            if eventos:  # toolsets[-1]: las herramientas que `crear` le dio al validador
                manejador = partial(avanzar, eventos=eventos, herramientas=agente.toolsets[-1], parcial=parcial)
            r, verificada = respuesta(await agente.run(pregunta, event_stream_handler=manejador)), True
        except UnexpectedModelBehavior as e:
            # Se agotaron los intentos de salida (validador o esquema): nunca se entrega una salida sin comprobar.
            if not str(e).startswith("Exceeded maximum output retries"):
                raise
            r, verificada = Respuesta("no_encontrado", NO_VERIFICADA, [], []), False
    hecha = ejecucion(pregunta, mensajes, r, verificada)
    registro.escribir(hecha)
    return hecha
