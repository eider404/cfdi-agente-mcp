import time

import pytest

from cfdi_mcp import catalogos, db
from cfdi_mcp.ingesta import CATALOGOS


def consultar(ruta_db, *args, **kwargs):
    return catalogos.consultar(db.conectar(ruta_db), *args, **kwargs)


@pytest.fixture(scope="module")
def leidos():
    return catalogos.leer(CATALOGOS)


def test_leer(leidos):
    nombres = [c.nombre for c, _ in leidos]
    assert nombres == catalogos.NOMBRES and len(nombres) == 25
    conteos = {c.nombre: len(e) for c, e in leidos}
    assert conteos["c_UsoCFDI"] == 24
    assert conteos["c_TasaOCuota"] == 19
    assert conteos["c_ClaveUnidad"] == 2418
    assert conteos["c_Moneda"] == 183
    assert (conteos["c_ClaveProdServ"], conteos["c_CodigoPostal"], conteos["c_Colonia"]) == (52513, 95749, 145366)
    uso = leidos[0][0]
    assert uso.version == 2 and uso.vigencia_inicio == "2022-01-01"
    fechas = {k for _, es in leidos for e in es for k in e.atributos if "fecha" in k or "vigencia" in k}
    assert fechas <= {"vigencia_inicio", "vigencia_fin"}, fechas


def test_normalizacion(leidos):
    por_nombre = {c.nombre: {e.clave: e for e in es} for c, es in leidos}
    g03 = por_nombre["c_UsoCFDI"]["G03"]
    assert g03.descripcion == "Gastos en general."
    assert g03.atributos["fisica"] == "Sí"
    assert "626" in g03.atributos["regimen_fiscal_receptor"]
    assert all(r == r.strip() for e in por_nombre["c_UsoCFDI"].values() for r in e.atributos["regimen_fiscal_receptor"])
    assert por_nombre["c_Impuesto"]["001"].atributos["retencion"] == "Sí"
    e48 = por_nombre["c_ClaveUnidad"]["E48"]
    assert e48.descripcion == "Unidad de servicio" and "detalle" in e48.atributos
    assert por_nombre["c_TipoFactor"]["Tasa"].descripcion is None
    tasas = por_nombre["c_TasaOCuota"]
    assert "0.160000" in tasas and "0.000000-0.160000" in tasas
    descripciones = [e.descripcion for c, es in leidos if c.nombre == "c_TasaOCuota" for e in es]
    assert "Traslado de IVA, tasa fija 0.160000" in descripciones
    ps = por_nombre["c_ClaveProdServ"]["84111506"]
    assert ps.descripcion == "Servicios de facturación" and ps.atributos["vigencia_inicio"] == "2022-01-01"
    cp = por_nombre["c_CodigoPostal"]["01000"]
    assert cp.descripcion is None and (cp.atributos["c_estado"], cp.atributos["c_municipio"]) == ("CMX", "010")
    assert all(isinstance(e.atributos.get("c_municipio", ""), str) for e in por_nombre["c_CodigoPostal"].values())
    assert por_nombre["c_Estado"]["CMX"].descripcion == "Ciudad de México"
    colonias = [e for c, es in leidos if c.nombre == "c_Colonia"
                for e in es if e.atributos["c_codigopostal"] == "01000"]
    assert [(e.clave, e.descripcion) for e in colonias] == [("0001", "San Ángel")]
    assert por_nombre["c_PatenteAduanal"]["3807"].atributos == {"vigencia_inicio": "2001-05-14"}
    ped = por_nombre["c_NumPedimentoAduana"]["2010-47-3807"]
    assert ped.descripcion is None and (ped.atributos["ejercicio"], ped.atributos["cantidad"]) == (2010, 999999)


def test_consultar_clave(ruta_db):
    r = consultar(ruta_db, "c_UsoCFDI", "G03")
    assert r.total == 1 and r.mensaje is None
    r = consultar(ruta_db, "c_usocfdi", "G03")
    assert r.catalogo == "c_UsoCFDI" and r.total == 1
    r = consultar(ruta_db, "c_UsoCFDI", "G99")
    assert r.entradas == [] and "no existe" in r.mensaje
    assert consultar(ruta_db, "c_UsoCFDI", "g03").total == 0


def test_catalogo_no_cargado(ruta_db):
    with pytest.raises(LookupError, match="c_UsoCFDI"):
        consultar(ruta_db, "c_TipoCadenaPago", "01")


def test_consultar_texto(ruta_db):
    assert "E48" in [e.clave for e in consultar(ruta_db, "c_ClaveUnidad", texto="servicio").entradas]
    assert "USD" in [e.clave for e in consultar(ruta_db, "c_Moneda", texto="dolar").entradas]
    r = consultar(ruta_db, "c_Moneda", texto="zzzz")
    assert r.total == 0 and r.mensaje


def test_texto_en_atributos(ruta_db):
    claves = [e.clave for e in consultar(ruta_db, "c_ClaveProdServ", texto="consultoría").entradas]
    assert "80101500" in claves and "70111704" in claves  # 70111704: "consultoría" solo en palabras_similares
    assert [e.descripcion for e in consultar(ruta_db, "c_Colonia", texto="01000").entradas] == ["San Ángel"]


def test_claves_repetidas(ruta_db):
    r = consultar(ruta_db, "c_Colonia", "0001")
    assert r.total == 1001 and len(r.entradas) == 50 and r.mensaje
    r = consultar(ruta_db, "c_Colonia", "0001", texto="01000")
    assert r.total == 1 and r.entradas[0].descripcion == "San Ángel"
    municipios = consultar(ruta_db, "c_Municipio", "010", texto="CMX").entradas
    assert [e.descripcion for e in municipios] == ["Álvaro Obregón"]
    assert consultar(ruta_db, "c_Localidad", "01").total == 32


def test_pedimento(ruta_db):
    for clave in ["10  47  3807  8003832", "104738078003832", "2010-47-3807"]:
        assert [e.clave for e in consultar(ruta_db, "c_NumPedimentoAduana", clave).entradas] == ["2010-47-3807"], clave
    r = consultar(ruta_db, "c_NumPedimentoAduana", "10  99  3807  8003832")  # no hay aduana 99
    assert r.total == 0 and "no existe" in r.mensaje


def test_grandes(ruta_db):
    """AC-4: la clave exacta va por el índice; cargar el catálogo en Python tardaba ~0.5 s."""
    con = db.conectar(ruta_db)
    inicio = time.perf_counter()
    cp = catalogos.consultar(con, "c_CodigoPostal", "01000")
    ps = catalogos.consultar(con, "c_ClaveProdServ", "84111506")
    assert time.perf_counter() - inicio < 0.1
    assert cp.total == 1 and cp.entradas[0].atributos["c_estado"] == "CMX"
    assert ps.total == 1 and ps.entradas[0].descripcion == "Servicios de facturación"


def test_tope(ruta_db):
    r = consultar(ruta_db, "c_ClaveUnidad")
    assert r.total == 2418 and len(r.entradas) == 50 and r.mensaje
    r = consultar(ruta_db, "c_UsoCFDI")
    assert len(r.entradas) == 24 and r.mensaje is None


def test_tasa_o_cuota(ruta_db):
    r = consultar(ruta_db, "c_TasaOCuota", "0.106667")
    assert r.total == 3 and all(e.atributos["rango_o_fijo"] == "Rango" for e in r.entradas)
    r = consultar(ruta_db, "c_TasaOCuota", "0.160000")
    assert r.total == 4 and "Traslado de IVA, tasa fija 0.160000" in [e.descripcion for e in r.entradas]
    assert consultar(ruta_db, "c_TasaOCuota", "0.16").total == 4
    assert consultar(ruta_db, "c_TasaOCuota", "0.080000").total == 5
    assert consultar(ruta_db, "c_TasaOCuota", "0.170000").total == 2
    assert consultar(ruta_db, "c_TasaOCuota", "0.000000-0.160000").total == 1
    assert consultar(ruta_db, "c_TasaOCuota", "abc").total == 0


def test_listar(ruta_db):
    cs = catalogos.listar(db.conectar(ruta_db))
    assert [c.nombre for c in cs] == catalogos.NOMBRES
    conteos = {c.nombre: c.entradas for c in cs}
    assert (conteos["c_ClaveProdServ"], conteos["c_CodigoPostal"], conteos["c_Colonia"]) == (52513, 95749, 145366)
    assert cs[0].nombre == "c_UsoCFDI" and cs[0].entradas == 24
    assert all(c.version and c.vigencia_inicio for c in cs)
