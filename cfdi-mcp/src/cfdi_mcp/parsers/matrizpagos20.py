"""Matriz de errores del complemento Pagos 2.0: un fragmento por código."""
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Documento, Fragmento
from cfdi_mcp.parsers.matriz import texto

# Solo declara "Revisión B"; sin fecha.
DOCUMENTO = Documento("matrizpagos20", "Matriz de códigos de error del Complemento para Recepción de Pagos 2.0",
                      "2.0 rev. B", None, "pagos20-matriz-errores.html")


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    fragmentos, grupo = [], ""
    for tr in soup.find_all("tr")[2:]:  # título y encabezado
        celdas = [texto(td) for td in tr.find_all("td")]
        if len(celdas) == 1:  # título de bloque: errores del comprobante base o del complemento
            grupo = celdas[0]
            continue
        num, elemento, atributo, validacion, codigo, descripcion = celdas
        fragmentos.append(Fragmento(
            id=f"matrizpagos20:{codigo}",
            documento="matrizpagos20",
            seccion=f"Matriz de errores Pagos 2.0 › {codigo}",
            tipo="error",
            texto=(f"Matriz de errores del complemento Pagos 2.0 · Código {codigo} (núm. {num})\n"
                   f"{grupo}\n"
                   f"Elemento: {elemento} · Atributo: {atributo}\n"
                   f"Validación: {validacion}\n"
                   f"Descripción del error: {descripcion}"),
        ))
    ids = [f.id for f in fragmentos]
    assert len(ids) == len(set(ids)), "códigos repetidos en la matriz de Pagos 2.0"
    return fragmentos
