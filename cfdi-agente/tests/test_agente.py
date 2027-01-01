import dataclasses

import anyio
import pytest
from pydantic_ai.messages import ModelRequest, ToolReturnPart
from pydantic_ai.messages import (FunctionToolCallEvent, FunctionToolResultEvent, OutputToolCallEvent, PartStartEvent,
                                  ToolCallPart)

from cfdi_agente import agente
from conftest import DEDUCCIONES, FRAGMENTOS, SIN_CLAVE, de_nomina

USO = "anexo20:I/Receptor/UsoCFDI"
G03 = {"catalogo": "c_UsoCFDI", "clave": "G03"}
AGUINALDO = "nomina12:II/Percepciones/TotalExento"
BANCO = "nomina12:II/Receptor/Banco"


def correr(ag):
    """Corre el agente y devuelve (salida, rechazos): lo que el validador le contestó al modelo en cada intento."""
    r = anyio.run(ag.run, "¿…?")
    rechazos = [p.content for m in r.all_messages() for p in m.parts if isinstance(p, ToolReturnPart)
                and p.tool_name == "final_result" and p.content != "Final result processed."]
    return r.output, rechazos


def test_cita_con_seccion(agente_falso):
    ag = agente_falso(
        [("buscar", {"consulta": "uso de CFDI"}), ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G03"})],
        {"tipo": "respuesta", "texto": "Usa G03…", "citas": [USO], "claves": [{"catalogo": "c_UsoCFDI", "clave": "G03"}]},
    )
    r = anyio.run(agente.ejecutar, ag, "¿Qué uso de CFDI pongo si compro papelería?").respuesta
    assert r.tipo == "respuesta"
    assert r.citas == [agente.Cita(USO, "Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI")]
    assert r.claves == [agente.Clave("c_UsoCFDI", "G03")]
    assert r.aviso == agente.AVISO


def test_cita_de_leer_fragmento(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:12"})],
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    r = anyio.run(agente.ejecutar, ag, "¿…?").respuesta
    assert r.citas[0].seccion == FRAGMENTOS["faq:12"]["seccion"]


def test_secciones():
    mensajes = [ModelRequest(parts=[
        ToolReturnPart("buscar", [FRAGMENTOS["faq:12"]], tool_call_id="1"),
        ToolReturnPart("leer_fragmento", "Error executing tool leer_fragmento: No existe el fragmento faq:99; …",
                       tool_call_id="2"),
        ToolReturnPart("consultar_catalogo", {"catalogo": "c_UsoCFDI", "total": 0, "entradas": []}, tool_call_id="3"),
    ])]
    assert agente.secciones(mensajes) == {"faq:12": "Preguntas frecuentes Anexo 20 v4.0 › Pregunta 12"}


def test_pregunta_vacia(agente_falso):
    ag = agente_falso([], {"tipo": "respuesta", "texto": "x", "citas": [], "claves": []})
    with pytest.raises(ValueError):
        anyio.run(agente.ejecutar, ag, "  ")


def test_prompt():
    for s in ("Ingreso", "Egreso", "Pago", "estrategia", "contador", "repregunta", "no_encontrado", "seccion",
              "consultar_catalogo",
              # AC-2: lo que cubre buscar y lo que termina en no_encontrado sin pedir datos
              "apéndices", "apéndices 1, 3 y 6", "preguntas frecuentes", "matriz de errores", "Pagos 2.0", "CRP", "Nómina 1.2",
              "comercio exterior", "Carta Porte", "demás complementos (solo cubres el de pagos y el de nómina)",
              "cuánto pagar o retener en una nómina", "timbrar", "XML", "nunca repregunta", "no los pidas",
              "no significa que no exista", "son todos los campos que cambian por eso", "ni ofrezcas en su lugar \"038\"",
              # AC-3 y GATE 2
              "Toda clave de catálogo que aparezca en `texto` va en `claves`",
              "no está cargado (p. ej. c_TipoCadenaPago)", "Llámala siempre antes de responder",
              "tal como la hizo el usuario",
              # T-13: reglas de búsqueda y de consulta de catálogo
              "copiada y pegada palabra por palabra", "Nunca repitas la consulta de la primera búsqueda",
              "no entregues la respuesta sin haber llamado antes consultar_catalogo",
              # T-14: atribución por ruta de sección, comprobante de retenciones, forma de la respuesta
              "tiene que terminar exactamente en el campo", "No cites un fragmento que no usaste",
              "llama otra vez a buscar con X", "repítelo con sus palabras",
              "comprobante de retenciones e información de pagos", "no es de Ingreso, Egreso, Pago o Nómina",
              "no está dentro de lo que cubro", "no pidas datos ni ofrezcas revisarlo", "la primera palabra es",
              "nunca abras con una",
              # Límites de lo que dice un fragmento (Nota 13 de la guía de nómina: el decreto de 2013)
              "limita a qué pagos, fechas o decreto aplica lo que respondes",
              "empieza el texto por ese límite, con su fecha",
              "antes de la respuesta directa", "no lo llames vigente y di desde cuándo"):
        assert s in agente.PROMPT, s
    assert "no está cargado (p. ej. c_ClaveProdServ)" not in agente.PROMPT


def test_valida_a_la_primera(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"}), ("consultar_catalogo", G03)],
                      {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": [G03]})
    salida, rechazos = correr(ag)
    assert rechazos == []
    assert salida.claves == [agente.Clave("c_UsoCFDI", "G03")]


def test_cita_inventada(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"})],
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:99"], "claves": []},
                      {"tipo": "respuesta", "texto": "x", "citas": [USO], "claves": []})
    salida, rechazos = correr(ag)
    assert salida.citas == [USO]
    assert len(rechazos) == 1 and "faq:99" in rechazos[0]


# Correcta y con su clave comprobada en el catálogo, pero sin ningún fragmento que la respalde
SIN_CITAS = {"tipo": "respuesta", "texto": "G03 es Gastos en general.", "citas": [], "claves": [G03]}


def test_respuesta_sin_citas(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"}), ("consultar_catalogo", G03)],
                      SIN_CITAS, {**SIN_CITAS, "citas": [USO]})
    salida, rechazos = correr(ag)
    assert salida.citas == [USO]
    assert len(rechazos) == 1 and "al menos una cita" in rechazos[0]


def test_respuesta_sin_citas_insistente(agente_falso):
    """Si el modelo insiste en no citar, la respuesta no sale, ni siquiera a medias en el chat."""
    e, _, parciales = con_parcial(agente_falso([("buscar", {"consulta": "uso"})], SIN_CITAS))
    assert not e.verificada and len(e.rechazos) == 2 and parciales == []
    assert e.respuesta.tipo == "no_encontrado" and e.respuesta.texto == agente.NO_VERIFICADA


@pytest.mark.parametrize("tipo", ["repregunta", "no_encontrado"])
def test_sin_citas_si_no_es_respuesta(agente_falso, tipo):
    salida, rechazos = correr(agente_falso([], {"tipo": tipo, "texto": "x", "citas": [], "claves": []}))
    assert rechazos == [] and salida.tipo == tipo and salida.citas == []


def test_cita_de_nomina(agente_falso):
    """La guía de nómina se cita, y respalda las claves de sus catálogos, que no están cargados."""
    ag = agente_falso([("buscar", {"consulta": "aguinaldo"})],
                      {"tipo": "respuesta", "comprobante": "nomina", "texto": "Usa 002.", "citas": [AGUINALDO],
                       "claves": [{"catalogo": "c_TipoPercepcion", "clave": "002"}]})
    salida, rechazos = correr(ag)
    assert rechazos == []
    assert salida.tipo == "respuesta" and salida.citas == [AGUINALDO]


@pytest.mark.parametrize("comprobante", ["ingreso", "egreso", "pago", "general"])
def test_cita_de_nomina_en_otro_comprobante(agente_falso, comprobante):
    """La guía de nómina repite campos con otro valor: no respalda una respuesta que no es del recibo de nómina."""
    ag = agente_falso([("buscar", {"consulta": "forma de pago"})],
                      {"tipo": "respuesta", "comprobante": comprobante, "texto": "x", "citas": [USO, AGUINALDO],
                       "claves": []},
                      {"tipo": "respuesta", "comprobante": comprobante, "texto": "x", "citas": [USO], "claves": []})
    salida, rechazos = correr(ag)
    assert salida.citas == [USO]
    assert len(rechazos) == 1 and AGUINALDO in rechazos[0] and USO not in rechazos[0]


def test_clave_de_nomina_con_cita_de_otro_catalogo(agente_falso):
    """La clave es correcta y está en el fragmento citado, pero ahí es la de un banco: no respalda la del aguinaldo."""
    salida = {"tipo": "respuesta", "comprobante": "nomina", "texto": "Usa 002.",
              "claves": [{"catalogo": "c_TipoPercepcion", "clave": "002"}]}
    ag = agente_falso([("buscar", {"consulta": "aguinaldo"})], {**salida, "citas": [BANCO]},
                      {**salida, "citas": [BANCO, AGUINALDO]})
    final, rechazos = correr(ag)
    assert final.citas == [BANCO, AGUINALDO]
    assert len(rechazos) == 1 and "c_TipoPercepcion" in rechazos[0]


SIN_CLAVES = {"tipo": "respuesta", "comprobante": "nomina", "citas": [AGUINALDO], "claves": []}


def test_respuesta_de_nomina_correcta(agente_falso):
    """Una respuesta completa pasa a la primera: sus importes, días y fechas no se toman por claves."""
    extraordinaria = ["nomina12:II/Nomina/TipoNomina", "nomina12:II/Receptor/PeriodicidadPago"]
    ag = agente_falso([("buscar", {"consulta": "aguinaldo"})], {
        "tipo": "respuesta", "comprobante": "nomina", "citas": [AGUINALDO, *extraordinaria],
        "claves": [{"catalogo": "c_TipoPercepcion", "clave": "002"}, {"catalogo": "c_TipoNomina", "clave": "E"},
                   {"catalogo": "c_PeriodicidadPago", "clave": "99"}],
        "texto": "Con TipoPercepcion “002”: 15 días con ImporteGravado “150” e ImporteExento= 100.00, pagados el 05 de "
                 "diciembre (FechaPago 2026-12-05). En una nómina extraordinaria, TipoNomina “E” y PeriodicidadPago 99."})
    salida, rechazos = correr(ag)
    assert rechazos == [] and len(salida.claves) == 3


def test_nomina_insistente(agente_falso):
    """Si el modelo insiste en dar una clave de nómina sin declararla en `claves`, la respuesta no sale."""
    ag = agente_falso([("buscar", {"consulta": "aguinaldo"})], {**SIN_CLAVES, "texto": "Usa 002."})
    e = anyio.run(agente.ejecutar, ag, "¿Cómo registro el aguinaldo?")
    assert not e.verificada and len(e.rechazos) == 2 and "002" in e.rechazos[0]
    assert e.respuesta.tipo == "no_encontrado" and e.respuesta.texto == agente.NO_VERIFICADA


@pytest.mark.parametrize("texto, esperadas", [
    ("Usa la clave 077.", ["077"]), ("Regístralo con “999”.", ["999"]), ("La clave de percepción es 101", ["101"]),
    ("TipoDeduccion 101 y TipoNomina “E”", ["101", "E"]), ("PeriodicidadPago=99; 04 (Quincenal)", ["99", "04"]),
    ("Se pagan 15 días con la percepción 002 y la deducción 101", ["002", "101"]),
    # Con guion, como en el Apéndice 6
    ("En TipoRegimen registra “002-Sueldos”", ["002"]), ("Usa “021-Cuotas obrero patronales”", ["021"]),
    ("Es “13- Indemnización o Separación”, no 003 - Jubilados", ["13", "003"]),
    ("Usa la clave 100-Ajuste en Viáticos exentos y la deducción 101-ISR", ["100", "101"]),
    ("Usa la deducción “021-", ["021"]), ("Usa la deducción “021-C", ["021"]),  # a medio llegar
    # Lo que no es clave
    ("El artículo “29-A”, el 29-A del CFF, pagado el 05-dic-2026 o el 2026-05-04, del 01-15 de abril", []),
    ("Del 01 al 15 de abril, el 03 y el 04 de mayo, a las 08 horas y el día 07", []),
    ("NumDiasPagados “100”, ImporteGravado= “150” y la clave correspondiente por 100 pesos", []),
    ("Pagaste 5.500 días y 100 pesos el 2022-04-15 o el 01/07/2022, a las 12:00:00 (artículo 99); exento, 0.00", []),
    ("En NumDiasPagados va “1”; en Clave, 00500 de tu contabilidad", []),
    ("Lleva la clave CN01; la clave de uso S01 y la clave del producto E48 tampoco", []),
])
def test_sueltas(texto, esperadas):
    s = agente.Salida("respuesta", "nomina", [AGUINALDO], [], texto)
    assert agente.sueltas(s) == esperadas
    declaradas = [agente.Clave("c_X", c) for c in esperadas]
    assert agente.sueltas(dataclasses.replace(s, claves=declaradas)) == []
    # Sin citas también cuenta si es una respuesta de nómina; en un no_encontrado o en otro comprobante, no.
    assert agente.sueltas(dataclasses.replace(s, citas=[])) == esperadas
    assert agente.sueltas(dataclasses.replace(s, citas=[], tipo="no_encontrado")) == []
    assert agente.sueltas(dataclasses.replace(s, citas=[USO], comprobante="ingreso")) == []


@pytest.mark.parametrize("texto, clave, catalogos", [  # como lo escribe la guía, después de la ruta del campo
    ("TipoPercepcion= 002 | Concepto= Gratificación Anual (Aguinaldo)", "002", {"c_TipoPercepcion"}),
    ("c_Banco | Descripción\n002 | BANAMEX", "002", {"c_Banco"}),
    ("donde la clave de tipo de deducción sea “002” (ISR).", "002", {"c_TipoDeduccion"}),
    ("PeriodicidadPago alguna de las siguientes claves: 01(Diario), 02(Semanal)", "02", {"c_PeriodicidadPago"}),
    ("en “Otros pagos” usando la clave “080” (Ajuste) o la clave “100” (Ajuste) del catálogo de tipo de deducciones",
     "100", {"c_TipoDeduccion"}),
    ("TipoDeduccion=081Importe=1000.00Si en Otros Pagos se registró la clave \"002\" (Subsidio)", "002",
     {"c_TipoOtroPago"}),
    ("TipoPercepcion= 021 | ImporteExento= 50", "50", set()),
    ("percepciones. Fundamento Legal: Artículos 93, 94 y 95 de la Ley", "94", set()),
])
def test_ligada(texto, clave, catalogos):
    texto = "Guía de llenado Nómina 1.2, sección II · Nodo Receptor · Campo Curp\n" + texto
    assert {c for c in agente.CATALOGOS_NOMINA if agente.ligada(c, clave, texto)} == catalogos


def test_ligada_por_el_campo():
    """Si la oración no nombra ningún catálogo, la clave es del campo del fragmento."""
    texto = "Nodo OtrosPagos/OtroPago · Campo TipoOtroPago\nSi se registró la clave \"002\" (Subsidio para el empleo)…"
    assert {c for c in agente.CATALOGOS_NOMINA if agente.ligada(c, "002", texto)} == {"c_TipoOtroPago"}


def ap6(regimen, tipo, *lineas):
    """Un fragmento del Apéndice 6, con la primera línea que le pone cfdi-mcp."""
    return "\n".join([f"Guía de llenado Nómina 1.2, Apéndice 6 Matriz de percepciones y deducciones · {regimen} · {tipo}",
                      f"Para el {regimen} -Percepciones y Deducciones:-", *lineas])


@pytest.mark.parametrize("texto, clave, catalogos", [
    # 020 es una cosa en cada catálogo
    (ap6("TipoRegimen “002-Sueldos”", "Percepciones · Catálogo c_TipoPercepcion", "Tipo Percepción | Descripción",
         "019 | Horas extra | Gravado y Exento", "020 | Prima dominical | Gravado y Exento | hasta 52 UMA'sArt. 93"),
     "020", {"c_TipoPercepcion"}),
    (ap6("TipoRegimen “002-Sueldos”", "Deducciones · Catálogo c_TipoDeduccion", "Tipo Deduccion | Descripción",
         "020 | Ausencia (Ausentismo)"), "020", {"c_TipoDeduccion"}),
    (ap6("TipoRegimen “002-Sueldos”", "Otros pagos · Catálogo c_TipoOtroPago", "Tipo | Descripción",
         "002 | Subsidio para el empleo (efectivamente entregado al trabajador)."), "002", {"c_TipoOtroPago"}),
    # un límite en UMA no es una clave, ni lo es el régimen con tres dígitos
    (ap6("TipoRegimen “004-Pensionados”", "Percepciones · Catálogo c_TipoPercepcion", "Tipo Percepción | Descripción",
         "044 | Jubilaciones | Gravado y Exento | 90 UMA's por año"), "90", set()),
    (ap6("TipoRegimen “004-Pensionados”", "Deducciones · Catálogo c_TipoDeduccion", "Tipo Deducción | Descripción",
         "002 | ISR"), "004", set()),
    (ap6("TipoRegimen “08-Asimilados comisionistas”", "Deducciones · Catálogo c_TipoDeduccion"), "08",
     {"c_TipoRegimen"}),
    # las deducciones que la matriz no trae, pero el cierre nombra
    (ap6("TipoRegimen “002-Sueldos”", "Deducciones · Catálogo c_TipoDeduccion", "002 | ISR",
         "Dentro del catálogo de deducciones existen otras claves. Ej: “001-Seguridad social”, “005- Aportaciones a "
         "Fondo de vivienda”."), "005", {"c_TipoDeduccion"}),
    # los atributos no tienen catálogo; las claves que nombran son de percepción
    (ap6("TipoRegimen “13- Indemnización o Separación”", "Atributos", "Atributo | Descripción",
         "TotalSeparacionIndemnizacion | Es la suma de las claves tipo percepción 022 Prima por Antigüedad"), "022",
     {"c_TipoPercepcion"}),
])
def test_ligada_en_el_apendice_6(texto, clave, catalogos):
    assert {c for c in agente.CATALOGOS_NOMINA if agente.ligada(c, clave, texto)} == catalogos


SUSTITUIR = "nomina12:ap3/24"


def test_motivo_de_cancelacion(agente_falso):
    """“¿Cómo sustituyo un recibo de nómina con errores?”: la guía da el motivo “01”, de un catálogo que no está cargado
    ni es de nómina. Declararlo basta."""
    salida = {"tipo": "respuesta", "comprobante": "nomina", "citas": [SUSTITUIR],
              "texto": "Emite el nuevo con la clave “04” y, al cancelar el anterior, elige la opción “01”."}
    relacion = {"catalogo": "c_TipoRelacion", "clave": "04"}
    ag = agente_falso([("leer_fragmento", {"id": SUSTITUIR})], {**salida, "claves": [relacion]},
                      {**salida, "claves": [relacion, {"catalogo": "c_MotivoCancelacion", "clave": "01"}]})
    final, rechazos = correr(ag)
    assert len(final.claves) == 2
    assert len(rechazos) == 1 and "la clave 01" in rechazos[0]


def test_citada():
    texto = "Guía de llenado Nómina 1.2\nSe elige la opción “01”. En otros pagos, “002” (Subsidio); el importe es 03."
    assert agente.citada("01", texto)
    assert not agente.citada("03", texto)  # sin comillas
    assert not agente.citada("002", texto)  # es de c_TipoOtroPago: solo la respalda `ligada`


def test_citar_la_seccion_del_apendice_6(agente_falso, monkeypatch):
    """Copiar la `seccion` de un fragmento, como pide el prompt, no cuenta como dar una clave."""
    f = {"id": "nomina12:ap6/asimilados/percepciones", "documento": "nomina12", "tipo": "apéndice",
         "seccion": "Guía de llenado Nómina 1.2, Apéndice 6 Matriz de percepciones y deducciones para el pre llenado de "
                    "la declaración anual de nómina › Régimen de asimilados a salarios › Percepciones",
         "texto": ap6("TipoRegimen “05-Asimilados Miembros Sociedades Cooperativas Produccion”",
                      "Percepciones · Catálogo c_TipoPercepcion", "046 | Ingresos asimilados a salarios | Gravado")}
    monkeypatch.setitem(FRAGMENTOS, f["id"], f)
    ag = agente_falso([("leer_fragmento", {"id": f["id"]})], {
        "tipo": "respuesta", "comprobante": "nomina", "citas": [f["id"]],
        "claves": [{"catalogo": "c_TipoPercepcion", "clave": "046"}], "texto": f"La clave es “046” ({f['seccion']})."})
    assert correr(ag)[1] == []


def test_clave_inventada(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"})],
                      {"tipo": "respuesta", "texto": "x", "citas": [USO],
                       "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}]},
                      {"tipo": "respuesta", "texto": "x", "citas": [USO], "claves": [G03]})
    _, rechazos = correr(ag)
    assert rechazos == ["Corrige la salida: La clave G99 no existe en c_UsoCFDI."]


def test_catalogo_inexistente(agente_falso):
    ag = agente_falso([("buscar", {"consulta": "uso"})],
                      {"tipo": "respuesta", "texto": "x", "citas": [USO],
                       "claves": [{"catalogo": "c_Inventado", "clave": "X1"}]},
                      {"tipo": "respuesta", "texto": "x", "citas": [USO], "claves": []})
    _, rechazos = correr(ag)
    assert len(rechazos) == 1
    assert "c_Inventado" in rechazos[0] and "no está cargado" in rechazos[0]


def test_clave_de_catalogo_no_cargado(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:26"})],
                      {"tipo": "respuesta", "texto": "Usa 84121500.", "citas": ["faq:26"],
                       "claves": [{"catalogo": "c_ClaveProdServ", "clave": "84121500"}]})
    _, rechazos = correr(ag)
    assert rechazos == []


def test_clave_no_cargada_sin_evidencia(agente_falso):
    ag = agente_falso([("leer_fragmento", {"id": "faq:12"})],
                      {"tipo": "respuesta", "texto": "Usa 84121500.", "citas": ["faq:12"],
                       "claves": [{"catalogo": "c_ClaveProdServ", "clave": "84121500"}]},
                      {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    _, rechazos = correr(ag)
    assert len(rechazos) == 1 and "84121500" in rechazos[0]


def test_agotado(agente_falso):
    ag = agente_falso([], {"tipo": "respuesta", "texto": "x", "citas": ["faq:99"], "claves": []})
    e = anyio.run(agente.ejecutar, ag, "¿…?")
    assert e.respuesta == agente.Respuesta("no_encontrado", agente.NO_VERIFICADA, [], [])
    assert not e.verificada


def test_avance():
    def f(nombre, args=None):
        return agente.avance(FunctionToolCallEvent(ToolCallPart(nombre, args)))
    assert f("buscar", {"consulta": "G99"}) == "Buscando en la documentación…"
    assert f("leer_fragmento", {"id": "faq:12"}) == "Leyendo un fragmento…"
    assert f("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"}) == "Consultando c_UsoCFDI…"
    assert f("consultar_catalogo", {"catalogo": "G03"}) == "Consultando un catálogo…"
    assert f("consultar_catalogo", {"catalogo": "c_UsoCFDI G03"}) == "Consultando un catálogo…"
    assert f("consultar_catalogo", "{no es json") == "Consultando un catálogo…"
    assert f("listar_catalogos") == "Revisando qué catálogos hay…"
    assert f("otra") is None
    salida = ToolCallPart("final_result", {"tipo": "respuesta", "texto": "x", "citas": ["faq:12"], "claves": []})
    assert agente.avance(PartStartEvent(index=0, part=salida)) == "Revisando citas y claves…"
    assert agente.avance(PartStartEvent(index=0, part=ToolCallPart("buscar", {}))) is None
    assert agente.avance(OutputToolCallEvent(salida)) is None  # llega después del texto
    assert agente.avance(FunctionToolResultEvent(ToolReturnPart("buscar", [], tool_call_id="1"))) is None


AVANCE_GUION = [("buscar", {"consulta": "uso G99"}), ("leer_fragmento", {"id": "faq:12"}),
                ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G99"})]
AVANCE_SALIDAS = ({"tipo": "respuesta", "texto": "Usa G99.", "citas": ["faq:99"],
                   "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}]},
                  {"tipo": "respuesta", "texto": "Usa G03.", "citas": [USO], "claves": [G03]})


def test_ejecutar_con_eventos(agente_falso):
    mensajes = []

    async def eventos(m):
        mensajes.append(m)

    e = anyio.run(agente.ejecutar, agente_falso(AVANCE_GUION, *AVANCE_SALIDAS), "¿Qué uso pongo?", eventos)
    assert mensajes == ["Buscando en la documentación…", "Leyendo un fragmento…", "Consultando c_UsoCFDI…",
                        "Revisando citas y claves…", "Revisando citas y claves…"]
    for m in mensajes:
        assert not any(x in m for x in ("G99", "faq:99", "faq:12", "G03", "anexo20"))
    assert e.verificada and len(e.rechazos) == 1
    sin = anyio.run(agente.ejecutar, agente_falso(AVANCE_GUION, *AVANCE_SALIDAS), "¿Qué uso pongo?")
    assert e.respuesta == sin.respuesta


NUEVA = {"tipo": "respuesta", "citas": [USO], "claves": [G03], "texto": "Usa G03: \"gastos\" en\ngeneral, ¿sí?"}
MALA = {"tipo": "respuesta", "citas": ["faq:99"], "claves": [{"catalogo": "c_UsoCFDI", "clave": "G99"}],
        "texto": "Usa G99, la inventada."}
FALTA_CLAVE = {"tipo": "respuesta", "citas": [USO], "claves": [{"catalogo": "c_UsoCFDI"}], "texto": "Usa G77."}


def con_parcial(ag):
    """Corre `ag` y devuelve (ejecución, [avance…], [parcial…])."""
    avances, parciales = [], []

    async def eventos(m):
        avances.append(m)

    async def parcial(t):
        parciales.append(t)

    return anyio.run(agente.ejecutar, ag, "¿…?", eventos, parcial), avances, parciales


def contar_errores(monkeypatch):
    """Cuenta las llamadas a `errores`: las de la revisión anticipada y las del validador."""
    llamadas, original = [], agente.errores

    async def errores(*args):
        llamadas.append(args)
        return await original(*args)
    monkeypatch.setattr(agente, "errores", errores)
    return llamadas


def test_salida_en_orden():
    assert [f.name for f in dataclasses.fields(agente.Salida)] == ["tipo", "comprobante", "citas", "claves", "texto"]


@pytest.mark.parametrize("args, esperado", [
    (None, {}), ("", {}), ("{", {}), ('{"tipo": "resp', {"tipo": "resp"}), ("no es json", {}),
    ('{"citas": [], "claves": [], "tex', {"citas": [], "claves": []}),
    ('{"citas": [], "claves": [], "texto": "', {"citas": [], "claves": [], "texto": ""}),
    ('{"texto": "a\\u00', {"texto": "a"}), ('{"texto": "a\\', {"texto": "a"}),
    ({"texto": "ya armados"}, {"texto": "ya armados"}),
])
def test_argumentos(args, esperado):
    assert agente.argumentos(ToolCallPart("final_result", args)) == esperado


def test_parcial_no_muestra_una_clave_suelta(agente_falso):
    """El texto llega a trozos: se deja de mostrar en cuanto aparece una clave que no está en `claves`."""
    texto = "El aguinaldo va en el nodo Percepcion, con la clave 077 en TipoPercepcion, y su importe."
    e, _, parciales = con_parcial(agente_falso([("buscar", {"consulta": "x"})], {
        **{k: SIN_CLAVES[k] for k in ("tipo", "comprobante", "citas", "claves")}, "texto": texto}))
    assert not e.verificada and parciales and not any("077" in p for p in parciales)


def test_parcial_con_clave_de_nomina(agente_falso):
    """Una clave declarada se muestra, aunque llegue partida en dos trozos."""
    texto = "El aguinaldo va con la clave “002” en TipoPercepcion."
    e, _, parciales = con_parcial(agente_falso([("buscar", {"consulta": "x"})], {
        "tipo": "respuesta", "comprobante": "nomina", "citas": [AGUINALDO],
        "claves": [{"catalogo": "c_TipoPercepcion", "clave": "002"}], "texto": texto}))
    assert e.verificada and parciales[-1] == texto


def test_parcial_acumula_el_texto(agente_falso, monkeypatch):
    llamadas = contar_errores(monkeypatch)
    e, avances, parciales = con_parcial(agente_falso([("buscar", {"consulta": "uso"})], NUEVA))
    assert len(parciales) > 1 and parciales[-1] == NUEVA["texto"]
    assert all(b.startswith(a) and a != b for a, b in zip(parciales, parciales[1:], strict=False))
    assert e.respuesta.texto == NUEVA["texto"] and e.verificada
    assert avances == ["Buscando en la documentación…", "Revisando citas y claves…"]
    assert len(llamadas) == 2  # una anticipada y la del validador, aunque el texto llegue en muchos trozos


def test_intento_rechazado_no_emite(agente_falso, monkeypatch):
    llamadas = contar_errores(monkeypatch)
    e, avances, parciales = con_parcial(agente_falso([("buscar", {"consulta": "uso"})], MALA, NUEVA))
    assert parciales and parciales[-1] == NUEVA["texto"]
    assert not any("G99" in p or "inventada" in p for p in parciales)
    assert avances.count("Revisando citas y claves…") == 2
    assert len(e.rechazos) == 1 and len(llamadas) == 4  # dos intentos: anticipada + validador en cada uno


def test_agotado_no_emite(agente_falso):
    e, _, parciales = con_parcial(agente_falso([], MALA))
    assert parciales == [] and not e.verificada


def test_texto_primero_no_emite(agente_falso):
    e, avances, parciales = con_parcial(agente_falso(AVANCE_GUION, *AVANCE_SALIDAS))
    assert parciales == [] and e.respuesta.texto == "Usa G03." and e.verificada
    assert avances.count("Revisando citas y claves…") == 2


def test_forma_invalida_no_emite(agente_falso):
    e, _, parciales = con_parcial(agente_falso([("buscar", {"consulta": "uso"})], FALTA_CLAVE, NUEVA))
    assert parciales and "G77" not in parciales[0] and e.respuesta.texto == NUEVA["texto"]


def test_sin_parcial_no_revisa_antes(agente_falso, monkeypatch):
    llamadas = contar_errores(monkeypatch)
    avances = []

    async def eventos(m):
        avances.append(m)

    anyio.run(agente.ejecutar, agente_falso([("buscar", {"consulta": "uso"})], NUEVA), "¿…?", eventos)
    assert len(llamadas) == 1 and "Revisando citas y claves…" in avances  # solo la del validador


def test_cli_sin_streaming(agente_falso, monkeypatch):
    llamadas = contar_errores(monkeypatch)
    e = anyio.run(agente.ejecutar, agente_falso([("buscar", {"consulta": "uso"})], NUEVA), "¿…?")
    assert e.respuesta.texto == NUEVA["texto"] and len(llamadas) == 1


# --- Aviso fijo del subsidio para el empleo ---

IMPORTE = "El monto va en el campo Importe de ese nodo, y se suma en el total."  # sin nombrar el subsidio
CON_AVISO = [de_nomina(IMPORTE, clave=c) for c in ("002", "007", "008")] + [
    de_nomina(IMPORTE, DEDUCCIONES, c, "c_TipoDeduccion") for c in ("071", "107")] + [
    SIN_CLAVE, de_nomina("Lleva el nodo SubsidioAlEmpleo con SubsidioCausado, mayor o igual que Importe.")]
SIN_AVISO = [
    de_nomina("Los Subsidios por incapacidad van con la clave “014”.", "nomina12:ap6/sueldos/percepciones", "014",
              "c_TipoPercepcion"),
    de_nomina("Los viáticos entregados van con la clave “003” en TipoOtroPago.", clave="003"),
    de_nomina("El préstamo va con la clave “999” en TipoOtroPago.", clave="999"),
    de_nomina("El subsidio para el empleo no va en una factura.", USO, comprobante="ingreso"),
    de_nomina("La guía no dice cómo registrar el subsidio para el empleo.", tipo="no_encontrado"),
    de_nomina("¿El subsidio para el empleo se entregó al trabajador?", tipo="repregunta"),
]


def leyendo(agente_falso, *salidas):
    """Un agente que lee lo que va a citar y entrega `salidas`."""
    ids = dict.fromkeys(c for s in salidas for c in s["citas"])
    return agente_falso([("leer_fragmento", {"id": i}) for i in ids], *salidas)


def nombre(s):
    return s["claves"][0]["clave"] if s["claves"] else s["texto"][:30]


def test_aviso_subsidio_texto():
    assert agente.AVISO_SUBSIDIO == (
        "Importante: lo que la guía del SAT dice del subsidio entregado al trabajador corresponde al decreto del 11 de "
        "diciembre de 2013. Desde el 1 de mayo de 2024 aplica otro decreto, con el que no se entrega ninguna cantidad "
        "al trabajador, y la guía no explica cómo registrarlo. Antes de usar esto en un pago actual, consúltalo con un "
        "contador.")


@pytest.mark.parametrize("salida", CON_AVISO, ids=nombre)
def test_aviso_subsidio(agente_falso, salida):
    """Va una sola vez, desde el primer texto parcial, y no pasa por el validador ni cambia los demás campos."""
    e, _, parciales = con_parcial(leyendo(agente_falso, salida))
    esperado = f"{agente.AVISO_SUBSIDIO}\n\n{salida['texto']}"
    assert e.verificada and e.rechazos == []
    assert e.respuesta.texto == parciales[-1] == esperado
    assert all(p.startswith(f"{agente.AVISO_SUBSIDIO}\n\n") and p.count("Importante:") == 1 for p in parciales)
    assert [c.id for c in e.respuesta.citas] == salida["citas"] and e.respuesta.aviso == agente.AVISO
    assert [dataclasses.asdict(k) for k in e.respuesta.claves] == salida["claves"]


@pytest.mark.parametrize("salida", SIN_AVISO, ids=nombre)
def test_sin_aviso_subsidio(agente_falso, salida):
    e, _, parciales = con_parcial(leyendo(agente_falso, salida))
    assert e.verificada and e.respuesta.texto == salida["texto"]
    assert not any("Importante:" in p for p in parciales)


def test_aviso_subsidio_tras_un_rechazo(agente_falso):
    """Al modelo no le llega el aviso, y el reintento no lo repite."""
    mala = de_nomina("El subsidio va con la clave “009” en TipoOtroPago.", clave="009")
    e, _, parciales = con_parcial(leyendo(agente_falso, mala, CON_AVISO[0]))
    assert len(e.rechazos) == 1 and "Importante:" not in e.rechazos[0]
    assert e.respuesta.texto.count("Importante:") == 1 and all(p.count("Importante:") == 1 for p in parciales)
