"""Guía de llenado de Nómina 1.2: secciones I (tipo N) y II (complemento) por campo y nodo, sus párrafos de entrada y
la Introducción. Los apéndices van en nomina12_apendices.py."""
import re
import unicodedata
from dataclasses import dataclass, field, replace
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.catalogos import NOMBRES
from cfdi_mcp.fragmento import Documento, Fragmento
from cfdi_mcp.parsers.anexo20 import ascii_, texto
from cfdi_mcp.parsers.pagos20 import NODOS_I, hijo  # la sección I trae los mismos nodos, en el mismo orden

# El HTML no trae jerarquía: las filas "Nodo:" de la sección II aparecen en este orden.
NODOS_II = [  # ruta sin la raíz Nomina (como pagos20:II/… sin Pagos); la raíz es el nodo "Nomina"
    "Nomina", "Emisor", "Emisor/EntidadSNCF", "Receptor", "Receptor/SubContratacion",
    "Percepciones", "Percepciones/Percepcion", "Percepciones/Percepcion/AccionesOTitulos",
    "Percepciones/Percepcion/HorasExtra", "Percepciones/JubilacionPensionRetiro",
    "Percepciones/SeparacionIndemnizacion", "Deducciones", "Deducciones/Deduccion",
    "OtrosPagos", "OtrosPagos/OtroPago", "OtrosPagos/OtroPago/SubsidioAlEmpleo",
    "OtrosPagos/OtroPago/CompensacionSaldosAFavor", "Incapacidades", "Incapacidades/Incapacidad",
]
ENCABEZADO = "Nombre del nodo o atributo"
CAMPO = re.compile(r"[A-Z][A-Za-zñü]*")  # ya sin tildes (nombre); el XML sí lleva ü y ñ: Antigüedad, Año
CATALOGO = re.compile(r"(c_[^\W\d]+)\d*")  # la celda completa: "c_Banco", "c_CodigoPostal01000"

# Defectos del HTML, cotejados con docs/originales/nomina12-guia-llenado.pdf. Las celdas se citan como están; se
# corrigen los nombres de campo, que forman el id y la sección.
MAL_ESCRITOS = {"IngresoAccumulable": "IngresoAcumulable", "IngresoNoAccumulable": "IngresoNoAcumulable"}
# Dos campos del PDF que el HTML juntó en una fila: nombre → (primero, segundo, inicio del texto del segundo). Quedan
# en un solo fragmento, con la celda íntegra, que nombra a los dos y dice qué texto es de cada uno.
JUNTOS = {"SaldoAFavorAño": ("SaldoAFavor", "Año", "Se debe registrar el año en que se determinó")}
# Notas al pie que el HTML perdió (solo dejó la llamada): (parte, ruta, campo) → (llamada, nota)
AL_PIE = {
    ("I", None, None): (
        "^{1}",
        "Cuando se hace referencia en este documento a comprobante de nómina, complemento de nómina o a la nómina en "
        "general se esta aludiendo tanto a los casos de sueldos y salarios e ingresos asimilados a salarios."),
    ("II", "OtrosPagos/OtroPago", "TipoOtroPago"): (
        "^{2}",
        "El patrón asume el gasto no deducible cuando el viático se haya ejercido mediante tarjeta corporativa y no "
        "reúna los requisitos establecidos en las disposiciones fiscales correspondientes."),
}
# La Nota 13 del Apéndice 1 limita lo que la guía dice del subsidio "efectivamente entregado": acompaña a cada fragmento
# que lo dice así, porque quien lee uno no ve la nota. A SubsidioCausado no le toca: pide el causado "conforme a la
# normatividad vigente". El HTML también lo escribe pegado: "efectivamenteentregado".
ENTREGADO = re.compile(r"efectivamente\s*entregado")
# La Nota 13 llama "vigente" al decreto de 2013, y ya no lo es. Va después de ella en todos los fragmentos que la llevan.
DECRETO_2024 = (
    "Nota del corpus (no es texto del SAT): la guía llama vigente al decreto del 11 de diciembre de 2013, pero desde el "
    "1 de mayo de 2024 aplica otro (DOF, https://dof.gob.mx/nota_detalle_popup.php?codigo=5725287), con el que no se "
    "entrega al trabajador ninguna cantidad por este subsidio. La guía no explica cómo registrar el subsidio con el "
    "decreto de 2024.")

GUIA = "Guía de llenado Nómina 1.2"
# parte: (inicio de su encabezado, inicio del siguiente, fuente en el texto, sección para citar, nodos)
PARTES = {
    "I": ("I. Guía de llenado del comprobante", "II. Guía de llenado del",
          f"{GUIA}, sección I (comprobante tipo N al que se incorpora el complemento de nómina)",
          f"{GUIA}, I. Comprobante tipo N", NODOS_I),
    "II": ("II. Guía de llenado del", "Glosario",
           f"{GUIA}, sección II (complemento de nómina del comprobante tipo N)",
           f"{GUIA}, II. Complemento de nómina", NODOS_II),
}
# Control de cambios: publicada el 30/06/2017; última revisión 8, "16 de enero 2026".
DOCUMENTO = Documento("nomina12", "Guía de llenado del comprobante del recibo de pago de nómina y su complemento",
                      "1.2 rev. 8", "2026-01-16", "nomina12-guia-llenado.html")


@dataclass
class Bloque:
    parte: str
    ruta: str | None  # None: los párrafos de entrada de la sección, antes de su primer nodo
    campo: str | None
    descripcion: str
    extras: list[str] = field(default_factory=list)
    catalogo: str | None = None  # el de la primera tabla de ejemplo del campo
    nota: str | None = None  # qué texto es de cada campo (JUNTOS)

    def texto(self):
        cabecera = PARTES[self.parte][2]
        if self.ruta:
            cabecera += f" · Nodo {self.ruta}" + (f" · Campo {self.campo}" if self.campo else "")
        lineas = [cabecera, self.descripcion]
        if self.extras:
            lineas += ["Tablas y notas de la guía para este campo:", *self.extras]
        if pie := AL_PIE.get((self.parte, self.ruta, self.campo)):
            llamada, nota = pie
            assert llamada in self.descripcion, f"la llamada {llamada} ya no está en la guía: revisa AL_PIE"
            lineas.append(f"Nota al pie {llamada} de la guía: {nota}")
        if self.catalogo:
            donde = ("las claves válidas y vigentes se consultan en ese catálogo" if self.catalogo in NOMBRES else
                     "ese catálogo no está entre los que se pueden consultar aquí: está en el Portal del SAT")
            lineas.append(f"Nota del corpus (no es texto del SAT): lo anterior son las claves de {self.catalogo} "
                          f"que muestra la guía y pueden no estar todas; {donde}.")
        if self.nota:
            lineas.append(f"Nota del corpus (no es texto del SAT): {self.nota}")
        return "\n".join(lineas + mal_escritos(lineas))


def mal_escritos(lineas) -> list[str]:
    """Una nota por cada nombre de campo que esas líneas traen mal escrito."""
    return [f"Nota del corpus (no es texto del SAT): donde dice {mal} se lee {bien}, el nombre del campo en el PDF de "
            "la guía." for mal, bien in MAL_ESCRITOS.items() if any(re.search(rf"\b{mal}\b", t) for t in lineas)]


def nombre(s):
    """Nombre de nodo o campo como va en el XML: sin espacios ni tildes ("Deducción"), con ü y ñ ("NumAñosServicio")."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", s).replace("\u0301", "")).replace(" ", "")


def filas(tabla):
    """(celda de la columna de nombres, demás celdas no vacías) por fila. La primera es None si esa columna la ocupa
    el rowspan de una fila anterior: ahí la primera celda es de una tabla de ejemplo ("Cheque", "IP"), no un campo."""
    ocupadas = 0
    for tr in tabla.find_all("tr"):
        celdas = tr.find_all(["td", "th"], recursive=False)
        primera = None
        if ocupadas:
            ocupadas -= 1
        else:
            ocupadas = int(celdas[0].get("rowspan", 1)) - 1
            primera = texto(celdas.pop(0))
        yield primera, [t for c in celdas if (t := texto(c))]
    assert not ocupadas, "un rowspan de la columna de nombres se sale de su tabla"


def agregar(b: Bloque, primera, celdas):
    """Una fila sin nombre es del último campo: sigue su texto, o es una tabla de ejemplo o una nota."""
    if primera == "" and len(celdas) == 1 and not b.extras:
        b.descripcion += ("\n" if b.descripcion.endswith((".", ":")) else " ") + celdas[0]  # la celda se partió
        return
    b.extras.append(" | ".join(celdas))
    if b.catalogo is None and (m := CATALOGO.fullmatch(nombre(celdas[0]))):
        b.catalogo = m[1]


def bloques(soup, parte) -> list[Bloque]:
    inicio, fin, _, _, nodos = PARTES[parte]
    rutas = iter(nodos)
    entrada = Bloque(parte, None, None, "")
    resultado = [entrada]
    fin = hijo(soup, fin)
    for el in hijo(soup, inicio).find_next_siblings():
        if el is fin:
            break
        if el.name != "table":
            assert resultado[-1] is entrada, f"texto suelto entre las tablas de la sección {parte}: {texto(el)[:60]}"
            entrada.descripcion = f"{entrada.descripcion}\n{texto(el)}".strip()
            continue
        for primera, celdas in filas(el):
            if primera == ENCABEZADO or not (primera or celdas):
                continue
            if not primera:
                assert resultado[-1].ruta, f"fila sin campo al que pertenezca: {celdas}"
                agregar(resultado[-1], primera, celdas)
                continue
            assert len(celdas) == 1, f"se esperaba una descripción para {primera}, llegó {celdas}"
            if primera.startswith("Nodo:"):
                ruta, nodo = next(rutas), nombre(primera.removeprefix("Nodo:"))
                assert ruta.split("/")[-1] == nodo, f"se esperaba el nodo {ruta}, llegó {nodo}"
                resultado.append(Bloque(parte, ruta, None, celdas[0]))
                continue
            ruta = resultado[-1].ruta
            if primera in JUNTOS:
                uno, otro, marca = JUNTOS[primera]
                assert marca in celdas[0], f"no apareció el texto de {otro} en {primera}: revisa JUNTOS"
                resultado.append(Bloque(parte, ruta, f"{uno} y {otro}", celdas[0], nota=(
                    f"son dos campos, {uno} y {otro}. Lo que va antes de “{marca}” es de {uno}; de ahí en adelante, "
                    f"de {otro}.")))
                continue
            campo = MAL_ESCRITOS.get(primera, nombre(primera))
            assert ruta and CAMPO.fullmatch(campo), f"no parece un campo: {primera}"
            resultado.append(Bloque(parte, ruta, campo, celdas[0]))
    assert next(rutas, None) is None, f"faltan nodos en la sección {parte}"
    return resultado


def fragmento(b: Bloque) -> Fragmento:
    ruta = b.ruta.split("/") if b.ruta else []
    campo = [b.campo] if b.campo else []
    return Fragmento(
        id=ascii_("/".join([f"nomina12:{b.parte}", *ruta, *campo]).replace(" y ", "-")),  # JUNTOS: SaldoAFavor-Ano
        documento="nomina12",
        seccion=" › ".join([PARTES[b.parte][3], *ruta, *campo]),
        tipo="campo" if b.campo else "nodo" if b.ruta else "sección",
        texto=b.texto(),
    )


def introduccion(soup) -> Fragmento:
    """Del h2 "Introducción." a la sección I (el índice es un párrafo que también empieza con "Introducción.")."""
    ini = next(h for h in soup.body.find_all("h2") if texto(h) == "Introducción.")
    fin = hijo(soup, PARTES["I"][0])
    cuerpo = []
    for el in ini.find_next_siblings():
        if el is fin:
            break
        cuerpo.append(texto(el))
    assert any(cuerpo), "no apareció la Introducción"
    seccion = f"{GUIA}, Introducción"
    return Fragmento("nomina12:intro", "nomina12", seccion, "sección", "\n".join([seccion, *filter(None, cuerpo)]))


def nota_13(soup) -> str:
    """La Nota 13 del Apéndice 1, literal: su título y su único párrafo."""
    titulo = hijo(soup, "Nota 13:")
    parrafo = titulo.find_next_sibling()
    assert "subsidio efectivamente entregado" in texto(parrafo), "la Nota 13 ya no es la del subsidio"
    return f"{texto(titulo)} {texto(parrafo)}"


def con_nota_13(fragmentos, nota) -> list[Fragmento]:
    """Los mismos fragmentos; los que hablan del subsidio efectivamente entregado terminan con la nota y
    con la del corpus que la aclara."""
    cola = f"\nDel Apéndice 1 de la guía: {nota}\n{DECRETO_2024}"
    return [replace(f, texto=f.texto + cola) if ENTREGADO.search(f.texto) else f for f in fragmentos]


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    fragmentos = [fragmento(b) for parte in PARTES for b in bloques(soup, parte)] + [introduccion(soup)]
    fragmentos = con_nota_13(fragmentos, nota_13(soup))
    ids = [f.id for f in fragmentos]
    assert len(ids) == len(set(ids)), "ids repetidos en la guía de Nómina 1.2"
    return fragmentos
