import json

import pytest
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.messages import ModelResponse, TextPart, UserPromptPart
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from starlette.testclient import TestClient

from cfdi_agente import agente, chat, preguntar, reescritor
from conftest import FRAGMENTOS, OTRO_PAGO, SIN_CLAVE, Herramientas, buscar, consultar_catalogo, leer_fragmento, listar_catalogos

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
        lineas = dict(li.split(": ", 1) for li in bloque.splitlines() if li and not li.startswith(":"))
        if lineas:
            eventos.append((lineas["event"], json.loads(lineas["data"])))
    return eventos


@pytest.fixture(autouse=True)
def en_tmp(monkeypatch, tmp_path):
    """El conversaciones.db de cada prueba queda en su carpeta temporal."""
    monkeypatch.chdir(tmp_path)


def no_llamar(mensajes, info):
    raise AssertionError("el reescritor no debía correr")


def que_dice(salida, vistos=None):
    """Un reescritor que devuelve `salida` y guarda en `vistos` el prompt que recibió."""
    def modelo(mensajes, info):
        if vistos is not None:
            vistos.append(next(p.content for m in mensajes for p in m.parts if isinstance(p, UserPromptPart)))
        return ModelResponse(parts=[TextPart(salida)])
    return reescritor.crear(FunctionModel(modelo))


def cliente(ag, herramientas=None, url=preguntar.URL, rees=None):
    return TestClient(chat.app(ag, url, herramientas or Herramientas([leer_fragmento]),
                               rees or reescritor.crear(FunctionModel(no_llamar)), chat.DB))


def test_pagina(agente_falso):
    r = cliente(agente_falso([], BUENA)).get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    for gancho in ("formulario", "mensajes", "avance", "plantilla-cita", "plantilla-clave", "lista", "nueva",
                   "plantilla-conversacion", "plantilla-entendi"):
        assert f'id="{gancho}"' in r.text
    assert chat.app(None, preguntar.URL, None, None, chat.DB).user_middleware == []  # sin CORS


def test_avance_y_respuesta(agente_falso):
    r = cliente(agente_falso(GUION, INVENTADA, BUENA)).post("/preguntar", json={"pregunta": "¿Qué uso pongo?"})
    assert r.headers["content-type"].startswith("text/event-stream")
    eventos = sse(r.text)
    nombres = [n for n, _ in eventos]
    assert nombres == ["avance"] * 5 + ["conversacion", "respuesta"]
    assert eventos[-1][1] == {"tipo": "respuesta", "texto": "Usa G03.",
                              "citas": [{"id": USO, "seccion": FRAGMENTOS[USO]["seccion"]}],
                              "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}], "aviso": agente.AVISO}
    assert "G99" not in r.text and "faq:99" not in r.text
    for _, d in eventos[:-2]:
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


PRIMERA = "¿Qué uso pongo?"
COMPLETA = "¿Qué uso pongo si es persona moral?"


def test_primer_turno_sin_reescritor(agente_falso):
    c = cliente(agente_falso(GUION, BUENA))
    eventos = sse(c.post("/preguntar", json={"pregunta": PRIMERA}).text)
    assert [n for n, _ in eventos] == ["avance"] * 4 + ["conversacion", "respuesta"]
    assert eventos[-2][1] == {"id": 1, "numero": 1}
    assert ("avance", {"mensaje": chat.ENTENDIENDO}) not in eventos
    [t] = c.get("/conversaciones/1").json()["turnos"]
    assert t["pregunta"] == t["completa"] == PRIMERA


def test_seguimiento_con_reescritor(agente_falso, monkeypatch, tmp_path):
    archivo = tmp_path / "r.jsonl"
    monkeypatch.setenv("CFDI_REGISTRO", str(archivo))
    vistos = []
    c = cliente(agente_falso(GUION, BUENA), rees=que_dice(COMPLETA, vistos))
    c.post("/preguntar", json={"pregunta": PRIMERA})
    eventos = sse(c.post("/preguntar", json={"pregunta": "¿y para persona moral?", "conversacion": 1}).text)
    assert eventos[0] == ("avance", {"mensaje": chat.ENTENDIENDO})
    assert eventos[1] == ("entendi", {"pregunta": COMPLETA})
    assert [n for n, _ in eventos[2:]] == ["avance"] * 4 + ["conversacion", "respuesta"]
    assert eventos[-2][1] == {"id": 1, "numero": 2}
    [prompt] = vistos
    assert PRIMERA in prompt and "Usa G03." in prompt and "¿y para persona moral?" in prompt
    assert json.loads(archivo.read_text(encoding="utf-8").splitlines()[-1])["pregunta"] == COMPLETA
    t = c.get("/conversaciones/1").json()["turnos"][1]
    assert t["pregunta"] == "¿y para persona moral?" and t["completa"] == COMPLETA


def test_entendi_solo_si_difiere(agente_falso):
    c = cliente(agente_falso([], BUENA), rees=que_dice("¿Qué uso pongo para una moral?"))
    c.post("/preguntar", json={"pregunta": PRIMERA})
    eventos = sse(c.post("/preguntar", json={"pregunta": " ¿Qué uso pongo para una moral? ", "conversacion": 1}).text)
    assert eventos[0] == ("avance", {"mensaje": chat.ENTENDIENDO})
    assert "entendi" not in [n for n, _ in eventos]


def test_turno_fallido_no_se_guarda(agente_falso):
    caido = cliente(agente.crear("test", MCPToolset(CAIDA)), url=CAIDA)
    [(nombre, _)] = sse(caido.post("/preguntar", json={"pregunta": PRIMERA}).text)
    assert nombre == "error" and caido.get("/conversaciones").json() == []

    def falla(mensajes, info):
        raise RuntimeError("fallo del reescritor")

    c = cliente(agente_falso([], BUENA), rees=reescritor.crear(FunctionModel(falla)))
    c.post("/preguntar", json={"pregunta": PRIMERA})
    eventos = sse(c.post("/preguntar", json={"pregunta": "¿y para moral?", "conversacion": 1}).text)
    assert eventos[0] == ("avance", {"mensaje": chat.ENTENDIENDO})
    [(nombre, datos)] = eventos[1:]
    assert nombre == "error"
    assert "Falló el modelo o la API" in datos["mensaje"] and "fallo del reescritor" in datos["mensaje"]
    assert len(c.get("/conversaciones/1").json()["turnos"]) == 1


@pytest.mark.parametrize("conversacion", [99, "1", True, []])
def test_conversacion_inexistente(agente_falso, conversacion):
    c = cliente(agente_falso([], BUENA))
    r = c.post("/preguntar", json={"pregunta": "¿…?", "conversacion": conversacion})
    assert sse(r.text) == [("error", {"mensaje": f"No existe la conversación {conversacion}."})]
    assert c.get("/conversaciones").json() == []


def test_seguimiento_vacio(agente_falso):
    c = cliente(agente_falso([], BUENA))
    c.post("/preguntar", json={"pregunta": PRIMERA})
    r = c.post("/preguntar", json={"pregunta": "  ", "conversacion": 1})
    assert sse(r.text) == [("error", {"mensaje": "La pregunta está vacía."})]


def test_lista_y_turnos(agente_falso):
    c = cliente(agente_falso(GUION, INVENTADA, BUENA), rees=que_dice(COMPLETA))
    respuestas = []
    for cuerpo in ({"pregunta": PRIMERA}, {"pregunta": "¿y para persona moral?", "conversacion": 1}):
        respuestas.append(sse(c.post("/preguntar", json=cuerpo).text)[-1][1])
    [conv] = c.get("/conversaciones").json()
    assert conv["id"] == 1 and conv["titulo"] == PRIMERA and set(conv) == {"id", "titulo", "creada", "actualizada"}
    r = c.get("/conversaciones/1")
    assert [t["respuesta"] for t in r.json()["turnos"]] == respuestas
    assert "G99" not in r.text and "faq:99" not in r.text  # nada sin verificar al reabrir
    falta = c.get("/conversaciones/99")
    assert falta.status_code == 404 and "99" in falta.json()["error"]
    assert c.get("/conversaciones/x").status_code == 404


NUEVA = {"tipo": "respuesta", "comprobante": "ingreso", "citas": [USO],
         "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}], "texto": "Usa G03 para gastos en general."}
RECHAZADA = {"tipo": "respuesta", "citas": ["faq:99"], "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}],
             "texto": "Usa G99, la clave rechazada."}


def test_parcial_antes_de_la_respuesta(agente_falso):
    c = cliente(agente_falso(GUION, RECHAZADA, NUEVA))
    r = c.post("/preguntar", json={"pregunta": PRIMERA})
    eventos = sse(r.text)
    nombres = [n for n, _ in eventos]
    parciales = [d for n, d in eventos if n == "parcial"]
    assert len(parciales) > 1 and all(set(d) == {"texto"} for d in parciales)
    assert parciales[-1]["texto"] == NUEVA["texto"]
    assert nombres[-2:] == ["conversacion", "respuesta"] and nombres.count("respuesta") == 1
    assert eventos[-1][1]["texto"] == NUEVA["texto"]
    primero = nombres.index("parcial")
    assert "avance" not in nombres[primero:]  # "Revisando…" nunca sale después del texto
    assert "G99" not in r.text and "faq:99" not in r.text and "rechazada" not in r.text
    assert not any(USO in d["texto"] or "c_UsoCFDI" in d["texto"] for d in parciales)
    [t] = c.get("/conversaciones/1").json()["turnos"]
    assert t["respuesta"] == eventos[-1][1]


def test_texto_primero_sin_parcial(agente_falso):
    r = cliente(agente_falso(GUION, BUENA)).post("/preguntar", json={"pregunta": PRIMERA})
    assert [n for n, _ in sse(r.text)] == ["avance"] * 4 + ["conversacion", "respuesta"]


def test_falla_despues_de_parcial():
    async def flujo(mensajes, info):
        if len(mensajes) == 1:
            yield {0: DeltaToolCall("buscar", '{"consulta": "uso"}', tool_call_id="1")}
            return
        yield {0: DeltaToolCall(info.output_tools[0].name, json.dumps(NUEVA)[:-5], tool_call_id="2")}
        raise RuntimeError("se cortó el flujo")

    herramientas = Herramientas([buscar, leer_fragmento, consultar_catalogo, listar_catalogos])
    c = cliente(agente.crear(FunctionModel(stream_function=flujo), herramientas))
    eventos = sse(c.post("/preguntar", json={"pregunta": PRIMERA}).text)
    nombres = [n for n, _ in eventos]
    assert "parcial" in nombres and nombres[-1] == "error" and "respuesta" not in nombres
    assert "se cortó el flujo" in eventos[-1][1]["mensaje"]
    assert c.get("/conversaciones").json() == []  # el turno no se guarda


def test_seguimiento_con_parcial(agente_falso):
    c = cliente(agente_falso([("buscar", {"consulta": "uso"})], NUEVA), rees=que_dice(COMPLETA))
    c.post("/preguntar", json={"pregunta": PRIMERA})
    eventos = sse(c.post("/preguntar", json={"pregunta": "¿y para moral?", "conversacion": 1}).text)
    nombres = [n for n, _ in eventos]
    assert nombres.index("entendi") < nombres.index("parcial") < nombres.index("conversacion")


def test_aviso_subsidio_en_el_chat(agente_falso):
    """Sale desde el primer texto parcial, aunque el modelo nombre el subsidio al final, y no se duplica al terminar."""
    c = cliente(agente_falso([("leer_fragmento", {"id": OTRO_PAGO})], SIN_CLAVE))
    eventos = sse(c.post("/preguntar", json={"pregunta": "¿Cómo registro el subsidio?"}).text)
    textos = [d["texto"] for n, d in eventos if n in ("parcial", "respuesta")]
    assert len(textos) > 1
    assert all(t.startswith(f"{agente.AVISO_SUBSIDIO}\n\nEl monto") and t.count("Importante:") == 1 for t in textos)
    assert textos[-1] == f"{agente.AVISO_SUBSIDIO}\n\n{SIN_CLAVE['texto']}"
    assert set(eventos[-1][1]) == {"tipo", "texto", "citas", "claves", "aviso"}
    [t] = c.get("/conversaciones/1").json()["turnos"]
    assert t["respuesta"] == eventos[-1][1]  # al reabrir la conversación se ve igual


def test_la_pagina_respeta_la_linea_en_blanco(agente_falso):
    assert ".texto, .parcial { white-space: pre-wrap; }" in cliente(agente_falso([], BUENA)).get("/").text
