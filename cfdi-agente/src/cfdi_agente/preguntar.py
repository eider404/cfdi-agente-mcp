"""preguntar: dudas del CFDI 4.0 por CLI o como servidor MCP (stdio).

Uso: uv run --env-file .env python -m cfdi_agente.preguntar "¿Qué uso de CFDI pongo si compro papelería?"
     uv run --env-file .env python -m cfdi_agente.preguntar --stdio
Configuración (.env): CFDI_MODELO, CFDI_RAZONAMIENTO, CFDI_MCP_URL, CFDI_REGISTRO (opcional) y la llave del proveedor (OPENAI_API_KEY).
"""
import argparse
import asyncio
import os

import pydantic_ai
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic_ai.mcp import MCPToolset

from cfdi_agente import agente
from cfdi_agente.agente import Ejecucion, Respuesta

MODELO = "openai:gpt-5.4-mini"
RAZONAMIENTO = "medium"  # gpt-5.4-mini no razona si no se le pide
URL = "http://127.0.0.1:8000/mcp"
LEVANTAR = "cd cfdi-mcp && uv run --env-file .env python -m cfdi_mcp.servidor"


def caido(e: RuntimeError, url) -> ConnectionError | None:
    """El error de cfdi-mcp caído, con el comando para levantarlo; None si `e` es otro RuntimeError."""
    # MCPToolset (fastmcp) avisa así que no conectó; los errores de Pydantic AI también son RuntimeError.
    if str(e).startswith("Client failed to connect"):
        return ConnectionError(f"No pude conectar con cfdi-mcp en {url} ({e}). Levántalo con: {LEVANTAR}")
    return None


async def responder(ag, url, pregunta, eventos=None, parcial=None) -> Ejecucion:
    """agente.ejecutar, con un mensaje claro si cfdi-mcp no responde. `eventos` y `parcial`: ver `agente.ejecutar`."""
    try:
        return await agente.ejecutar(ag, pregunta, eventos, parcial)
    except RuntimeError as e:
        if (c := caido(e, url)) is None:
            raise
        raise c from e


def servidor(ag, url) -> MCPServer:
    mcp = MCPServer("cfdi-agente")

    @mcp.tool()
    async def preguntar(pregunta: str) -> Respuesta:
        """Responde una duda de llenado o de error de validación del CFDI 4.0 (Ingreso, Egreso, Pago y recibo de
        nómina) solo con la documentación y los catálogos oficiales del SAT.

        Manda la pregunta completa, con todo su contexto: no recuerda preguntas anteriores. Si devuelve
        tipo "repregunta", vuelve a llamar con la pregunta original más el dato que faltaba.
        Devuelve tipo (respuesta | repregunta | no_encontrado), texto, citas (id y sección del documento), claves de
        catálogo y un aviso. Muestra al usuario cada cita con su sección y el aviso.
        """
        try:
            return (await responder(ag, url, pregunta)).respuesta
        except (ValueError, ConnectionError) as e:
            raise ToolError(str(e)) from e

    return mcp


def mostrar(r: Respuesta) -> str:
    """La respuesta legible para la terminal."""
    lineas = [f"[{r.tipo}]", r.texto]
    if r.citas:
        lineas += ["", "Fuentes:"]
        lineas += [f"- {c.seccion} ({c.id})" if c.seccion else f"- {c.id} (sección no encontrada)" for c in r.citas]
    if r.claves:
        lineas += ["", "Claves:"] + [f"- {k.catalogo}: {k.clave}" for k in r.claves]
    return "\n".join(lineas + ["", r.aviso])


def desde_entorno():
    """El agente y la URL de cfdi-mcp según CFDI_MODELO, CFDI_RAZONAMIENTO y CFDI_MCP_URL."""
    # Pydantic AI imprime un banner en la primera ejecución de cada proceso; su código dice que se apaga así
    pydantic_ai.BANNER_ENABLED = False  # ty: ignore[invalid-assignment]  # ty lo toma por constante
    url = os.environ.get("CFDI_MCP_URL", URL)
    razonamiento = os.environ.get("CFDI_RAZONAMIENTO", RAZONAMIENTO) or None  # vacío = el del modelo
    return agente.crear(os.environ.get("CFDI_MODELO", MODELO), MCPToolset(url), razonamiento), url


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pregunta", nargs="?", help="la duda, completa y con su contexto")
    ap.add_argument("--stdio", action="store_true", help="servir preguntar por MCP (stdio) en lugar de responder")
    args = ap.parse_args()
    ag, url = desde_entorno()
    if args.stdio:
        servidor(ag, url).run("stdio")
        return
    if args.pregunta is None:
        ap.error("falta la pregunta (o usa --stdio)")
    try:
        r = asyncio.run(responder(ag, url, args.pregunta)).respuesta
    except (ValueError, ConnectionError) as e:
        raise SystemExit(str(e)) from e  # a stderr, código 1
    print(mostrar(r))


if __name__ == "__main__":
    main()
