"""Anexo 20, apéndices 1, 2, 3, 5 y 6: un fragmento por subsección."""
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Fragmento

# El HTML no trae jerarquía fiable (h1, h2, <ol start> y párrafos hacen de encabezado): las secciones aparecen en
# este orden y cada una empieza en el primer elemento cuyo texto empieza así. None = de ahí al final se descarta
# (el Apéndice 7 duplica las preguntas frecuentes; los casos de uso 8–11 quedan fuera, decidido en T-8).
SECCIONES = [
    ("ap1", "Apéndice 1 "),
    ("ap2", "Apéndice 2 "),
    ("ap3", "Apéndice 3 "),
    ("ap5", "Apéndice 5 "),
    ("ap5/I", "I. Emisión de CFDI de tipo"),
    ("ap5/II", "II. Emisión de CFDI de tipo"),
    ("ap5/III", "Emisión de un CFDI de tipo “E” (Egreso) relacionado a varios comprobantes"),  # <ol start="3">
    ("ap5/IV", "Emisión de un CFDI de tipo “E” (Egreso) relacionado a un CFDI de tipo “I” (Ingreso) a futuro"),
    ("ap5/IV/A", "A. CFDI de Egresos relacionado"),
    ("ap5/IV/B", "B. CFDI de Egresos emitido sin relacionar"),
    ("ap6", "Apéndice 6 "),
    ("ap6/A", "A. Facturación aplicando anticipo con CFDI de egreso"),
    ("ap6/A/I", "I. Emisión de un CFDI por el valor del anticipo"),
    ("ap6/A/II", "II. Emisión de un CFDI por el valor total"),
    ("ap6/A/III", "III. Emisión de un CFDI de tipo"),
    ("ap6/B", "B. Facturación aplicando anticipo con remanente"),
    ("ap6/B/I", "I. Emisión de un CFDI por el valor del anticipo"),
    ("ap6/B/II", "II. Emisión de un CFDI por el remanente"),
    (None, "Apéndice 7 "),
]


def texto(el):
    return " ".join(el.get_text(" ", strip=True).split())


def secciones(soup):
    """[id, título, cuerpo] en orden de documento; lo que no abre sección ("Ejemplo:", h2 de ruido) va al cuerpo."""
    pendientes = iter(SECCIONES)
    siguiente = next(pendientes)
    resultado = []
    for el in soup.body.find_all(recursive=False):
        t = texto(el)
        if siguiente and t.startswith(siguiente[1]):
            resultado.append([siguiente[0], t, []])
            siguiente = next(pendientes, None)
        elif resultado and t:
            resultado[-1][2].append(t)
    assert siguiente is None, f"no apareció la sección {siguiente}"
    return resultado


def seccion(id, titulos):
    """Ruta para citar: el título del apéndice y el de cada sección en la ruta del id."""
    partes = id.split("/")
    return "Anexo 20, " + " › ".join(titulos["/".join(partes[:k])] for k in range(1, len(partes) + 1))


def parsear(ruta: Path) -> list[Fragmento]:
    secs = secciones(BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser"))
    titulos = {i: t for i, t, _ in secs if i}
    # Una sección sin texto propio (ap6/A, ap6/B) no es fragmento: solo presta su título a las de abajo.
    return [
        Fragmento(id=f"anexo20:{i}", documento="anexo20", seccion=seccion(i, titulos), tipo="apéndice",
                  texto=seccion(i, titulos) + "\n" + "\n".join(cuerpo))
        for i, _, cuerpo in secs if i and cuerpo
    ]
