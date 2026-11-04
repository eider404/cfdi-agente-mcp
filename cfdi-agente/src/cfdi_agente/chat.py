"""chat: el agente en el navegador, con avance en vivo por SSE (Starlette en 127.0.0.1, sin memoria).

Uso: uv run --env-file .env python -m cfdi_agente.chat [--puerto 8001]
Requisito: cfdi-mcp corriendo. Configuración: la misma de preguntar (.env). Contrato de rutas y eventos: README.md.
"""
import argparse
import json
import math
import traceback
from dataclasses import asdict
from functools import partial
from pathlib import Path

import anyio
import uvicorn
from pydantic_ai import ModelRetry
from pydantic_ai.mcp import MCPToolset
from sse_starlette import EventSourceResponse
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from cfdi_agente import preguntar

HOST = "127.0.0.1"  # nunca 0.0.0.0: expondría las preguntas en la red local
PUERTO = 8001  # cfdi-mcp usa el 8000
PAGINA = Path(__file__).with_name("index.html")


def evento(nombre, datos) -> dict:
    """Un evento SSE: sse-starlette lo serializa con el separador de la respuesta."""
    return {"event": nombre, "data": json.dumps(datos, ensure_ascii=False)}


async def turno(ag, url, pregunta, enviar):
    """Corre el agente y manda por `enviar` el avance y, al final, la respuesta (o el error), una sola vez."""
    async with enviar:  # al salir se cierra el stream y termina la respuesta SSE
        async def avisar(mensaje):
            await enviar.send(evento("avance", {"mensaje": mensaje}))
        try:
            hecha = await preguntar.responder(ag, url, pregunta, eventos=avisar)
        except (ValueError, ConnectionError) as e:  # pregunta vacía · cfdi-mcp caído
            await enviar.send(evento("error", {"mensaje": str(e)}))
        except Exception as e:  # modelo o API; el chat sigue arriba
            traceback.print_exc()
            await enviar.send(evento("error", {"mensaje": f"Falló el modelo o la API ({type(e).__name__}: {e})."}))
        else:
            await enviar.send(evento("respuesta", asdict(hecha.respuesta)))


def app(ag, url, herramientas) -> Starlette:
    """`herramientas`: un MCPToolset de cfdi-mcp para leer_fragmento."""
    async def pagina(request):
        return FileResponse(PAGINA)

    async def pregunta(request):
        try:
            texto = str((await request.json())["pregunta"])
        except (ValueError, KeyError, TypeError):
            texto = ""  # cuerpo sin pregunta: ejecutar lo rechaza como pregunta vacía
        # Puente en memoria, dentro de esta misma petición (no es una cola de trabajos).
        enviar, recibir = anyio.create_memory_object_stream(math.inf)
        return EventSourceResponse(recibir, sep="\n", data_sender_callable=partial(turno, ag, url, texto, enviar))

    async def fragmento(request):
        id = request.query_params.get("id", "").strip()
        if not id:
            return JSONResponse({"error": "Falta el id del fragmento (?id=…)."}, status_code=400)
        try:
            f = await herramientas.direct_call_tool("leer_fragmento", {"id": id})
        except ModelRetry as e:  # así llega el error de cfdi-mcp: el id no existe
            return JSONResponse({"error": str(e)}, status_code=404)
        except RuntimeError as e:
            if (c := preguntar.caido(e, url)) is None:
                raise
            return JSONResponse({"error": str(c)}, status_code=503)
        return JSONResponse({k: f[k] for k in ("id", "documento", "seccion", "texto")})

    return Starlette(routes=[Route("/", pagina), Route("/preguntar", pregunta, methods=["POST"]),
                             Route("/fragmento", fragmento)])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--puerto", type=int, default=PUERTO)
    args = ap.parse_args()
    ag, url = preguntar.desde_entorno()
    uvicorn.run(app(ag, url, MCPToolset(url)), host=HOST, port=args.puerto)


if __name__ == "__main__":
    main()
