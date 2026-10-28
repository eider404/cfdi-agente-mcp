import pytest

from cfdi_mcp import catalogos, db
from cfdi_mcp.ingesta import CATALOGOS


def consultar(ruta_db, *args, **kwargs):
    return catalogos.consultar(db.conectar(ruta_db), *args, **kwargs)


def test_leer():
    leidos = catalogos.leer(CATALOGOS)
    nombres = [c.nombre for c, _ in leidos]
    assert nombres == catalogos.NOMBRES
    assert "c_ClaveProdServ" not in nombres and "c_CodigoPostal" not in nombres
    conteos = {c.nombre: len(e) for c, e in leidos}
    assert conteos["c_UsoCFDI"] == 24
    assert conteos["c_TasaOCuota"] == 19
    assert conteos["c_ClaveUnidad"] == 2418
    assert conteos["c_Moneda"] == 183
    uso = leidos[0][0]
    assert uso.version == 2 and uso.vigencia_inicio == "2022-01-01"
    assert not any(k.startswith("fecha_") for _, es in leidos for e in es for k in e.atributos)


def test_normalizacion():
    por_nombre = {c.nombre: {e.clave: e for e in es} for c, es in catalogos.leer(CATALOGOS)}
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
    descripciones = [e.descripcion for c, es in catalogos.leer(CATALOGOS) if c.nombre == "c_TasaOCuota" for e in es]
    assert "Traslado de IVA, tasa fija 0.160000" in descripciones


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
        consultar(ruta_db, "c_ClaveProdServ", "01010101")


def test_consultar_texto(ruta_db):
    assert "E48" in [e.clave for e in consultar(ruta_db, "c_ClaveUnidad", texto="servicio").entradas]
    assert "USD" in [e.clave for e in consultar(ruta_db, "c_Moneda", texto="dolar").entradas]
    r = consultar(ruta_db, "c_Moneda", texto="zzzz")
    assert r.total == 0 and r.mensaje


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
    assert len(cs) == 16
    assert cs[0].nombre == "c_UsoCFDI" and cs[0].entradas == 24
    assert all(c.version and c.vigencia_inicio for c in cs)
