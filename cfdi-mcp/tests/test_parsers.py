import re

import pytest

from cfdi_mcp.ingesta import FUENTES
from cfdi_mcp.parsers import anexo20, faq, matriz


def test_matriz():
    frs = matriz.parsear(FUENTES / "cfdv40-matriz-errores.html")
    ids = [f.id for f in frs]
    assert len(frs) == 129
    assert len(set(ids)) == 129
    assert {"matriz:CFDI40147", "matriz:CFDI140226", "matriz:CFDI40999"} <= set(ids)
    assert all(f.tipo == "error" for f in frs)
    assert "ObjetoImp" in next(f for f in frs if f.id == "matriz:CFDI140226").texto


def test_faq():
    frs = {f.id: f for f in faq.parsear(FUENTES / "cfdv40-preguntas-frecuentes.html")}
    assert list(frs) == [f"faq:{n}" for n in range(1, 43)]
    titulo30 = frs["faq:30"].texto.splitlines()[0]
    assert "devolución, descuento o bonificación" in titulo30 and "ingresos correspondiente" in titulo30
    assert "84121500" in frs["faq:27"].texto and "E48" in frs["faq:27"].texto
    assert "Ejemplo:" in frs["faq:37"].texto
    assert all(f.texto.split("\n", 1)[1].strip() for f in frs.values())


def test_anexo20_campo():
    frs = {f.id: f for f in anexo20.parsear(FUENTES / "anexo20-guia-llenado.html")}
    tipos = [f.tipo for f in frs.values()]
    assert len(frs) == 101 and tipos.count("nodo") == 26 and tipos.count("campo") == 75
    assert all(re.fullmatch(r"[\x21-\x7e]+", i) for i in frs)
    for i in ["Receptor/UsoCFDI", "Comprobante/FormaPago", "Conceptos/Concepto/Impuestos/Traslados/Traslado/Base",
              "Impuestos/Traslados/Traslado/Base", "Conceptos/Concepto/Parte/InformacionAduanera",
              "Conceptos/Concepto/Descripcion", "Conceptos/Concepto/ACuentaTerceros/NombreACuentaTerceros"]:
        assert f"anexo20:I/{i}" in frs
    uso = frs["anexo20:I/Receptor/UsoCFDI"].texto
    assert "D01" in uso and "c_UsoCFDI" in uso


def test_anexo20_nodo():
    campo = anexo20.parsear(FUENTES / "anexo20-guia-llenado.html")
    frs = {f.id: f for f in anexo20.parsear(FUENTES / "anexo20-guia-llenado.html", "nodo")}
    assert len(frs) == 26
    assert list(frs) == [f.id for f in campo if f.tipo == "nodo"]
    assert "[#UsoCFDI]" in frs["anexo20:I/Receptor"].texto


def test_granularidad_invalida():
    with pytest.raises(ValueError):
        anexo20.parsear(FUENTES / "anexo20-guia-llenado.html", "otra")


def test_determinismo():
    for parsear, archivo in [(anexo20.parsear, "anexo20-guia-llenado.html"),
                             (faq.parsear, "cfdv40-preguntas-frecuentes.html"),
                             (matriz.parsear, "cfdv40-matriz-errores.html")]:
        assert [f.id for f in parsear(FUENTES / archivo)] == [f.id for f in parsear(FUENTES / archivo)]
