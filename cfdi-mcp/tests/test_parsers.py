import re
from collections import Counter

import pytest

from cfdi_mcp.ingesta import FUENTES
from cfdi_mcp.parsers import anexo20, apendices, faq, matriz, matrizpagos20, pagos20


def test_matriz():
    frs = matriz.parsear(FUENTES / "cfdv40-matriz-errores.html")
    ids = [f.id for f in frs]
    assert len(frs) == 129
    assert len(set(ids)) == 129
    assert {"matriz:CFDI40147", "matriz:CFDI140226", "matriz:CFDI40999"} <= set(ids)
    assert all(f.tipo == "error" for f in frs)
    assert "ObjetoImp" in next(f for f in frs if f.id == "matriz:CFDI140226").texto
    assert "CFDI40226" in next(f for f in frs if f.id == "matriz:CFDI140226").texto  # AC-4: el código sin el "1"
    assert sum("Código sin el “1”" in f.texto for f in frs) == 6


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


def test_apendices():
    frs = {f.id: f for f in apendices.parsear(FUENTES / "anexo20-guia-llenado.html")}
    assert list(frs) == [f"anexo20:{i}" for i in [
        "ap1", "ap2", "ap3", "ap5", "ap5/I", "ap5/II", "ap5/III", "ap5/IV", "ap5/IV/A", "ap5/IV/B",
        "ap6", "ap6/A/I", "ap6/A/II", "ap6/A/III", "ap6/B/I", "ap6/B/II"]]
    assert all(f.tipo == "apéndice" and f.documento == "anexo20" for f in frs.values())
    assert all(re.fullmatch(r"[\x21-\x7e]+", i) for i in frs)
    assert all(f.texto.split("\n", 1)[1].strip() for f in frs.values())
    s = frs["anexo20:ap6/A/I"].seccion  # el título de ap6/A (sin fragmento) queda en la ruta
    assert "Apéndice 6" in s and "A. Facturación aplicando anticipo" in s and s.endswith("anticipo recibido:")
    assert "Tipos de comprobantes:" in frs["anexo20:ap2"].texto  # h2 de ruido: no abre sección
    assert "pys.sat.gob.mx" in frs["anexo20:ap3"].texto
    assert "Ejemplo:" in frs["anexo20:ap6/B/II"].texto
    assert "Descuentos globales." in frs["anexo20:ap5/IV"].texto
    todo = "\n".join(f.texto for f in frs.values())
    assert "¿Se deberá cancelar el CFDI" not in todo and "Caso de Uso" not in todo  # nada del 7 ni del 8–11


def test_pagos20():
    frs = {f.id: f for f in pagos20.parsear(FUENTES / "pagos20-guia-llenado.html")}
    assert Counter((i.split("/")[0], f.tipo) for i, f in frs.items()) == {
        ("pagos20:I", "nodo"): 17, ("pagos20:I", "campo"): 42, ("pagos20:II", "nodo"): 14,
        ("pagos20:II", "campo"): 54, ("pagos20:intro", "sección"): 1}
    assert all(re.fullmatch(r"[\x21-\x7e]+", i) for i in frs) and all(f.documento == "pagos20" for f in frs.values())
    # AC-1: los nodos repetidos no comparten id y cada texto dice que es Pagos 2.0, tipo P
    assert {"pagos20:I/Impuestos", "pagos20:I/Conceptos/Concepto/Impuestos", "pagos20:II/Pagos",
            "pagos20:II/Pagos/Version", "pagos20:II/Totales/TotalTrasladosBaseIVA16",
            "pagos20:II/Pago/DoctoRelacionado/ImpuestosDR/TrasladosDR/TrasladoDR/BaseDR",
            "pagos20:II/Pago/DoctoRelacionado/ImpuestosDR/RetencionesDR/RetencionDR/BaseDR",
            "pagos20:I/Conceptos/Concepto/Descripcion"} <= set(frs)
    assert all("Pagos 2.0" in f.texto and "tipo P" in f.texto for i, f in frs.items() if i != "pagos20:intro")
    moneda = frs["pagos20:I/Comprobante/Moneda"]
    assert "XXX" in moneda.texto
    assert moneda.seccion == "Guía de llenado Pagos 2.0, I. Comprobante tipo P › Comprobante › Moneda"
    assert "no debe existir" in frs["pagos20:I/Comprobante/FormaPago"].texto  # campo de una frase
    assert "no debe existir" in frs["pagos20:I/Impuestos"].texto
    assert "c_TipoCadenaPago" in frs["pagos20:II/Pago/TipoCadPago"].texto
    intro = frs["pagos20:intro"].texto
    assert intro.startswith("Guía de llenado Pagos 2.0, Introducción\n")
    assert "quinto día natural" in intro and "criterios de asignación" in intro
    assert "……" not in intro and "Estándar del Comprobante Fiscal" not in intro  # ni el índice ni la sección I
    todo = "\n".join(f.texto for f in frs.values())
    for fuera in ["Atributo o campo: Es un dato", "Nota 5: Un principio general", "Cuando haya compensación de pagos",
                  "Caso de Uso"]:  # AC-2: nada del Glosario ni de los apéndices
        assert fuera not in todo, fuera


def test_matrizpagos20():
    frs = matrizpagos20.parsear(FUENTES / "pagos20-matriz-errores.html")
    ids = [f.id for f in frs]
    assert len(frs) == 103 and len(set(ids)) == 103
    assert ids[0] == "matrizpagos20:CRP20101" and ids[-1] == "matrizpagos20:CRP20999"
    assert all(re.fullmatch(r"matrizpagos20:CRP2\d{4}", i) for i in ids)
    assert all(f.tipo == "error" and f.documento == "matrizpagos20" for f in frs)
    assert "comprobante base CFDI 4.0" in frs[0].texto and "Complemento para recepción de Pagos 2.0" in frs[-1].texto


def test_granularidad_invalida():
    with pytest.raises(ValueError):
        anexo20.parsear(FUENTES / "anexo20-guia-llenado.html", "otra")


def test_determinismo():
    for parsear, archivo in [(anexo20.parsear, "anexo20-guia-llenado.html"),
                             (faq.parsear, "cfdv40-preguntas-frecuentes.html"),
                             (matriz.parsear, "cfdv40-matriz-errores.html"),
                             (apendices.parsear, "anexo20-guia-llenado.html"),
                             (pagos20.parsear, "pagos20-guia-llenado.html"),
                             (matrizpagos20.parsear, "pagos20-matriz-errores.html")]:
        assert [f.id for f in parsear(FUENTES / archivo)] == [f.id for f in parsear(FUENTES / archivo)]


def test_errata():
    frs = anexo20.parsear(FUENTES / "anexo20-guia-llenado.html")
    con_nota = [f for f in frs if "Nota del corpus" in f.texto]
    assert [f.id for f in con_nota] == ["anexo20:I/Conceptos/Concepto/ValorUnitario"]  # id intacto
    lineas = con_nota[0].texto.splitlines()
    assert "“T” (Ingreso)" in lineas[1]  # el texto del SAT no cambia
    assert lineas[-1].startswith("Nota del corpus (no es texto del SAT): ") and "“I”" in lineas[-1]
