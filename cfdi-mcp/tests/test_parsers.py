import re
from collections import Counter

import pytest

from cfdi_mcp.ingesta import FUENTES
from cfdi_mcp.parsers import anexo20, apendices, faq, matriz, matrizpagos20, nomina12, nomina12_apendices, pagos20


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
    for fuera in ["Es un dato", "Nota 11:", "¿A partir de cuándo", "Se ajusta formato"]:  # Glosario; los apéndices, aparte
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


def apendices_nomina():
    return {f.id: f for f in nomina12_apendices.parsear(FUENTES / "nomina12-guia-llenado.html")}


def test_nomina12_ap1():
    """Las 13 notas del PDF (páginas 82 a 84), una por fragmento."""
    frs = {i: f for i, f in apendices_nomina().items() if i.startswith("nomina12:ap1/")}
    assert list(frs) == [f"nomina12:ap1/{n}" for n in range(1, 14)]
    for n, f in enumerate(frs.values(), 1):
        assert re.findall(r"^Nota (\d+):", f.texto, re.MULTILINE) == [str(n)]
        assert f.seccion.endswith(f" › Nota {n}") and f.tipo == "apéndice"
    assert "\nI. Cancelando el CFDI" in frs["nomina12:ap1/3"].texto  # la lista conserva su numeración
    assert "\nII. Reflejando como deducción" in frs["nomina12:ap1/3"].texto
    assert "préstamos que no son anticipos" in frs["nomina12:ap1/11"].texto  # segundo párrafo
    assert frs["nomina12:ap1/13"].texto.splitlines()[-2].endswith("Federación el 11 de diciembre de 2013.")


# Cómo empieza cada pregunta en el PDF (páginas 86 a 95)
PREGUNTAS_AP3 = [
    "¿A partir de cuándo", "En la emisión del CFDI de nómina", "En los casos donde el trabajador está de incapacidad",
    "¿En el CFDI de nómina versión 1.2 se podrán", "¿Los campos condicionales", "¿Cómo se reflejan",
    "¿Cómo se registran en el CFDI de nómina versión 1.2 los préstamos", "Si la clave de percepción asignada",
    "¿Los nodos “HorasExtra”", "¿A qué se refiere el campo “Importe monetario”", "Si el número de cuenta",
    "Se cuenta con algunos empleados", "Soy patrón y", "Soy una institución pública", "Para emitir el CFDI de nómina",
    "En un mismo periodo de pago", "¿Cómo se deben reportar en el CFDI de nómina el reintegro",
    "¿Qué debo registrar en el campo LugarExpedicion", "Si genero un comprobante de nómina de un trabajador asimilado",
    "Si soy un contribuyente que prestó servicios", "Para el caso del fondo de ahorro",
    "¿En qué momento y cómo se deberán reportar los gastos médicos", "En el caso de la deducción por pago de prima",
    "Cuando se deba emitir un CFDI que sustituye", "¿Qué clave de uso del CFDI",
]


def test_nomina12_ap3():
    """Las 25 preguntas del PDF, cada una con su respuesta: el HTML le quitó el número a varias."""
    frs = {i: f for i, f in apendices_nomina().items() if i.startswith("nomina12:ap3/")}
    assert list(frs) == [f"nomina12:ap3/{n}" for n in range(1, 26)] and len(PREGUNTAS_AP3) == 25
    for n, (f, inicio) in enumerate(zip(frs.values(), PREGUNTAS_AP3, strict=True), 1):
        _, pregunta, *respuesta = f.texto.splitlines()
        assert pregunta.startswith(f"Pregunta {n}. {inicio}"), pregunta
        assert respuesta and not any("¿" in r for r in respuesta), n  # ni vacía ni con otra pregunta dentro
        assert f.tipo == "pregunta" and f.seccion.endswith(f" › Pregunta {n}")
    pasos = frs["nomina12:ap3/24"].texto  # los pasos son una lista: no abren otra pregunta y no pierden el número
    assert "\n1. Se debe emitir" in pasos and "\n2. Al registrar" in pasos and "\n3. Al enviar" in pasos
    assert pasos.endswith("Código Fiscal de la Federación.")
    assert "\nII. Reflejando como deducción" in frs["nomina12:ap3/6"].texto
    assert "depósito al fondo" in frs["nomina12:ap3/21"].texto and "por intereses" in frs["nomina12:ap3/21"].texto


def claves(*rangos):
    return [f"{n:03}" for r in rangos for n in (range(r[0], r[1] + 1) if isinstance(r, tuple) else [r])]


# Copiadas del PDF (páginas 100 a 106): régimen/tipo → claves o atributos
AP6 = {
    "sueldos/percepciones": claves((1, 6), (9, 15), (19, 21), 24, (26, 38), (47, 50), (54, 56)),
    "sueldos/deducciones": claves(2, 6, 12, 13, 20, (24, 43), 48, (51, 64), 71, (74, 78), 80, (82, 97), (99, 101),
                                  (107, 113)),
    "sueldos/otros-pagos": claves(1, 2, (4, 8)),
    "sueldos/atributos": ["TotalSueldos", "SubsidioCausado"],
    "jubilados-una-exhibicion/percepciones": claves(39, 53),
    "jubilados-una-exhibicion/deducciones": claves(2, 65, 66, 101, 105, 106),
    "jubilados-parcialidades/percepciones": claves(44, 51, 52),
    "jubilados-parcialidades/deducciones": claves(2, 69, 70, (101, 104)),
    "jubilados/otros-pagos": claves(1, 4, 5),
    "jubilados/atributos": ["TotalUnaExhibicion", "IngresoAccumulable", "IngresoNoAccumulable", "TotalParcialidad"],
    "asimilados/percepciones": claves(45, 46),
    "asimilados/deducciones": claves(2, 73, 98, 101),
    "asimilados/otros-pagos": claves(1, 4, 5),
    "asimilados/atributos": ["TotalSueldos"],
    "separacion/percepciones": claves(22, 23, 25),
    "separacion/deducciones": claves(2, (44, 47), 49, 50, 67, 101),
    "separacion/otros-pagos": claves(1, 4, 5),
    "separacion/atributos": ["TotalSeparacionIndemnizacion", "UltimoSueldoMensOrd", "NumAñosServicio"],
}
CATALOGOS_AP6 = {"percepciones": "c_TipoPercepcion", "deducciones": "c_TipoDeduccion", "otros-pagos": "c_TipoOtroPago"}


def test_nomina12_ap6():
    """Cada clave está en su régimen y en su catálogo; el HTML pone percepciones y deducciones en la misma fila."""
    frs = {i.removeprefix("nomina12:ap6/"): f for i, f in apendices_nomina().items() if i.startswith("nomina12:ap6")}
    entrada = frs.pop("nomina12:ap6")
    assert "a manera de orientación" in entrada.texto
    assert list(frs) == list(AP6)
    for i, f in frs.items():
        cabecera, _, _, *resto = f.texto.splitlines()  # ruta, encabezado de la guía y títulos de las columnas
        assert [r.split(" | ")[0] for r in resto if " | " in r] == AP6[i], i
        catalogo = CATALOGOS_AP6.get(i.split("/")[1])  # `ligada`, en cfdi-agente, lo lee al final de la primera línea
        assert cabecera.endswith(f" · Catálogo {catalogo}" if catalogo else " · Atributos"), i
        assert re.findall(r"c_Tipo\w+", f.texto) == ([catalogo] if catalogo else []), i
        assert f.tipo == "apéndice" and "Nómina 1.2, Apéndice 6" in f.seccion
        assert not re.search(r"\d", f.seccion.split(" › ", 1)[1]), i  # cfdi-agente leería ahí una clave sin declarar
    percepciones, deducciones = frs["sueldos/percepciones"].texto, frs["sueldos/deducciones"].texto
    assert "\n020 | Prima dominical | Gravado y Exento | 1 UMA por domingo" in percepciones
    assert "Ausencia" not in percepciones and "| ISR" not in percepciones
    assert "\n020 | Ausencia (Ausentismo)\n" in deducciones and "| Prima dominical" not in deducciones
    assert "“005-Aportaciones a Fondo de vivienda”" in deducciones  # las que la matriz no trae
    assert "029, 030," in percepciones and "sale cortado así también en el PDF" in percepciones  # "Gravado y"
    assert "se lee IngresoAcumulable" in frs["jubilados/atributos"].texto


def test_nomina12_apendices_fuera():
    """El 2, 4, 5, 7 y 8 no se ingieren (los motivos, en el parser), ni el control de cambios."""
    todo = "\n".join(f.texto for f in apendices_nomina().values())
    for fuera in ["Catálogos del comprobante", "Disposiciones Generales", "Se deroga", "PLANTEAMIENTO",
                  "derivado del cálculo", "Se ajusta formato"]:
        assert fuera not in todo, fuera


def test_nomina12_nota_13():
    """El límite del subsidio efectivamente entregado va, literal, en todos los fragmentos que hablan de él y solo ahí."""
    frs = {f.id: f for f in nomina12.parsear(FUENTES / "nomina12-guia-llenado.html")} | apendices_nomina()
    nota = ("Las referencias que se hagan en la presente guía respecto del subsidio efectivamente entregado, serán "
            "aplicables únicamente a los pagos por lo que hubieran aplicado el Decreto del subsidio vigente, publicado en "
            "el Diario Oficial de la Federación el 11 de diciembre de 2013.")
    con_nota = [i for i, f in frs.items() if nota in f.texto]
    assert con_nota == [
        "nomina12:II/Nomina/TotalOtrosPagos", "nomina12:II/OtrosPagos/OtroPago/TipoOtroPago",
        "nomina12:II/OtrosPagos/OtroPago/Clave", "nomina12:II/OtrosPagos/OtroPago/Concepto",
        "nomina12:ap1/13", "nomina12:ap6/sueldos/deducciones", "nomina12:ap6/sueldos/otros-pagos"]
    # la nota llama vigente al decreto de 2013: justo después, el corpus aclara que ya no lo es, y en ningún otro lado
    aclaracion = (
        "Nota del corpus (no es texto del SAT): la guía llama vigente al decreto del 11 de diciembre de 2013, pero desde "
        "el 1 de mayo de 2024 aplica otro (DOF, https://dof.gob.mx/nota_detalle_popup.php?codigo=5725287), con el que no "
        "se entrega al trabajador ninguna cantidad por este subsidio. La guía no explica cómo registrar el subsidio con el "
        "decreto de 2024.")
    assert [i for i, f in frs.items() if aclaracion in f.texto] == con_nota
    for i in con_nota:
        *_, penultima, ultima = frs[i].texto.splitlines()
        assert penultima.endswith(nota) and ultima == aclaracion, i
    # el subsidio causado se registra "conforme a la normatividad vigente": la nota no lo limita
    assert "normatividad vigente" in frs["nomina12:II/OtrosPagos/OtroPago/SubsidioAlEmpleo/SubsidioCausado"].texto
    # el HTML también lo escribe pegado: "Subsidio para elempleo(efectivamenteentregado"
    assert all(nota in f.texto for f in frs.values() if re.search(r"efectivamente\s*entregado", f.texto))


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
                             (nomina12.parsear, "nomina12-guia-llenado.html"),
                             (nomina12_apendices.parsear, "nomina12-guia-llenado.html")]:
        assert [f.id for f in parsear(FUENTES / archivo)] == [f.id for f in parsear(FUENTES / archivo)]


def test_errata():
    frs = anexo20.parsear(FUENTES / "anexo20-guia-llenado.html")
    con_nota = [f for f in frs if "Nota del corpus" in f.texto]
    assert [f.id for f in con_nota] == ["anexo20:I/Conceptos/Concepto/ValorUnitario"]  # id intacto
    lineas = con_nota[0].texto.splitlines()
    assert "“T” (Ingreso)" in lineas[1]  # el texto del SAT no cambia
    assert lineas[-1].startswith("Nota del corpus (no es texto del SAT): ") and "“I”" in lineas[-1]
