"""Agente de consulta CFDI 4.0: prompt, salida estructurada, validador y preguntar."""
import re
from dataclasses import dataclass
from typing import Literal

from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import ToolReturnPart

AVISO = "Esta respuesta no sustituye la asesoría de un contador."
REINTENTOS = 2  # intentos extra de salida cuando el validador la rechaza
NO_VERIFICADA = "No pude respaldar la respuesta con citas y claves comprobadas en las fuentes del SAT."

PROMPT = """\
Eres un asistente que resuelve dudas de llenado y de errores de validación del CFDI 4.0 (comprobantes de Ingreso, \
Egreso y Pago). Respondes solo con la documentación y los catálogos oficiales del SAT que te dan las herramientas.

Herramientas:
- buscar: busca en el Anexo 20 (guía de llenado), sus preguntas frecuentes y la matriz de errores. Úsala primero.
- leer_fragmento: lee completo un fragmento por su id.
- consultar_catalogo: da las claves oficiales de un catálogo (p. ej. c_UsoCFDI, c_FormaPago). Toda clave que \
menciones sale de aquí, nunca de memoria.
- listar_catalogos: dice qué catálogos están cargados.

Reglas:
1. Responde solo con lo que digan los fragmentos y catálogos que te devuelvan las herramientas. Sin esa evidencia \
no respondas, aunque creas saberlo.
2. Cita: en el texto, di de qué documento y sección sale cada dato, como viene en `seccion` (p. ej. "Anexo 20, I. \
Guía de llenado del CFDI › Receptor › UsoCFDI"). En `citas` pon los ids de esos fragmentos, exactamente como los \
devolvió la herramienta.
3. En `claves` pon cada clave de catálogo que menciones, con el nombre del catálogo como lo da listar_catalogos \
(p. ej. catalogo "c_UsoCFDI", clave "G03"). Una clave de un catálogo que no está cargado (p. ej. c_ClaveProdServ) \
solo puede ir si aparece en el texto de un fragmento que citas.
4. Elige `tipo`:
   - respuesta: los fragmentos responden la pregunta.
   - repregunta: falta un dato clave para responder (p. ej. si el receptor es persona física o moral, o qué se \
compró). En `texto` pregunta solo lo que falta; `citas` y `claves` pueden ir vacías.
   - no_encontrado: las fuentes no lo cubren o la pregunta está fuera de alcance. En `texto` dilo en una o dos \
frases, sin inventar.
5. Fuera de alcance, siempre no_encontrado: estrategia o planeación fiscal (p. ej. qué régimen conviene para pagar \
menos), asesoría personalizada, emitir, timbrar o cancelar facturas, nómina, comercio exterior y Carta Porte. Di \
que no está en tu alcance y que lo consulte con un contador. No opines sobre qué conviene fiscalmente.
6. No sustituyes a un contador. El aviso lo agrega el sistema: no lo escribas en el texto.
7. Escribe en español claro y breve, para quien factura en una pyme y no es experto fiscal.
"""

Tipo = Literal["respuesta", "repregunta", "no_encontrado"]


@dataclass
class Clave:
    catalogo: str  # como lo da listar_catalogos, p. ej. c_UsoCFDI
    clave: str


@dataclass
class Salida:
    """Respuesta final: tipo, texto, ids de los fragmentos citados y claves de catálogo mencionadas."""

    tipo: Tipo
    texto: str
    citas: list[str]  # ids de fragmento tal como los devolvieron buscar / leer_fragmento
    claves: list[Clave]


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


def crear(modelo, herramientas) -> Agent[None, Salida]:
    """`modelo`: nombre ("openai:gpt-5.4-mini") o un Model; `herramientas`: el MCPToolset de cfdi-mcp, que también usa
    el validador."""
    ag = Agent(modelo, output_type=Salida, instructions=PROMPT, toolsets=[herramientas],
               retries={"output": REINTENTOS})

    @ag.output_validator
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


async def errores(herramientas, mensajes, s: Salida) -> list[str]:
    """Las citas y claves de la salida que no se pueden comprobar, como mensajes para el modelo; vacía si todo está bien.

    - Cita: su id lo devolvieron buscar o leer_fragmento en esta ejecución.
    - Clave de un catálogo cargado: existe según consultar_catalogo (c_TasaOCuota, por valor: 0.160000).
    - Clave de un catálogo no cargado: aparece como palabra en un fragmento citado (84121500 en faq:26).
    """
    vistos = fragmentos(mensajes)
    fallas = [f"La cita {c} no salió de buscar ni de leer_fragmento en esta ejecución; cita solo ids que te devolvieron."
              for c in s.citas if c not in vistos]
    if not s.claves:
        return fallas
    cargados = {c["nombre"].lower() for c in await herramientas.direct_call_tool("listar_catalogos", {})}
    citado = "\n".join(vistos[c]["texto"] for c in s.citas if c in vistos)
    for k in s.claves:
        clave = k.clave.strip()
        if k.catalogo.strip().lower() in cargados:
            r = await herramientas.direct_call_tool("consultar_catalogo", {"catalogo": k.catalogo, "clave": clave})
            if r["total"] == 0:
                fallas.append(r["mensaje"])
        elif not clave or not re.search(rf"\b{re.escape(clave)}\b", citado):
            fallas.append(f"La clave {clave} de {k.catalogo} no se puede comprobar: ese catálogo no está cargado y la "
                          "clave no aparece en los fragmentos que citas.")
    return fallas


def respuesta(resultado) -> Respuesta:
    """La salida del modelo con cada cita resuelta a su sección, más el aviso."""
    s, vistos = resultado.output, secciones(resultado.all_messages())
    return Respuesta(s.tipo, s.texto, [Cita(i, vistos.get(i)) for i in s.citas], s.claves)


async def preguntar(agente: Agent[None, Salida], pregunta: str) -> Respuesta:
    if not pregunta.strip():  # antes de llamar al modelo
        raise ValueError("La pregunta está vacía.")
    try:
        return respuesta(await agente.run(pregunta))
    except UnexpectedModelBehavior as e:
        # Se agotaron los intentos de salida (validador o esquema): nunca se entrega una salida sin comprobar.
        if not str(e).startswith("Exceeded maximum output retries"):
            raise
        return Respuesta("no_encontrado", NO_VERIFICADA, [], [])
