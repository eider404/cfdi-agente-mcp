"""preguntas.yaml (raíz del repo): forma del set de prueba y que cada id esperado exista (T-6)."""
from collections import Counter

import anyio
import yaml
from mcp.client import Client

from cfdi_mcp import ingesta, servidor

PREGUNTAS = yaml.safe_load((ingesta.ROOT / "preguntas.yaml").read_text(encoding="utf-8"))
CATEGORIAS = {"llenado", "errores", "egreso", "pago", "nomina", "fuera", "coloquial"}
TIPOS = {"respuesta", "repregunta", "no_encontrado"}
CAMPOS = {"id", "categoria", "pregunta", "tipo", "respuesta", "esperados"}


def test_forma():
    assert [p["id"] for p in PREGUNTAS] == list(range(1, len(PREGUNTAS) + 1))
    for p in PREGUNTAS:
        assert set(p) == CAMPOS and p["categoria"] in CATEGORIAS and p["tipo"] in TIPOS, p
        assert p["pregunta"].strip() and p["respuesta"].strip(), p
        assert isinstance(p["esperados"], list) and len(set(p["esperados"])) == len(p["esperados"]), p
        if p["tipo"] == "respuesta":
            assert p["esperados"], p
        if p["tipo"] == "no_encontrado" or p["categoria"] == "fuera":  # AC-2
            assert p["esperados"] == [] and p["tipo"] != "respuesta", p


def test_reparto():
    cuenta = Counter(p["categoria"] for p in PREGUNTAS)
    assert set(cuenta) == CATEGORIAS and all(8 <= n <= 12 for n in cuenta.values()), cuenta


def test_esperados_existen(ruta_db, falsos):
    """Cada id esperado lo devuelve leer_fragmento (AC-5)."""
    ids = sorted({i for p in PREGUNTAS for i in p["esperados"]})

    async def leer():
        async with Client(servidor.crear(ruta_db, falsos)) as c:
            return {i: await c.call_tool("leer_fragmento", {"id": i}) for i in ids}

    faltan = [i for i, r in anyio.run(leer).items() if r.is_error or r.structured_content["id"] != i]
    assert not faltan
