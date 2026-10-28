"""Catálogos del SAT: docs/catalogos/*.json → tablas catalogos/entradas de cfdi.db, y su consulta."""
import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# Los 12 indispensables del PRD y los 4 opcionales. El JSON se llama como el nombre en minúsculas.
NOMBRES = [
    "c_UsoCFDI", "c_RegimenFiscal", "c_FormaPago", "c_MetodoPago", "c_TipoDeComprobante", "c_TipoRelacion",
    "c_ObjetoImp", "c_Impuesto", "c_TipoFactor", "c_TasaOCuota", "c_Exportacion", "c_Moneda",
    "c_Periodicidad", "c_Meses", "c_Pais", "c_ClaveUnidad",
]
TOPE = 50
VIGENCIA = {"fecha_inicio_de_vigencia": "vigencia_inicio", "fecha_de_inicio_de_vigencia": "vigencia_inicio",
            "fecha_fin_de_vigencia": "vigencia_fin", "fecha_de_fin_de_vigencia": "vigencia_fin"}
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


def entrada(nombre, item) -> Entrada:
    a = {VIGENCIA.get(k, k): "Sí" if v == "Si" else v for k, v in item.items() if v is not None}
    if nombre == "c_TasaOCuota":
        return tasa_o_cuota(a)
    if nombre == "c_UsoCFDI":
        # Excel guardó como número los que tienen un solo régimen (CN01 → 605).
        a["regimen_fiscal_receptor"] = [r.strip() for r in str(a["regimen_fiscal_receptor"]).split(",")]
    if nombre == "c_ClaveUnidad":
        if "descripcion" in a:
            a["detalle"] = a.pop("descripcion")
        a["descripcion"] = a.pop("nombre")
    return Entrada(a.pop("clave"), a.pop("descripcion", None), a)


def leer(carpeta: Path) -> list[tuple[Catalogo, list[Entrada]]]:
    leidos = []
    for nombre in NOMBRES:
        datos = json.loads((carpeta / f"{nombre.lower()}.json").read_text(encoding="utf-8"))
        entradas = [entrada(nombre, item) for item in datos["items"]]
        claves = [e.clave for e in entradas]
        assert all(claves), f"{nombre}: entradas sin clave"
        assert nombre == "c_TasaOCuota" or len(claves) == len(set(claves)), f"{nombre}: claves repetidas"
        m = datos["meta"]
        leidos.append((Catalogo(nombre, m["version_catalogo"], m["revision_catalogo"],
                                m.get("fecha_publicacion_de_catalogo"), m.get("fecha_inicio_de_vigencia_del_catalogo"),
                                m.get("fecha_fin_de_vigencia_del_catalogo"), len(entradas)), entradas))
    return leidos


def guardar(con, leidos):
    for c, entradas in leidos:
        con.execute("insert into catalogos values (?, ?, ?, ?, ?, ?)",
                    (c.nombre, c.version, c.revision, c.publicacion, c.vigencia_inicio, c.vigencia_fin))
        con.executemany("insert into entradas (catalogo, clave, descripcion, atributos) values (?, ?, ?, ?)",
                        [(c.nombre, e.clave, e.descripcion, json.dumps(e.atributos, ensure_ascii=False))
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


def coincide(nombre, e: Entrada, clave) -> bool:
    if nombre == "c_TasaOCuota":
        try:
            v = float(clave)
        except ValueError:
            return e.clave == clave
        a = e.atributos
        if a["rango_o_fijo"] == "Fijo":
            return a["valor_maximo"] == v
        return a["valor_minimo"] <= v <= a["valor_maximo"]
    return e.clave == clave


def consultar(con, catalogo, clave=None, texto=None) -> Consulta:
    nombre = nombre_oficial(con, catalogo)
    sql = "select clave, descripcion, atributos from entradas where catalogo = ? order by rowid"
    entradas = [Entrada(c, d, json.loads(a)) for c, d, a in con.execute(sql, (nombre,))]
    if clave is not None:
        entradas = [e for e in entradas if coincide(nombre, e, clave.strip())]
    if texto:
        t = sin_acentos(texto.strip())
        entradas = [e for e in entradas if t in sin_acentos(f"{e.clave} {e.descripcion or ''}")]
    total = len(entradas)
    mensaje = None
    if total == 0 and clave is not None:
        mensaje = f"La clave {clave} no existe en {nombre}."
    elif total == 0:
        mensaje = f"Ninguna entrada de {nombre} contiene «{texto}»."
    elif total > TOPE:
        mensaje = f"Se muestran {TOPE} de {total} entradas; usa clave o texto para acotar."
    return Consulta(nombre, total, entradas[:TOPE], mensaje)
