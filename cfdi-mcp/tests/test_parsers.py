import re
from collections import Counter

import pytest

from cfdi_mcp.ingesta import FUENTES
from cfdi_mcp.parsers import anexo20, apendices, faq, matriz, matrizpagos20, nomina12, pagos20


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


def test_nomina12():
    frs = {f.id: f for f in nomina12.parsear(FUENTES / "nomina12-guia-llenado.html")}
    assert Counter((i.split("/")[0], f.tipo) for i, f in frs.items()) == {
        ("nomina12:I", "sección"): 1, ("nomina12:I", "nodo"): 17, ("nomina12:I", "campo"): 42,
        ("nomina12:II", "sección"): 1, ("nomina12:II", "nodo"): 19, ("nomina12:II", "campo"): 76,
        ("nomina12:intro", "sección"): 1}
    assert all(re.fullmatch(r"[\x21-\x7e]+", i) for i in frs) and all(f.documento == "nomina12" for f in frs.values())
    assert all("tipo N" in f.texto for i, f in frs.items() if i != "nomina12:intro")
    assert "no debe existir" in frs["nomina12:I/Comprobante/FormaPago"].texto  # campo de una frase
    intro = frs["nomina12:intro"].texto
    assert "“605”" in intro and "…." not in intro and "estándar técnico" not in intro  # ni el índice ni la sección I
    assert "estándar técnico" in frs["nomina12:I"].texto  # los párrafos antes del primer nodo no se pierden
    todo = "\n".join(f.texto for f in frs.values())
    for fuera in ["Es un dato", "Nota 11:", "¿A partir de cuándo", "Se ajusta formato"]:  # Glosario y apéndices
        assert fuera not in todo, fuera


def test_nomina12_tablas_de_ejemplo():
    """Las filas de una tabla dentro de un campo se quedan en él, aunque parezcan un campo ("IP", "Cheque")."""
    frs = {f.id: f for f in nomina12.parsear(FUENTES / "nomina12-guia-llenado.html")}
    ultimos = {i.rsplit("/", 1)[-1] for i in frs}
    assert not ultimos & {"Cheque", "Efectivo", "IP", "IF", "IM", "O", "E", "Formadepago", "Fisica"}
    origen = frs["nomina12:II/Emisor/EntidadSNCF/OrigenRecurso"].texto
    assert "\nIP | Ingresos propios" in origen and "\nIM | Ingresos mixtos" in origen and "IPFundamento" in origen
    assert "\n605 | Sueldos" in frs["nomina12:I/Receptor/RegimenFiscalReceptor"].texto
    # el texto que el HTML partió a media frase vuelve a ser uno
    assert "mismas que deberán registrarse como datos" in frs["nomina12:II/OtrosPagos/OtroPago/TipoOtroPago"].texto


def test_nomina12_defectos_del_html():
    """Donde el HTML se aparta del PDF del SAT, el id y la sección llevan el nombre real del campo."""
    frs = {f.id: f for f in nomina12.parsear(FUENTES / "nomina12-guia-llenado.html")}
    # una sola fila en el HTML, "SaldoAFavorAño": la cita nombra los dos campos y el texto dice cuál es de cuál
    juntos = frs["nomina12:II/OtrosPagos/OtroPago/CompensacionSaldosAFavor/SaldoAFavor-Ano"]
    assert juntos.seccion.endswith(" › CompensacionSaldosAFavor › SaldoAFavor y Año")
    assert "SaldoAFavor= 600.00" in juntos.texto and "Año=2016" in juntos.texto
    assert "son dos campos, SaldoAFavor y Año" in juntos.texto and "SaldoAFavorAño" not in juntos.texto
    assert not any("Accumulable" in i + f.seccion for i, f in frs.items())
    ingreso = frs["nomina12:II/Percepciones/SeparacionIndemnizacion/IngresoAcumulable"].texto
    assert "IngresoAccumulable=40000.00" in ingreso and "se lee IngresoAcumulable" in ingreso  # la celda no se toca
    assert frs["nomina12:II/Deducciones/Deduccion/TipoDeduccion"].seccion.endswith(" › Deduccion › TipoDeduccion")
    assert frs["nomina12:II/Receptor/Antiguedad"].seccion.endswith(" › Antigüedad")
    assert "tarjeta corporativa" in frs["nomina12:II/OtrosPagos/OtroPago/TipoOtroPago"].texto  # nota al pie 2


def test_nomina12_catalogos():
    """No manda a consultar un catálogo que no está cargado, ni confunde la clave interna del patrón con una del SAT."""
    frs = {f.id: f for f in nomina12.parsear(FUENTES / "nomina12-guia-llenado.html")}
    assert "se consultan en ese catálogo" in frs["nomina12:I/Receptor/UsoCFDI"].texto
    assert "se consultan en ese catálogo" in frs["nomina12:II/Receptor/ClaveEntFed"].texto  # c_Estado
    for campo in ["Nomina/TipoNomina", "Emisor/EntidadSNCF/OrigenRecurso", "Deducciones/Deduccion/TipoDeduccion"]:
        assert "ese catálogo no está entre los que se pueden consultar" in frs[f"nomina12:II/{campo}"].texto
    assert "claves de c_OrigenRecurso " in frs["nomina12:II/Emisor/EntidadSNCF/OrigenRecurso"].texto
    assert "Nota del corpus" not in frs["nomina12:II/Percepciones/Percepcion/Clave"].texto


def test_granularidad_invalida():
    with pytest.raises(ValueError):
        anexo20.parsear(FUENTES / "anexo20-guia-llenado.html", "otra")


def test_determinismo():
    for parsear, archivo in [(anexo20.parsear, "anexo20-guia-llenado.html"),
                             (faq.parsear, "cfdv40-preguntas-frecuentes.html"),
                             (matriz.parsear, "cfdv40-matriz-errores.html"),
                             (apendices.parsear, "anexo20-guia-llenado.html"),
                             (pagos20.parsear, "pagos20-guia-llenado.html"),
                             (matrizpagos20.parsear, "pagos20-matriz-errores.html"),
                             (nomina12.parsear, "nomina12-guia-llenado.html")]:
        assert [f.id for f in parsear(FUENTES / archivo)] == [f.id for f in parsear(FUENTES / archivo)]


def test_errata():
    frs = anexo20.parsear(FUENTES / "anexo20-guia-llenado.html")
    con_nota = [f for f in frs if "Nota del corpus" in f.texto]
    assert [f.id for f in con_nota] == ["anexo20:I/Conceptos/Concepto/ValorUnitario"]  # id intacto
    lineas = con_nota[0].texto.splitlines()
    assert "“T” (Ingreso)" in lineas[1]  # el texto del SAT no cambia
    assert lineas[-1].startswith("Nota del corpus (no es texto del SAT): ") and "“I”" in lineas[-1]
