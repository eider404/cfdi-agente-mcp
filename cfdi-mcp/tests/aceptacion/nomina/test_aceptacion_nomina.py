"""Aceptación: la guía de llenado de Nómina 1.2 se ingiere completa, se puede citar y no mueve lo que ya había.

Miran desde fuera: la base que construye `ingesta.construir` y las herramientas del servidor MCP. No fijan cómo se
llaman las funciones ni cómo sigue un id después de "nomina12:".
"""
import hashlib
import re
import unicodedata
from pathlib import Path

import anyio
import pytest
from bs4 import BeautifulSoup
from mcp.client import Client

from cfdi_mcp import db, ingesta, servidor

HUELLA = Path(__file__).with_name("huella_519.txt")  # "<sha256 recortado> <id>" por línea, en el orden de la base
GUIA = "nomina12-guia-llenado.html"


def plano(s):
    """Solo letras y dígitos, sin acentos ni mayúsculas: compara contenido, no espacios ni separadores."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def filas(ruta_db):
    """(id, documento, seccion, tipo, texto) de todos los fragmentos, en orden."""
    con = db.conectar(ruta_db)
    try:
        return con.execute("select id, documento, seccion, tipo, texto from fragmentos order by rowid").fetchall()
    finally:
        con.close()


def de_nomina(ruta_db):
    encontrados = [f for f in filas(ruta_db) if f[0].startswith("nomina12:")]
    assert encontrados, "la base no tiene ningún fragmento nomina12:"
    return encontrados


def llamar(ruta_db, emb, llamadas):
    """Respuestas del servidor MCP en memoria a [(herramienta, argumentos), …]."""
    async def main():
        async with Client(servidor.crear(ruta_db, emb)) as c:
            return [await c.call_tool(nombre, args) for nombre, args in llamadas]
    return anyio.run(main)


def test_los_519_fragmentos_de_antes_no_cambian(ruta_db):
    """Mismo id, mismo orden, misma sección, mismo tipo y mismo texto: preguntas.yaml y las conversaciones guardadas
    los citan. Lo nuevo va después."""
    esperada = [tuple(linea.split(" ", 1)) for linea in HUELLA.read_text(encoding="utf-8").splitlines()]
    assert len(esperada) == 519
    actual = [(hashlib.sha256("\n".join(f).encode()).hexdigest()[:16], f[0]) for f in filas(ruta_db)[:519]]
    distintos = [(antes[1], ahora[1]) for antes, ahora in zip(esperada, actual, strict=True) if antes != ahora]
    assert not distintos, f"{len(distintos)} cambiaron; los primeros (antes, ahora): {distintos[:5]}"


# Elegidos a mano; cada texto se puede buscar tal cual en el HTML. `ajeno` es de otro campo: no debe colarse en este.
CASOS = [
    # sección I, el comprobante
    ("Comprobante", "TipoDeComprobante", "Se debe registrar la clave “N” (Nómina)", "PUE (Pago en una sola exhibición)"),
    ("Receptor", "UsoCFDI", "Se debe registrar la clave “CN01” (Nómina)", "84111505"),
    # sección II, el complemento. Esta fila trae una tercera celda vacía:
    ("Nomina", "FechaInicialPago", "Se debe registrar la fecha inicial del periodo de pago",
     "Se debe registrar la fecha final del periodo de pago"),
    # "Cheque" es una fila de la tabla que explica FechaPago, no un campo:
    ("Nomina", "FechaPago", "Es la fecha de emisión del cheque", "Se debe registrar la fecha inicial del periodo de pago"),
    # el mismo nombre de campo en nodos distintos:
    ("Emisor", "Curp", "Se debe registrar la CURP del empleador (emisor)", "CURP del trabajador asalariado"),
    ("Receptor", "Curp", "Se debe registrar la CURP del trabajador asalariado", "CURP del empleador (emisor)"),
    ("Deduccion", "Clave", "asigna el patrón a cada deducción (descuento)", "asigna el patrón a cada percepción"),
    # nombres con ü y ñ:
    ("Receptor", "Antigüedad", "Se puede registrar el número de semanas o el periodo de años, meses y días",
     "Se debe registrar la clave del tipo de contrato laboral"),
    ("SeparacionIndemnizacion", "NumAñosServicio", "Toda fracción de más de 6 meses se considera un año completo",
     "Se debe registrar el último sueldo mensual ordinario"),
    # el texto sigue en otra fila, sin el nombre del campo:
    ("OtroPago", "TipoOtroPago", "Los viáticos entregados y no comprobados en el mismo periodo",
     "asigna el patrón a cada concepto -otro pago-"),
    # el último campo de la guía, justo antes del Glosario:
    ("Incapacidad", "ImporteMonetario", "Se puede registrar el monto del importe monetario de la incapacidad",
     "Es el valor máximo del importe"),
]


@pytest.mark.parametrize("nodo, campo, texto, ajeno", CASOS, ids=[f"{c[0]}-{plano(c[1])}" for c in CASOS])
def test_campo_en_su_fragmento(ruta_db, nodo, campo, texto, ajeno):
    """El texto está en un fragmento cuya sección nombra su nodo y su campo, y no arrastra el de otro campo."""
    con_texto = [f for f in de_nomina(ruta_db) if plano(texto) in plano(f[4])]
    assert con_texto, f"ningún fragmento dice: {texto}"
    propios = [f for f in con_texto if plano(nodo) in plano(f[2]) and plano(campo) in plano(f[2])]
    assert propios, f"está en {[f[2] for f in con_texto]}, que no nombra {nodo} y {campo}"
    assert all(plano(ajeno) not in plano(f[4]) for f in propios), f"{campo} arrastra texto de otro campo"


def test_no_se_pierde_texto_de_las_secciones_i_y_ii(ruta_db):
    """Toda celda larga de las tablas de llenado (de la sección I al Glosario) está en algún fragmento."""
    soup = BeautifulSoup((ingesta.FUENTES / GUIA).read_text(encoding="utf-8"), "html.parser")
    glosario = next(h for h in soup.find_all("h2") if plano(h.get_text()) == "glosario")
    celdas = [c.get_text(" ", strip=True) for t in glosario.find_all_previous("table") for c in t.find_all(["td", "th"])]
    largas = [c for c in celdas if len(c) > 40]
    assert len(largas) > 100, "la prueba no está leyendo las tablas de la guía"
    ingerido = plano(" ".join(f[4] for f in de_nomina(ruta_db)))
    perdidas = [c[:90] for c in largas if plano(c) not in ingerido]
    assert not perdidas, f"faltan {len(perdidas)} de {len(largas)}: {perdidas[:5]}"


def test_cada_fragmento_se_puede_citar(ruta_db, falsos):
    """El documento está registrado con la versión que declara la guía, y leer_fragmento devuelve cada id con su
    sección."""
    con = db.conectar(ruta_db)
    docs = con.execute("select titulo, actualizacion from documentos where id = 'nomina12' and archivo = ?",
                       (GUIA,)).fetchall()
    con.close()
    assert len(docs) == 1, "nomina12 no está en documentos"
    assert "nómina" in docs[0][0].lower()
    assert docs[0][1] == "2026-01-16"  # control de cambios, revisión 8: "16 de enero 2026"

    ids = [f[0] for f in de_nomina(ruta_db)]
    assert len(ids) == len(set(ids))
    for id_, r in zip(ids, llamar(ruta_db, falsos, [("leer_fragmento", {"id": i}) for i in ids]), strict=True):
        assert not r.is_error, id_
        f = r.structured_content
        assert f["id"] == id_ and f["documento"] == "nomina12", id_
        assert "nómina" in f["seccion"].lower() and f["texto"].strip(), f"{id_}: sección {f['seccion']!r}"


def test_buscar_devuelve_nomina(ruta_db, falsos):
    """Dos campos que solo existen en esta guía, por su nombre exacto."""
    campos = ["SalarioDiarioIntegrado", "RegistroPatronal"]
    for campo, r in zip(campos, llamar(ruta_db, falsos, [("buscar", {"consulta": c}) for c in campos]), strict=True):
        assert not r.is_error, campo
        assert any(f["documento"] == "nomina12" and plano(campo) in plano(f["seccion"])
                   for f in r.structured_content["result"]), campo
