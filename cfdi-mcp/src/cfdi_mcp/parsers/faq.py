"""Preguntas frecuentes del Anexo 20 v4.0: un fragmento por pregunta."""
import re
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Documento, Fragmento

NUM = re.compile(r"^(\d+)\.\s*(.*)$")
# Solo declara "versión 4.0"; sin fecha.
DOCUMENTO = Documento("faq", "Preguntas y respuestas sobre el Anexo 20 versión 4.0", "4.0", None,
                      "cfdv40-preguntas-frecuentes.html")


@dataclass
class Pregunta:
    numero: int
    titulo: str
    cuerpo: list[str] = field(default_factory=list)


def texto(el):
    return " ".join(el.get_text(" ", strip=True).split())


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    preguntas = []
    for el in soup.body.find_all(recursive=False):  # ty: ignore[missing-union-attribute]  # la fuente trae <body>
        t = texto(el)
        if el.name == "h2" and (m := NUM.match(t)):
            preguntas.append(Pregunta(int(m[1]), m[2]))
        elif el.name == "ol" and el.get("start"):  # la 27, la 30 y la 38 vienen en <ol start="N">
            # bs4 solo da una lista en atributos como class; start es siempre un str
            preguntas.append(Pregunta(int(el["start"]), t))  # ty: ignore[invalid-argument-type]  # ver arriba
        elif el.name == "h2" and preguntas and not preguntas[-1].cuerpo and t != "Ejemplo:":
            preguntas[-1].titulo += " " + t  # cola del título de la 30
        elif preguntas and t:
            preguntas[-1].cuerpo.append(t)

    assert [p.numero for p in preguntas] == list(range(1, 43)), "la FAQ no trae las preguntas 1..42"
    return [
        Fragmento(
            id=f"faq:{p.numero}",
            documento="faq",
            seccion=f"Preguntas frecuentes Anexo 20 v4.0 › Pregunta {p.numero}",
            tipo="pregunta",
            texto=f"Pregunta {p.numero}. {p.titulo}\n" + "\n".join(p.cuerpo),
        )
        for p in preguntas
    ]
