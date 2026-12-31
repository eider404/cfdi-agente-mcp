"""Guía de llenado de Nómina 1.2, apéndices 1 (un fragmento por nota), 3 (uno por pregunta) y 6 (uno por régimen y
tipo: percepciones, deducciones, otros pagos y atributos)."""
import re
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup

from cfdi_mcp.fragmento import Fragmento
from cfdi_mcp.parsers.anexo20 import texto
from cfdi_mcp.parsers.nomina12 import DECRETO_2024, GUIA, con_nota_13, mal_escritos, nota_13
from cfdi_mcp.parsers.pagos20 import hijo

# Los otros cinco quedan fuera a propósito:
# - Apéndice 2: solo enlaces a los catálogos del Portal del SAT (y el HTML ni lo trae).
# - Apéndice 4: un ejemplo largo, el reporte de viáticos.
# - Apéndice 5: derogado por el SAT ("Se deroga"); solo queda su título.
# - Apéndice 7: el ajuste del subsidio para el empleo con el decreto de 2013, el que limita la Nota 13.
# - Apéndice 8: un ejemplo con cálculos, la diferencia de ISR del cálculo anual.
AP1 = "Apéndice 1 Notas Generales"
AP3 = "Apéndice 3 Preguntas y respuestas sobre el Complemento de nómina versión 1.2"
AP6 = "Apéndice 6 Matriz de percepciones y deducciones para el pre llenado de la declaración anual de nómina"
NOTAS, PREGUNTAS = 13, 25  # las del PDF (docs/originales/nomina12-guia-llenado.pdf, páginas 82 a 84 y 86 a 95)
NOTA = re.compile(r"Nota (\d+):")
PREGUNTA = re.compile(r"(\d+)\. (.*)")
ROMANOS = ["I", "II", "III"]


def entre(soup, inicio, fin):
    """Los hijos de <body> con texto entre dos encabezados."""
    fin = hijo(soup, fin)
    for el in hijo(soup, inicio).find_next_siblings():
        if el is fin:
            return
        if texto(el):
            yield el


def renglones(el) -> list[str]:
    """El texto de un elemento. Una lista lleva uno por punto, con el número que get_text pierde."""
    if el.name not in ("ol", "ul"):
        return [texto(el)]
    puntos = [texto(li) for li in el.find_all("li", recursive=False)]
    if el.name == "ul":
        return [f"• {p}" for p in puntos]
    inicio = int(el.get("start", 1))
    return [f"{ROMANOS[n - 1] if el.get('type') == 'I' else n}. {p}" for n, p in enumerate(puntos, inicio)]


def notas(soup) -> list[Fragmento]:
    encontradas = []  # (número, renglones)
    for el in entre(soup, AP1, AP3):
        if m := NOTA.match(texto(el)):
            encontradas.append((int(m[1]), []))
        encontradas[-1][1].extend(renglones(el))
    assert [n for n, _ in encontradas] == list(range(1, NOTAS + 1)), f"no son las notas 1 a {NOTAS} del Apéndice 1"
    encontradas[-1][1].append(DECRETO_2024)  # la 13
    return [Fragmento(f"nomina12:ap1/{n}", "nomina12", f"{GUIA}, {AP1} › Nota {n}", "apéndice",
                      "\n".join([f"{GUIA}, {AP1}", *cuerpo]))
            for n, cuerpo in encontradas]


def abre_pregunta(el):
    """(número, pregunta) si el elemento es el título de una pregunta. Unas llevan el número en su texto; las demás lo
    perdieron y solo queda en <ol start="N" type="1">. Las otras listas son pasos de una respuesta."""
    if el.name == "h2" and (m := PREGUNTA.match(texto(el))):
        return int(m[1]), m[2]
    if el.name == "ol" and el.get("type") == "1" and el.get("start"):
        assert len(el.find_all("li", recursive=False)) == 1, f"una lista junta varias preguntas: {texto(el)[:60]}"
        return int(el["start"]), texto(el)
    return None


def preguntas(soup) -> list[Fragmento]:
    encontradas = []  # [número, pregunta, renglones de la respuesta]
    for el in entre(soup, AP3, "Apéndice 4 "):
        if titulo := abre_pregunta(el):
            encontradas.append([*titulo, []])
        else:
            encontradas[-1][2].extend(renglones(el))
    assert [n for n, _, _ in encontradas] == list(range(1, PREGUNTAS + 1)), (
        f"no son las preguntas 1 a {PREGUNTAS} del Apéndice 3")
    for n, pregunta, respuesta in encontradas:
        assert "¿" in pregunta and respuesta, f"la pregunta {n} del Apéndice 3 está incompleta"
        assert not any("¿" in r for r in respuesta), f"la respuesta {n} del Apéndice 3 trae otra pregunta"
    return [Fragmento(f"nomina12:ap3/{n}", "nomina12", f"{GUIA}, {AP3} › Pregunta {n}", "pregunta",
                      "\n".join([f"{GUIA}, {AP3}", f"Pregunta {n}. {pregunta}", *respuesta]))
            for n, pregunta, respuesta in encontradas]


# El régimen se cita por su nombre, sin su clave: la respuesta copia la `seccion`, y ahí el validador de cfdi-agente la
# tomaría por una clave más (y la guía escribe 002 donde la clave es 02). El encabezado literal va en el texto.
SUELDOS = "Régimen de sueldos"
JUBILADOS = "Régimen de jubilados y pensionados"
ASIMILADOS = "Régimen de asimilados a salarios"
SEPARACION = "Régimen de indemnización o separación"
# Los encabezados del Apéndice 6, en su orden: (id, régimen para citar, lo que tiene que decir el encabezado)
MATRIZ = [
    ("sueldos", SUELDOS, "“002-Sueldos” -Percepciones y Deducciones"),
    ("sueldos", SUELDOS, "“002-Sueldos” -Otros y Atributos"),
    ("jubilados-una-exhibicion", f"{JUBILADOS}, jubilación en una sola exhibición",
     "Jubilación en una sola exhibición"),
    ("jubilados-parcialidades", f"{JUBILADOS}, jubilación en parcialidades", "Jubilación en parcialidades"),
    ("jubilados", JUBILADOS, "“012- Jubilados o Pensionados” -Otros y Atributos"),
    ("asimilados", ASIMILADOS, "“11-Asimilados otros”- Percepciones y Deducciones"),
    ("asimilados", ASIMILADOS, "“11-Asimilados otros” -Otros y atributos"),
    ("separacion", SEPARACION, "“13- Indemnización o Separación”-Percepciones y Deducciones"),
    ("separacion", SEPARACION, "“13- Indemnización o Separación” -Otros y atributos"),
]
# Inicio del título de cada bloque de columnas → (id, nombre para citar, catálogo de sus claves)
TIPOS = {
    "percepciones": ("percepciones", "Percepciones", "c_TipoPercepcion"),
    "deducciones": ("deducciones", "Deducciones", "c_TipoDeduccion"),
    "provenientes del catálogo": ("otros-pagos", "Otros pagos", "c_TipoOtroPago"),
    "provenientes de atributos": ("atributos", "Atributos", None),
}
CLAVE = re.compile(r"\d{3}")
ATRIBUTO = re.compile(r"[A-Z][A-Za-zñ]+")
CORTADA = re.compile(r" (y|de|el|una)$")
TRES_DIGITOS = ("la guía escribe aquí ese régimen con tres dígitos; en el campo TipoRegimen sus claves son de dos, como "
                "02, 03 y 04.")


@dataclass
class Matriz:
    regimen: str  # para el id
    cita: str
    tipo: tuple  # un valor de TIPOS
    encabezado: str
    columnas: str = ""  # la fila de títulos
    filas: list[list[str]] = field(default_factory=list)
    cierre: list[str] = field(default_factory=list)

    def fragmento(self) -> Fragmento:
        id_, nombre, catalogo = self.tipo
        cabecera = f"{GUIA}, {AP6} · {self.cita} · {nombre}"
        if catalogo:  # así sabe `ligada` (cfdi-agente) de qué catálogo son las claves de la tabla
            cabecera += f" · Catálogo {catalogo}"
        lineas = [cabecera, self.encabezado, self.columnas, *(" | ".join(filter(None, f)) for f in self.filas),
                  *self.cierre]
        notas = [TRES_DIGITOS] if re.search(r"“0\d\d-", self.encabezado) else []
        if cortadas := [f[0] for f in self.filas if any(CORTADA.search(c) for c in f)]:
            notas.append(f"el texto de {', '.join(cortadas)} sale cortado así también en el PDF de la guía.")
        lineas += [f"Nota del corpus (no es texto del SAT): {n}" for n in notas]
        return Fragmento(f"nomina12:ap6/{self.regimen}/{id_}", "nomina12", f"{GUIA}, {AP6} › {self.cita} › {nombre}",
                         "apéndice", "\n".join(lineas + mal_escritos(lineas)))


def cuadricula(tabla) -> list[list[str]]:
    """Las filas de la tabla con una celda por columna: una celda combinada deja su texto en la primera que ocupa."""
    ocupadas, resultado = {}, []  # columna → filas que le quedan a una celda combinada
    for tr in tabla.find_all("tr"):
        fila, celdas = [], iter(tr.find_all(["td", "th"], recursive=False))
        while True:
            if ocupadas.get(len(fila)):
                ocupadas[len(fila)] -= 1
                fila.append("")
                continue
            if (c := next(celdas, None)) is None:
                break
            for i in range(int(c.get("colspan", 1))):
                ocupadas[len(fila)] = int(c.get("rowspan", 1)) - 1
                fila.append("" if i else texto(c))
        resultado.append(fila)
    assert len({len(f) for f in resultado}) == 1, "una tabla del Apéndice 6 no es rectangular"
    return resultado


def tipo_de(titulo):
    return next((t for inicio, t in TIPOS.items() if titulo.lower().startswith(inicio)), None)


def partes(tabla, titulo) -> list[tuple]:
    """(tipo, columnas, filas) de cada tabla que el HTML puso lado a lado: percepciones con deducciones, u otros pagos
    con atributos. La primera fila dice en qué columna empieza cada una; si no trae títulos, vale el párrafo anterior."""
    filas = cuadricula(tabla)
    inicios = {i: t for i, c in enumerate(filas[0]) if (t := tipo_de(c))}
    if inicios:
        filas = filas[1:]
    else:
        inicios = {0: tipo_de(titulo)}
        assert inicios[0], f"una tabla del Apéndice 6 no dice de qué es: {filas[0]}"
    cortes = [*inicios, len(filas[0])]
    assert cortes[0] == 0, f"hay columnas sin título en el Apéndice 6: {filas[0]}"
    resultado = []
    for (a, tipo), b in zip(inicios.items(), cortes[1:], strict=True):
        columnas, *resto = [f[a:b] for f in filas]
        assert columnas[0].startswith("Tipo" if tipo[2] else "Atributo"), f"títulos inesperados: {columnas}"
        resto = [f for f in resto if any(f)]
        for f in resto:
            assert (CLAVE if tipo[2] else ATRIBUTO).fullmatch(f[0]) and f[1], f"fila inesperada en {tipo[1]}: {f}"
        resultado.append((tipo, " | ".join(columnas), resto))
    return resultado


def matrices(soup) -> list[Fragmento]:
    """Un fragmento por régimen y tipo, después de uno con la entrada del apéndice."""
    entrada, encontradas = [], []
    pendientes = iter(MATRIZ)
    regimen = cita = encabezado = titulo = ""
    for el in entre(soup, AP6, "Apéndice 7 "):
        t = texto(el)
        if t.startswith("Para el TipoRegimen"):
            regimen, cita, marca = next(pendientes)
            assert marca in t, f"se esperaba el encabezado {marca}, llegó {t}"
            encabezado, titulo = t, ""
        elif not encabezado:
            entrada.append(t)
        elif el.name == "table":
            for tipo, columnas, filas in partes(el, titulo):
                m = next((m for m in encontradas if (m.regimen, m.tipo) == (regimen, tipo)), None)
                if m is None:  # si ya está, esta tabla es su continuación en otra página
                    m = Matriz(regimen, cita, tipo, encabezado, columnas)
                    encontradas.append(m)
                m.filas += filas
        elif tipo_de(t):
            titulo = t
        else:  # de los dos párrafos que cierran un régimen, el primero vale para todos sus tipos; el otro, deducciones
            assert t.startswith(("Se especifica que las claves", "Por lo anterior, se indica que dentro del catálogo de "
                                 "deducciones")), f"texto inesperado en el Apéndice 6: {t[:60]}"
            for m in encontradas:
                if m.regimen.split("-")[0] == regimen and (t.startswith("Se especifica") or m.tipo[0] == "deducciones"):
                    m.cierre.append(t)
    assert next(pendientes, None) is None, "faltan regímenes en el Apéndice 6"
    for m in encontradas:
        claves = [f[0] for f in m.filas]
        assert claves and len(claves) == len(set(claves)), f"claves vacías o repetidas en {m.regimen}, {m.tipo[1]}"
    return [Fragmento("nomina12:ap6", "nomina12", f"{GUIA}, {AP6}", "apéndice",
                      "\n".join([f"{GUIA}, {AP6}", *entrada])),
            *(m.fragmento() for m in encontradas)]


def parsear(ruta: Path) -> list[Fragmento]:
    soup = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    fragmentos = notas(soup) + con_nota_13(preguntas(soup) + matrices(soup), nota_13(soup))
    ids = [f.id for f in fragmentos]
    assert len(ids) == len(set(ids)), "ids repetidos en los apéndices de la guía de Nómina 1.2"
    return fragmentos
