"""chat: el agente en el navegador, con avance en vivo por SSE y conversaciones (Starlette en 127.0.0.1).

Uso: uv run --env-file .env python -m cfdi_agente.chat [--puerto 8001] [--db conversaciones.db]
Las conversaciones se guardan en conversaciones.db (relativo al directorio actual).
Requisito: cfdi-mcp corriendo. Configuración: la misma de preguntar (.env). Contrato de rutas y eventos: README.md.
"""
import argparse
import json
import math
import os
import traceback
from contextlib import closing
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

from cfdi_agente import conversaciones, preguntar, reescritor

HOST = "127.0.0.1"  # nunca 0.0.0.0: expondría las preguntas en la red local
PUERTO = 8001  # cfdi-mcp usa el 8000
PAGINA = Path(__file__).with_name("index.html")
DB = "conversaciones.db"  # relativo al directorio actual, como el --db de cfdi-mcp
ENTENDIENDO = "Entendiendo tu pregunta…"


def evento(nombre, datos) -> dict:
    """Un evento SSE: sse-starlette lo serializa con el separador de la respuesta."""
    return {"event": nombre, "data": json.dumps(datos, ensure_ascii=False)}


async def turno(ag, rees, url, db, pregunta, conversacion, enviar):
    """Un turno de `conversacion` (None = nueva): en un seguimiento reescribe la pregunta, corre el agente, guarda el
    turno ya validado y manda por `enviar` el avance, el texto ya revisado y, al final, la respuesta (o el error), una
    sola vez."""
    async with enviar:  # al salir se cierra el stream y termina la respuesta SSE
        async def avisar(mensaje):
            await enviar.send(evento("avance", {"mensaje": mensaje}))

        async def transmitir(texto):
            await enviar.send(evento("parcial", {"texto": texto}))
        try:
            if not pregunta.strip():  # antes de leer la base o pagar el reescritor
                raise ValueError("La pregunta está vacía.")
            previos = []
            if conversacion is not None:
                with closing(conversaciones.conectar(db)) as con:
                    # type() y no isinstance: True también es int
                    c = conversaciones.una(con, conversacion) if type(conversacion) is int else None
                if c is None:
                    raise LookupError(f"No existe la conversación {conversacion}.")
                previos = c["turnos"]
            completa = pregunta
            if previos:  # seguimiento: una llamada al reescritor, sin reintentos
                await avisar(ENTENDIENDO)
                completa, _ = await reescritor.reescribir(
                    rees, [(t["completa"], t["respuesta"]) for t in previos], pregunta)
                if completa != pregunta.strip():
                    await enviar.send(evento("entendi", {"pregunta": completa}))
            hecha = await preguntar.responder(ag, url, completa, eventos=avisar, parcial=transmitir)
            respuesta = asdict(hecha.respuesta)
            with closing(conversaciones.conectar(db)) as con:  # solo se guarda lo que salió bien
                id, numero = conversaciones.guardar(con, conversacion, pregunta, completa, respuesta)
        except (ValueError, ConnectionError, LookupError) as e:  # vacía · cfdi-mcp caído · conversación inexistente
            await enviar.send(evento("error", {"mensaje": str(e)}))
        except Exception as e:  # reescritor, modelo o API; nada se guarda y el chat sigue arriba
            traceback.print_exc()
            await enviar.send(evento("error", {"mensaje": f"Falló el modelo o la API ({type(e).__name__}: {e})."}))
        else:
            await enviar.send(evento("conversacion", {"id": id, "numero": numero}))
            await enviar.send(evento("respuesta", respuesta))


def app(ag, url, herramientas, rees, db) -> Starlette:
    """`herramientas`: un MCPToolset de cfdi-mcp para leer_fragmento; `rees`: el reescritor; `db`: ruta de
    conversaciones.db."""
    async def pagina(request):
        return FileResponse(PAGINA)

    async def pregunta(request):
        try:
            cuerpo = await request.json()
            texto, conv = str(cuerpo["pregunta"]), cuerpo.get("conversacion")
        except (ValueError, KeyError, TypeError, AttributeError):
            texto, conv = "", None  # cuerpo sin pregunta: turno lo rechaza como pregunta vacía
        # Puente en memoria, dentro de esta misma petición (no es una cola de trabajos).
        enviar, recibir = anyio.create_memory_object_stream(math.inf)
        return EventSourceResponse(recibir, sep="\n", data_sender_callable=partial(turno, ag, rees, url, db, texto, conv, enviar))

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

    async def historial(request):
        with closing(conversaciones.conectar(db)) as con:
            return JSONResponse(conversaciones.lista(con))

    async def conversacion(request):
        id = request.path_params["id"]
        with closing(conversaciones.conectar(db)) as con:
            c = conversaciones.una(con, id)
        if c is None:
            return JSONResponse({"error": f"No existe la conversación {id}."}, status_code=404)
        return JSONResponse(c)

    return Starlette(routes=[Route("/", pagina), Route("/preguntar", pregunta, methods=["POST"]),
                             Route("/fragmento", fragmento), Route("/conversaciones", historial),
                             Route("/conversaciones/{id:int}", conversacion)])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--puerto", type=int, default=PUERTO)
    ap.add_argument("--db", default=DB, help="ruta de conversaciones.db (relativa al directorio actual)")
    args = ap.parse_args()
    ag, url = preguntar.desde_entorno()
    rees = reescritor.crear(os.environ.get("CFDI_MODELO", preguntar.MODELO))
    uvicorn.run(app(ag, url, MCPToolset(url), rees, args.db), host=HOST, port=args.puerto)


if __name__ == "__main__":
    main()
