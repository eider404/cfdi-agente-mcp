"""Anexo 20, sección I (guía de llenado del CFDI): fragmentos por campo o por nodo."""
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Documento, Fragmento

# El HTML no trae jerarquía: las filas "Nodo:" aparecen en este orden.
NODOS = [
    "Comprobante", "InformacionGlobal", "CfdiRelacionados", "CfdiRelacionados/CfdiRelacionado",
    "Emisor", "Receptor", "Conceptos", "Conceptos/Concepto",
    "Conceptos/Concepto/Impuestos", "Conceptos/Concepto/Impuestos/Traslados",
    "Conceptos/Concepto/Impuestos/Traslados/Traslado", "Conceptos/Concepto/Impuestos/Retenciones",
    "Conceptos/Concepto/Impuestos/Retenciones/Retencion", "Conceptos/Concepto/ACuentaTerceros",
    "Conceptos/Concepto/InformacionAduanera", "Conceptos/Concepto/CuentaPredial",
    "Conceptos/Concepto/ComplementoConcepto", "Conceptos/Concepto/Parte",
    "Conceptos/Concepto/Parte/InformacionAduanera",
    "Impuestos", "Impuestos/Retenciones", "Impuestos/Retenciones/Retencion",
    "Impuestos/Traslados", "Impuestos/Traslados/Traslado", "Complemento", "Addenda",
]
CAMPO = re.compile(r"^[A-ZÁÉÍÓÚ][A-Za-zÁÉÍÓÚáéíóú ]*$")
CATALOGO = re.compile(r"\bc_[A-Za-z]+")
SECCION = "Anexo 20, I. Guía de llenado del CFDI"
# Control de cambios de la guía: publicada el 31/12/2021; última revisión 3, "16 de enero 2026".
DOCUMENTO = Documento("anexo20", "Anexo 20. Guía de llenado de los comprobantes fiscales digitales por Internet",
                      "4.0 rev. 3", "2026-01-16", "anexo20-guia-llenado.html")
# Erratas de la guía: (ruta, campo) → (texto del SAT que la delata, nota). El texto del SAT no se toca: la nota va
# en su propia línea al final del fragmento.
ERRATAS: dict[tuple[str, str | None], tuple[str, str]] = {
    ("Conceptos/Concepto", "ValorUnitario"): (
        "“T” (Ingreso)",
        "donde la guía dice “T” (Ingreso) se lee “I”, la clave de Ingreso en c_TipoDeComprobante; "
        "“T” es Traslado."),
}


@dataclass
class Bloque:
    ruta: str
    campo: str | None
    descripcion: str
    extras: list[str] = field(default_factory=list)
    fuente: str = "Anexo 20, sección I"  # la guía de Pagos 2.0 pone la suya (parsers/pagos20.py)
    nota: str | None = None  # errata del SAT aclarada por el corpus (ERRATAS)

    def texto(self):
        cabecera = f"{self.fuente} · Nodo {self.ruta}" + (f" · Campo {self.campo}" if self.campo else "")
        lineas = [cabecera, self.descripcion]
        if self.extras:
            lineas += ["Tablas y notas de la guía para este campo:", *self.extras]
            if m := CATALOGO.search(" ".join(self.extras)):
                lineas.append(f"Nota: las claves válidas y vigentes se consultan en el catálogo {m[0]}; "
                              "la tabla anterior es la que muestra la guía y puede no estar completa.")
        if self.nota:
            lineas.append(f"Nota del corpus (no es texto del SAT): {self.nota}")
        return "\n".join(lineas)


def texto(el):
    return " ".join(el.get_text(" ", strip=True).split())


def ascii_(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().replace(" ", "")


def filas(soup):
    """Filas de las tablas y párrafos sueltos de la sección I, en orden de documento."""
    ini = soup.find("h2", id=lambda x: x and x.startswith("i.-guía-de-llenado"))
    fin = soup.find("h2", id=lambda x: x and x.startswith("ii.-guía-de-llenado"))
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


def bloques(soup):
    rutas = iter(NODOS)
    resultado = []
    for f in filas(soup):
        if f[0].startswith("Nodo:"):
            ruta = next(rutas)
            nombre = f[0].removeprefix("Nodo:").strip()
            assert ruta.split("/")[-1] == nombre, f"se esperaba el nodo {ruta}, llegó {nombre}"
            resultado.append(Bloque(ruta, None, f[1] if len(f) > 1 else ""))
        elif resultado and len(f) == 2 and CAMPO.match(f[0]) and len(f[1]) > 40:
            resultado.append(Bloque(resultado[-1].ruta, ascii_(f[0]), f[1]))
        elif resultado:
            resultado[-1].extras.append(" | ".join(c for c in f if c))
    for b in resultado:
        if (b.ruta, b.campo) in ERRATAS:
            errata, b.nota = ERRATAS[(b.ruta, b.campo)]
            assert errata in b.descripcion, f"la errata de {b.ruta}/{b.campo} ya no está en la guía: revisa ERRATAS"
    assert next(rutas, None) is None, "faltan nodos en la sección I"
    return resultado


def seccion(ruta, campo=None):
    return " › ".join([SECCION, *ruta.split("/"), *([campo] if campo else [])])


def parsear(ruta: Path, granularidad: str = "campo") -> list[Fragmento]:
    if granularidad not in ("campo", "nodo"):
        raise ValueError(f"granularidad desconocida: {granularidad}")
    bs = bloques(BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser"))

    if granularidad == "campo":
        fragmentos = [
            Fragmento(
                id=f"anexo20:I/{b.ruta}" + (f"/{b.campo}" if b.campo else ""),
                documento="anexo20",
                seccion=seccion(b.ruta, b.campo),
                tipo="campo" if b.campo else "nodo",
                texto=b.texto(),
            )
            for b in bs
        ]
    else:
        fragmentos = []
        for b in bs:
            if b.campo is None:
                fragmentos.append(Fragmento(f"anexo20:I/{b.ruta}", "anexo20", seccion(b.ruta), "nodo", b.texto()))
            else:
                nodo = fragmentos[-1]
                cuerpo = b.texto().split("\n", 1)[1]
                fragmentos[-1] = Fragmento(nodo.id, nodo.documento, nodo.seccion, nodo.tipo,
                                           f"{nodo.texto}\n\n[#{b.campo}]\n{cuerpo}")

    ids = [f.id for f in fragmentos]
    assert len(ids) == len(set(ids)), "ids repetidos en la sección I"
    return fragmentos
