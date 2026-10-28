"""Preguntas frecuentes del Anexo 20 v4.0: un fragmento por pregunta."""
import re
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Documento, Fragmento

NUM = re.compile(r"^(\d+)\.\s*(.*)$")
# Solo declara "versión 4.0"; sin fecha.
DOCUMENTO = Documento("faq", "Preguntas y respuestas sobre el Anexo 20 versión 4.0", "4.0", None,
                      "cfdv40-preguntas-frecuentes.html")


def texto(el):
    return " ".join(el.get_text(" ", strip=True).split())


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    preguntas = []  # [numero, titulo, cuerpo]
    for el in soup.body.find_all(recursive=False):
        t = texto(el)
        if el.name == "h2" and (m := NUM.match(t)):
            preguntas.append([int(m[1]), m[2], []])
        elif el.name == "ol" and el.get("start"):  # la 27, la 30 y la 38 vienen en <ol start="N">
            preguntas.append([int(el["start"]), t, []])
        elif el.name == "h2" and preguntas and not preguntas[-1][2] and t != "Ejemplo:":
            preguntas[-1][1] += " " + t  # cola del título de la 30
        elif preguntas and t:
            preguntas[-1][2].append(t)

    assert [p[0] for p in preguntas] == list(range(1, 43)), "la FAQ no trae las preguntas 1..42"
    return [
        Fragmento(
            id=f"faq:{n}",
            documento="faq",
            seccion=f"Preguntas frecuentes Anexo 20 v4.0 › Pregunta {n}",
            tipo="pregunta",
            texto=f"Pregunta {n}. {titulo}\n" + "\n".join(cuerpo),
        )
        for n, titulo, cuerpo in preguntas
    ]
