import json

import pytest
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.function import FunctionModel
from starlette.testclient import TestClient

from cfdi_agente import agente, chat, preguntar
from conftest import FRAGMENTOS, Herramientas, leer_fragmento

CAIDA = "http://127.0.0.1:1/mcp"  # nadie escucha en el puerto 1
USO = "anexo20:I/Receptor/UsoCFDI"
GUION = [("buscar", {"consulta": "uso G99"}), ("leer_fragmento", {"id": "faq:12"}),
         ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"})]
INVENTADA = {"tipo": "respuesta", "texto": "Usa G99.", "citas": ["faq:99"],
             "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}]}
BUENA = {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}]}


def sse(texto) -> list[tuple[str, dict]]:
    """Los eventos (nombre, datos) de una respuesta SSE, sin los pings."""
    eventos = []
    for bloque in texto.split("\n\n"):
        lineas = dict(l.split(": ", 1) for l in bloque.splitlines() if l and not l.startswith(":"))
        if lineas:
            eventos.append((lineas["event"], json.loads(lineas["data"])))
    return eventos


def cliente(ag, herramientas=None, url=preguntar.URL):
    return TestClient(chat.app(ag, url, herramientas or Herramientas([leer_fragmento])))


def test_pagina(agente_falso):
    r = cliente(agente_falso([], BUENA)).get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    for gancho in ("formulario", "mensajes", "avance", "plantilla-cita", "plantilla-clave"):
        assert f'id="{gancho}"' in r.text
    assert chat.app(None, preguntar.URL, None).user_middleware == []  # sin CORS


def test_avance_y_respuesta(agente_falso):
    r = cliente(agente_falso(GUION, INVENTADA, BUENA)).post("/preguntar", json={"pregunta": "¿Qué uso pongo?"})
    assert r.headers["content-type"].startswith("text/event-stream")
    eventos = sse(r.text)
    nombres = [n for n, _ in eventos]
    assert nombres == ["avance"] * 5 + ["respuesta"]
    assert eventos[-1][1] == {"tipo": "respuesta", "texto": "Usa G03.",
                              "citas": [{"id": USO, "seccion": FRAGMENTOS[USO]["seccion"]}],
                              "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}], "aviso": agente.AVISO}
    assert "G99" not in r.text and "faq:99" not in r.text
    for _, d in eventos[:-1]:
        assert not any(x in d["mensaje"] for x in ("Usa G03", "anexo20", "G03", "faq:12"))


def test_no_verificada(agente_falso):
    r = cliente(agente_falso([], INVENTADA)).post("/preguntar", json={"pregunta": "¿…?"})
    respuestas = [d for n, d in sse(r.text) if n == "respuesta"]
    assert len(respuestas) == 1
    assert respuestas[0]["tipo"] == "no_encontrado" and respuestas[0]["texto"] == agente.NO_VERIFICADA
    assert respuestas[0]["citas"] == [] and respuestas[0]["claves"] == []


@pytest.mark.parametrize("cuerpo", [{"json": {"pregunta": "  "}}, {"json": {}}, {"content": b"no es json"}])
def test_pregunta_vacia(agente_falso, cuerpo):
    c = cliente(agente_falso([], BUENA))
    assert sse(c.post("/preguntar", **cuerpo).text) == [("error", {"mensaje": "La pregunta está vacía."})]
    assert c.get("/").status_code == 200


def test_cfdi_mcp_caido():
    r = cliente(agente.crear("test", MCPToolset(CAIDA)), url=CAIDA).post("/preguntar", json={"pregunta": "¿…?"})
    [(nombre, datos)] = sse(r.text)
    assert nombre == "error"
    assert "cfdi-mcp" in datos["mensaje"] and CAIDA in datos["mensaje"] and "cfdi_mcp.servidor" in datos["mensaje"]


def test_error_del_modelo():
    async def falla(mensajes, info):
        raise RuntimeError("fallo del modelo")
        yield  # inalcanzable: lo vuelve generador async

    c = cliente(agente.crear(FunctionModel(stream_function=falla), Herramientas([])))
    [(nombre, datos)] = sse(c.post("/preguntar", json={"pregunta": "¿…?"}).text)
    assert nombre == "error"
    assert "Falló el modelo o la API" in datos["mensaje"] and "fallo del modelo" in datos["mensaje"]
    assert c.get("/").status_code == 200


def test_registro_por_chat(agente_falso, monkeypatch, tmp_path):
    archivo = tmp_path / "r.jsonl"
    monkeypatch.setenv("CFDI_REGISTRO", str(archivo))
    cliente(agente_falso(GUION, BUENA)).post("/preguntar", json={"pregunta": "¿Qué uso pongo?"})
    lineas = archivo.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 1 and json.loads(lineas[0])["pregunta"] == "¿Qué uso pongo?"


def test_fragmento(agente_falso):
    r = cliente(agente_falso([], BUENA)).get("/fragmento", params={"id": "faq:12"})
    assert r.status_code == 200
    assert r.json() == {k: FRAGMENTOS["faq:12"][k] for k in ("id", "documento", "seccion", "texto")}


def test_fragmento_inexistente(agente_falso):
    r = cliente(agente_falso([], BUENA)).get("/fragmento", params={"id": "faq:99"})
    assert r.status_code == 404 and "faq:99" in r.json()["error"]


def test_fragmento_sin_id(agente_falso):
    c = cliente(agente_falso([], BUENA))
    assert c.get("/fragmento").status_code == 400
    assert c.get("/fragmento?id=%20").status_code == 400


def test_fragmento_cfdi_mcp_caido(agente_falso):
    r = cliente(agente_falso([], BUENA), MCPToolset(CAIDA), CAIDA).get("/fragmento", params={"id": "faq:12"})
    assert r.status_code == 503 and "cfdi_mcp.servidor" in r.json()["error"]


def test_main_escucha_en_localhost(monkeypatch):
    llamadas = []
    monkeypatch.setattr(chat.uvicorn, "run", lambda app, **kw: llamadas.append(kw))
    monkeypatch.setenv("CFDI_MODELO", "test")
    monkeypatch.setattr("sys.argv", ["chat"])
    chat.main()
    monkeypatch.setattr("sys.argv", ["chat", "--puerto", "9000"])
    chat.main()
    assert [(k["host"], k["port"]) for k in llamadas] == [("127.0.0.1", 8001), ("127.0.0.1", 9000)]
