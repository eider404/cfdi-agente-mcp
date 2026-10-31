from datetime import datetime

import anyio
import pytest

from cfdi_agente import agente, evaluar, preguntar
from conftest import FRAGMENTOS

CAIDA = "http://127.0.0.1:1/mcp"
USO = "anexo20:I/Receptor/UsoCFDI"
SALIDA = {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": []}
PREGUNTAS = [
    {"id": 1, "categoria": "llenado", "pregunta": "¿Qué uso de CFDI pongo?", "tipo": "respuesta",
     "respuesta": "G03.", "esperados": [USO]},
    {"id": 2, "categoria": "errores", "pregunta": "¿Qué significa CFDI40147?", "tipo": "respuesta",
     "respuesta": "…", "esperados": ["matriz:CFDI40147"]},
    {"id": 3, "categoria": "fuera", "pregunta": "¿Qué régimen me conviene?", "tipo": "no_encontrado",
     "respuesta": "No opina.", "esperados": []},
]


def ejecucion(verificada=True, rechazos=()):
    return agente.Ejecucion("2026-10-30T12:00:00", "¿…?", "test", [], [USO], list(rechazos), verificada,
                            agente.Respuesta("respuesta", "x", [], []), {"entrada": 1, "salida": 1, "pedidos": 1})


def test_recuperado():
    assert [evaluar.recuperado(p, ejecucion()) for p in PREGUNTAS] == ["sí", "no", "—"]


def test_validador():
    assert evaluar.validador(ejecucion()) == "sí"
    assert evaluar.validador(ejecucion(rechazos=["a"])) == "sí (1 rechazo)"
    assert evaluar.validador(ejecucion(rechazos=["a", "b"])) == "sí (2 rechazos)"
    assert evaluar.validador(ejecucion(verificada=False, rechazos=["a", "b"])) == "no"


def test_evaluar(agente_falso, tmp_path):
    archivo = tmp_path / "evaluaciones" / "r.md"
    anyio.run(evaluar.evaluar, agente_falso([("buscar", {"consulta": "uso"})], SALIDA), preguntar.URL, PREGUNTAS,
              archivo)
    texto = archivo.read_text(encoding="utf-8")
    assert texto.startswith("# Evaluación ")
    assert "Modelo: function:" in texto
    assert "## 1 · llenado · recuperado: sí · validador: sí" in texto
    assert "## 2 · errores · recuperado: no · validador: sí" in texto
    assert "## 3 · fuera · recuperado: — · validador: sí" in texto
    assert "**Esperado:** [no_encontrado] No opina." in texto
    assert f"- {FRAGMENTOS[USO]['seccion']} ({USO})" in texto
    assert texto.count("Revisión: [ ] pasa  [ ] falla") == 3


def test_main_cfdi_mcp_caido(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CFDI_MODELO", "test")
    monkeypatch.setenv("CFDI_MCP_URL", CAIDA)
    monkeypatch.setattr("sys.argv", ["evaluar", "--ids", "1"])
    with pytest.raises(SystemExit) as e:
        evaluar.main()
    assert "cfdi-mcp" in str(e.value.code) and CAIDA in str(e.value.code)
    assert len(list((tmp_path / "evaluaciones").iterdir())) == 1  # solo el encabezado


def test_ids_inexistentes(monkeypatch):
    monkeypatch.setattr("sys.argv", ["evaluar", "--ids", "999"])
    with pytest.raises(SystemExit) as e:
        evaluar.main()
    assert e.value.code == 2


def test_archivo():
    # AC-5: dos corridas en el mismo minuto no se pisan
    a, b = evaluar.archivo(datetime(2026, 10, 31, 12, 5, 7)), evaluar.archivo(datetime(2026, 10, 31, 12, 5, 8))
    assert a == evaluar.CARPETA / "2026-10-31-120507.md"
    assert a != b
