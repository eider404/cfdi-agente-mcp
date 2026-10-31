"""Catálogos del SAT: docs/catalogos/*.json → tablas catalogos/entradas de cfdi.db, y su consulta."""
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# Los 25 de docs/catalogos/: los 12 indispensables del PRD y los 4 opcionales (T-2), y los grandes y de comercio
# (T-9). El JSON se llama como el nombre en minúsculas.
NOMBRES = [
    "c_UsoCFDI", "c_RegimenFiscal", "c_FormaPago", "c_MetodoPago", "c_TipoDeComprobante", "c_TipoRelacion",
    "c_ObjetoImp", "c_Impuesto", "c_TipoFactor", "c_TasaOCuota", "c_Exportacion", "c_Moneda",
    "c_Periodicidad", "c_Meses", "c_Pais", "c_ClaveUnidad",
    "c_ClaveProdServ", "c_CodigoPostal", "c_Colonia", "c_Estado", "c_Municipio", "c_Localidad",
    "c_Aduana", "c_PatenteAduanal", "c_NumPedimentoAduana",
]
# Claves que se repiten y se guardan tal cual (una consulta por clave devuelve todas sus filas): c_TasaOCuota
# (filas por impuesto), c_Colonia (única con su código postal), c_Municipio y c_Localidad (únicas con su estado).
REPETIDAS = {"c_TasaOCuota", "c_Colonia", "c_Municipio", "c_Localidad"}
TOPE = 50
VIGENCIA = {"fecha_inicio_de_vigencia": "vigencia_inicio", "fecha_de_inicio_de_vigencia": "vigencia_inicio",
            "fechainiciovigencia": "vigencia_inicio", "inicio_de_vigencia_de_la_patente": "vigencia_inicio",
            "fecha_fin_de_vigencia": "vigencia_fin", "fecha_de_fin_de_vigencia": "vigencia_fin",
            "fechafinvigencia": "vigencia_fin", "fin_de_vigencia_de_la_patente": "vigencia_fin"}
# El campo que hace de descripción cuando el catálogo no la trae en `descripcion` (c_ClaveUnidad trae ahí otra cosa).
DESCRIPCION = {"c_ClaveUnidad": "nombre", "c_Colonia": "nombre_del_asentamiento", "c_Estado": "nombre_del_estado"}
PEDIMENTO = re.compile(r"(\d{2})(\d{2})(\d{4})\d(\d{6})")  # AA, aduana, patente, último dígito del año, progresivo
TIPO = {("Sí", "No"): "Traslado", ("No", "Sí"): "Retención", ("Sí", "Sí"): "Traslado y retención"}


@dataclass
class Catalogo:
    nombre: str
    version: int
    revision: int
    publicacion: str | None
    vigencia_inicio: str | None
    vigencia_fin: str | None
    entradas: int


@dataclass
class Entrada:
    clave: str
    descripcion: str | None
    atributos: dict


@dataclass
class Consulta:
    catalogo: str
    total: int
    entradas: list[Entrada]
    mensaje: str | None = None


def tasa_o_cuota(a) -> Entrada:
    """c_TasaOCuota no trae clave: se usa el valor como va en el XML (0.160000) o el rango (0.000000-0.160000)."""
    factor = a["factor"].lower()
    if a["rango_o_fijo"] == "Fijo":
        clave = f"{a['valor_maximo']:.6f}"
        valor = f"{factor} fija {clave}"
    else:
        clave = f"{a['valor_minimo']:.6f}-{a['valor_maximo']:.6f}"
        valor = f"{factor} entre {a['valor_minimo']:.6f} y {a['valor_maximo']:.6f}"
    return Entrada(clave, f"{TIPO[a['traslado'], a['retencion']]} de {a['impuesto']}, {valor}", a)


def num_pedimento(a) -> Entrada:
    """c_NumPedimentoAduana no trae clave: se arma <ejercicio>-<aduana>-<patente> (2010-47-3807)."""
    a["ejercicio"], a["cantidad"] = int(a["ejercicio"]), int(a["cantidad"])  # Excel mezcla texto y número
    return Entrada(f"{a['ejercicio']}-{a['c_aduana']}-{a['patente']}", None, a)


def entrada(nombre, item) -> Entrada:
    a = {VIGENCIA.get(k, k): "Sí" if v == "Si" else v for k, v in item.items() if v is not None}
    if nombre == "c_TasaOCuota":
        return tasa_o_cuota(a)
    if nombre == "c_NumPedimentoAduana":
        return num_pedimento(a)
    if nombre == "c_UsoCFDI":
        # Excel guardó como número los que tienen un solo régimen (CN01 → 605).
        a["regimen_fiscal_receptor"] = [r.strip() for r in str(a["regimen_fiscal_receptor"]).split(",")]
    if nombre == "c_CodigoPostal" and "c_municipio" in a:
        a["c_municipio"] = str(a["c_municipio"]).zfill(3)  # Excel guardó 17 como número (123)
    if nombre in DESCRIPCION:
        if "descripcion" in a:
            a["detalle"] = a.pop("descripcion")
        a["descripcion"] = a.pop(DESCRIPCION[nombre], None)
    return Entrada(a.pop("clave"), a.pop("descripcion", None), a)


def leer(carpeta: Path) -> list[tuple[Catalogo, list[Entrada]]]:
    leidos = []
    for nombre in NOMBRES:
        datos = json.loads((carpeta / f"{nombre.lower()}.json").read_text(encoding="utf-8"))
        entradas = [entrada(nombre, item) for item in datos["items"]]
        claves = [e.clave for e in entradas]
        assert all(claves), f"{nombre}: entradas sin clave"
        assert nombre in REPETIDAS or len(claves) == len(set(claves)), f"{nombre}: claves repetidas"
        m = datos["meta"]
        leidos.append((Catalogo(nombre, m["version_catalogo"], m["revision_catalogo"],
                                m.get("fecha_publicacion_de_catalogo"), m.get("fecha_inicio_de_vigencia_del_catalogo"),
                                m.get("fecha_fin_de_vigencia_del_catalogo"), len(entradas)), entradas))
    return leidos


def busqueda(e: Entrada) -> str:
    """Lo que recorre `texto`: clave, descripción y valores de los atributos, sin acentos ni mayúsculas."""
    return sin_acentos(" ".join(str(v) for v in [e.clave, e.descripcion or "", *e.atributos.values()]))


def guardar(con, leidos):
    for c, entradas in leidos:
        con.execute("insert into catalogos values (?, ?, ?, ?, ?, ?)",
                    (c.nombre, c.version, c.revision, c.publicacion, c.vigencia_inicio, c.vigencia_fin))
        con.executemany("insert into entradas (catalogo, clave, descripcion, atributos, busqueda)"
                        " values (?, ?, ?, ?, ?)",
                        [(c.nombre, e.clave, e.descripcion, json.dumps(e.atributos, ensure_ascii=False), busqueda(e))
                         for e in entradas])
    con.commit()


def listar(con) -> list[Catalogo]:
    sql = """select c.nombre, version, revision, publicacion, vigencia_inicio, vigencia_fin, count(*)
             from catalogos c join entradas e on e.catalogo = c.nombre group by c.nombre order by c.rowid"""
    return [Catalogo(*fila) for fila in con.execute(sql)]


def sin_acentos(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def nombre_oficial(con, catalogo) -> str:
    fila = con.execute("select nombre from catalogos where lower(nombre) = lower(?)", (catalogo.strip(),)).fetchone()
    if fila is None:
        disponibles = ", ".join(r[0] for r in con.execute("select nombre from catalogos order by rowid"))
        raise LookupError(f"El catálogo {catalogo} no está cargado. Disponibles: {disponibles}.")
    return fila[0]


def coincide(e: Entrada, clave) -> bool:
    """c_TasaOCuota: una clave numérica coincide con las filas fijas de ese valor y los rangos que lo contienen."""
    try:
        v = float(clave)
    except ValueError:
        return e.clave == clave
    a = e.atributos
    if a["rango_o_fijo"] == "Fijo":
        return a["valor_maximo"] == v
    return a["valor_minimo"] <= v <= a["valor_maximo"]


def pedimento(clave):
    """Número de pedimento como va en el XML (10  47  3807  8003832, con o sin espacios) → (clave de
    c_NumPedimentoAduana, progresivo); None si la clave no tiene esa forma."""
    m = PEDIMENTO.fullmatch(re.sub(r"\s", "", clave))
    if m is None:
        return None
    aa, aduana, patente, progresivo = m.groups()
    return f"20{aa}-{aduana}-{patente}", int(progresivo)


def seleccionar(con, donde, args, limite=-1) -> list[Entrada]:
    sql = f"select clave, descripcion, atributos from entradas where {donde} order by rowid limit ?"
    return [Entrada(c, d, json.loads(a)) for c, d, a in con.execute(sql, [*args, limite])]


def consultar(con, catalogo, clave=None, texto=None) -> Consulta:
    nombre = nombre_oficial(con, catalogo)
    donde, args = "catalogo = ?", [nombre]  # `donde` solo lleva texto fijo; los valores van como parámetros
    if texto:
        donde += " and instr(busqueda, ?) > 0"
        args.append(sin_acentos(texto.strip()))
    if clave is not None and nombre == "c_TasaOCuota":  # 19 filas: su regla numérica va en Python
        entradas = [e for e in seleccionar(con, donde, args) if coincide(e, clave.strip())]
        total, entradas = len(entradas), entradas[:TOPE]
    else:
        if clave is not None:
            p = pedimento(clave) if nombre == "c_NumPedimentoAduana" else None
            donde += " and clave = ?"
            args.append(p[0] if p else clave.strip())
            if p:
                donde += " and json_extract(atributos, '$.cantidad') >= ?"
                args.append(p[1])
        total = con.execute(f"select count(*) from entradas where {donde}", args).fetchone()[0]
        entradas = seleccionar(con, donde, args, TOPE)
    mensaje = None
    if total == 0 and clave is not None:
        mensaje = f"La clave {clave} no existe en {nombre}."
    elif total == 0:
        mensaje = f"Ninguna entrada de {nombre} contiene «{texto}»."
    elif total > TOPE:
        mensaje = f"Se muestran {TOPE} de {total} entradas; usa clave o texto para acotar."
    return Consulta(nombre, total, entradas, mensaje)
