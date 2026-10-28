"""Matriz de errores CFDI 4.0: un fragmento por código."""
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Documento, Fragmento

# Solo declara "Versión 4.0"; sin fecha.
DOCUMENTO = Documento("matriz", "Matriz de códigos de error para el Comprobante fiscal digital por Internet", "4.0",
                      None, "cfdv40-matriz-errores.html")


def texto(el):
    return " ".join(el.get_text(" ", strip=True).split())


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    fragmentos = []
    for tr in soup.find_all("tr")[2:]:  # título y encabezado
        num, elemento, atributo, validacion, codigo, descripcion = [texto(td) for td in tr.find_all("td")][:6]
        fragmentos.append(Fragmento(
            id=f"matriz:{codigo}",
            documento="matriz",
            seccion=f"Matriz de errores CFDI 4.0 › {codigo}",
            tipo="error",
            texto=(f"Matriz de errores CFDI 4.0 · Código {codigo} (núm. {num})\n"
                   f"Elemento: {elemento} · Atributo: {atributo}\n"
                   f"Validación: {validacion}\n"
                   f"Descripción del error: {descripcion}"),
        ))
    ids = [f.id for f in fragmentos]
    assert len(ids) == len(set(ids)), "códigos repetidos en la matriz"
    return fragmentos
