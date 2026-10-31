"""Guía de llenado de Pagos 2.0: secciones I (tipo P) y II (complemento) por campo y nodo, más la Introducción."""
import re
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Documento, Fragmento
from cfdi_mcp.parsers.anexo20 import Bloque, ascii_, texto

# Como en el Anexo 20, el HTML no trae jerarquía: las filas "Nodo:" de cada sección aparecen en este orden.
NODOS_I = [
    "Comprobante", "InformacionGlobal", "CfdiRelacionados", "CfdiRelacionados/CfdiRelacionado", "Emisor", "Receptor",
    "Conceptos", "Conceptos/Concepto", "Conceptos/Concepto/Impuestos", "Conceptos/Concepto/ACuentaTerceros",
    "Conceptos/Concepto/InformacionAduanera", "Conceptos/Concepto/CuentaPredial",
    "Conceptos/Concepto/ComplementoConcepto", "Conceptos/Concepto/Parte", "Impuestos", "Complemento", "Addenda",
]
NODOS_II = [  # ruta sin la raíz Pagos (como anexo20:I/… sin Comprobante); la raíz es el nodo "Pagos"
    "Pagos", "Totales", "Pago", "Pago/DoctoRelacionado", "Pago/DoctoRelacionado/ImpuestosDR",
    "Pago/DoctoRelacionado/ImpuestosDR/RetencionesDR", "Pago/DoctoRelacionado/ImpuestosDR/RetencionesDR/RetencionDR",
    "Pago/DoctoRelacionado/ImpuestosDR/TrasladosDR", "Pago/DoctoRelacionado/ImpuestosDR/TrasladosDR/TrasladoDR",
    "Pago/ImpuestosP", "Pago/ImpuestosP/RetencionesP", "Pago/ImpuestosP/RetencionesP/RetencionP",
    "Pago/ImpuestosP/TrasladosP", "Pago/ImpuestosP/TrasladosP/TrasladoP",
]
# A diferencia de anexo20.CAMPO: hay campos con dígitos (TotalTrasladosBaseIVA16) y campos de una sola frase ("Este
# campo no debe existir."), que en el tipo P son justo la respuesta.
CAMPO = re.compile(r"^[A-ZÁÉÍÓÚ][A-Za-z0-9ÁÉÍÓÚáéíóú ]*$")
NO_EXISTE = "Este campo no debe existir"
GUIA = "Guía de llenado Pagos 2.0"
# parte: (inicio de su encabezado, inicio del siguiente, fuente en el texto, sección para citar, nodos)
PARTES = {
    "I": ("I. Guía de llenado del comprobante", "II. Guía de llenado del",
          f"{GUIA}, sección I (comprobante tipo P al que se incorpora el complemento de pagos)",
          f"{GUIA}, I. Comprobante tipo P", NODOS_I),
    "II": ("II. Guía de llenado del", "Glosario",
           f"{GUIA}, sección II (complemento para recepción de pagos del comprobante tipo P)",
           f"{GUIA}, II. Complemento para recepción de pagos", NODOS_II),
}
# Control de cambios: publicada el 31/12/2021; última revisión 4, "16 de enero 2026".
DOCUMENTO = Documento("pagos20", "Guía de llenado del comprobante al que se le incorpore el complemento para "
                      "recepción de pagos", "2.0 rev. 4", "2026-01-16", "pagos20-guia-llenado.html")


def hijo(soup, inicio):
    """El primer hijo de <body> cuyo texto empieza con `inicio`."""
    return next(el for el in soup.body.find_all(recursive=False) if texto(el).startswith(inicio))


def filas(ini, fin):
    """Filas de las tablas y párrafos sueltos entre dos encabezados, en orden de documento."""
    for el in ini.find_all_next():
        if el is fin:
            break
        if el.name == "tr":
            f = [texto(c) for c in el.find_all(["td", "th"], recursive=False)]
        elif el.name == "p" and el.find_parent("table") is None:
            f = [texto(el)]
        else:
            continue
        if any(f):
            yield f


def bloques(soup, parte):
    inicio, fin, fuente, _, nodos = PARTES[parte]
    rutas = iter(nodos)
    resultado = []
    for f in filas(hijo(soup, inicio), hijo(soup, fin)):
        if f[0].startswith("Nodo:"):
            ruta = next(rutas)
            nombre = f[0].removeprefix("Nodo:").replace(" ", "")  # "Nodo: Emisor", "Nodo:Complemento Concepto"
            assert ruta.split("/")[-1] == nombre, f"se esperaba el nodo {ruta}, llegó {nombre}"
            resultado.append(Bloque(ruta, None, f[1], fuente=fuente))
        elif resultado and len(f) == 2 and CAMPO.match(f[0]) and (len(f[1]) > 40 or f[1].startswith(NO_EXISTE)):
            resultado.append(Bloque(resultado[-1].ruta, ascii_(f[0]), f[1], fuente=fuente))
        elif resultado:
            resultado[-1].extras.append(" | ".join(c for c in f if c))
    assert next(rutas, None) is None, f"faltan nodos en la sección {parte}"
    return resultado


def campos(soup, parte) -> list[Fragmento]:
    seccion = PARTES[parte][3]
    return [
        Fragmento(
            id=f"pagos20:{parte}/{b.ruta}" + (f"/{b.campo}" if b.campo else ""),
            documento="pagos20",
            seccion=" › ".join([seccion, *b.ruta.split("/"), *([b.campo] if b.campo else [])]),
            tipo="campo" if b.campo else "nodo",
            texto=b.texto(),
        )
        for b in bloques(soup, parte)
    ]


def introduccion(soup) -> Fragmento:
    """Del h2 "Introducción" a la sección I (el índice es un párrafo que también empieza con "Introducción")."""
    cuerpo, dentro = [], False
    for el in soup.body.find_all(recursive=False):
        t = texto(el)
        if el.name == "h2" and t == "Introducción":
            dentro = True
        elif t.startswith(PARTES["I"][0]):
            break
        elif dentro and t:
            cuerpo.append(t)
    assert cuerpo, "no apareció la Introducción"
    seccion = f"{GUIA}, Introducción"
    return Fragmento("pagos20:intro", "pagos20", seccion, "sección", seccion + "\n" + "\n".join(cuerpo))


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    fragmentos = campos(soup, "I") + campos(soup, "II") + [introduccion(soup)]
    ids = [f.id for f in fragmentos]
    assert len(ids) == len(set(ids)), "ids repetidos en la guía de Pagos 2.0"
    return fragmentos
