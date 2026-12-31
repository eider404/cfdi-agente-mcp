import json

import anyio
import pytest
from pydantic_ai.models.function import FunctionModel

from cfdi_agente import agente
from conftest import FRAGMENTOS, Herramientas

USO = "anexo20:I/Receptor/UsoCFDI"
BUSCAR = [("buscar", {"consulta": "uso"})]
INVENTADA = {"tipo": "respuesta", "texto": "x", "citas": ["faq:99"], "claves": []}
VALIDA = {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": []}
CAMPOS = {"fecha", "pregunta", "modelo", "herramientas", "recuperados", "rechazos", "verificada", "respuesta", "tokens"}


def test_ejecucion(agente_falso):
    e = anyio.run(agente.ejecutar, agente_falso(BUSCAR, INVENTADA, VALIDA), "¿Qué uso pongo?")
    assert e.verificada
    assert e.herramientas == [{"nombre": "buscar", "args": {"consulta": "uso"}}]
    assert e.recuperados == list(FRAGMENTOS)
    assert len(e.rechazos) == 1 and "faq:99" in e.rechazos[0]
    assert e.respuesta.citas[0].id == USO
    assert e.tokens["pedidos"] == 3 and e.tokens["entrada"] > 0 and e.tokens["salida"] > 0
    assert e.modelo.startswith("function:")


def test_ejecucion_agotada(agente_falso):
    e = anyio.run(agente.ejecutar, agente_falso([], INVENTADA), "¿…?")
    assert not e.verificada
    assert e.respuesta == agente.Respuesta("no_encontrado", agente.NO_VERIFICADA, [], [])
    assert e.rechazos and "faq:99" in e.rechazos[0]
    assert e.tokens["pedidos"] == agente.REINTENTOS + 1
    assert e.herramientas == []


def test_registro(agente_falso, monkeypatch, tmp_path):
    archivo = tmp_path / "registro.jsonl"
    monkeypatch.setenv("CFDI_REGISTRO", str(archivo))
    anyio.run(agente.ejecutar, agente_falso(BUSCAR, VALIDA), "¿Qué uso pongo?")
    anyio.run(agente.ejecutar, agente_falso([], INVENTADA), "¿…?")
    texto = archivo.read_text(encoding="utf-8")
    lineas = [json.loads(li) for li in texto.splitlines()]
    assert len(lineas) == 2 and all(set(li) == CAMPOS for li in lineas)
    assert lineas[0]["respuesta"]["citas"] == [{"id": USO, "seccion": FRAGMENTOS[USO]["seccion"]}]
    assert lineas[0]["respuesta"]["aviso"] == agente.AVISO
    assert lineas[1]["verificada"] is False
    assert "¿Qué uso pongo?" in texto  # UTF-8 legible, sin \u


def test_registro_apagado(agente_falso, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CFDI_REGISTRO", " ")
    anyio.run(agente.ejecutar, agente_falso(BUSCAR, VALIDA), "¿Qué uso pongo?")
    assert list(tmp_path.iterdir()) == []


def test_sin_registro_si_falla(monkeypatch, tmp_path):
    archivo = tmp_path / "registro.jsonl"
    monkeypatch.setenv("CFDI_REGISTRO", str(archivo))

    def falla(mensajes, info):
        raise RuntimeError("fallo del modelo")
    with pytest.raises(RuntimeError):
        anyio.run(agente.ejecutar, agente.crear(FunctionModel(falla), Herramientas([])), "¿…?")
    assert not archivo.exists()


def test_registro_en_carpeta_nueva(agente_falso, monkeypatch, tmp_path):
    # AC-5: la carpeta no existe; la respuesta (ya pagada) se entrega y queda registrada
    archivo = tmp_path / "no" / "existe" / "registro.jsonl"
    monkeypatch.setenv("CFDI_REGISTRO", str(archivo))
    e = anyio.run(agente.ejecutar, agente_falso(BUSCAR, VALIDA), "¿Qué uso pongo?")
    assert e.respuesta.texto == "Usa G03."
    assert json.loads(archivo.read_text(encoding="utf-8"))["pregunta"] == "¿Qué uso pongo?"
