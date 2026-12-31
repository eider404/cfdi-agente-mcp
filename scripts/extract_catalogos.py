"""Extrae cada catálogo de catCFDI_*.xls a docs/catalogos/<catalogo>.json.

Uso: uv run --with xlrd scripts/extract_catalogos.py
"""
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import xlrd

ROOT = Path(__file__).resolve().parent.parent
XLS = ROOT / "docs/originales/catCFDI_V_4_20261015.xls"
OUT = ROOT / "docs/catalogos"

# Ancho de ceros a la izquierda para claves que Excel guardó como número.
ZFILL = {"c_formapago": 2, "c_tiporelacion": 2, "c_impuesto": 3, "c_aduana": 2, "c_claveprodserv": 8}
# Hojas con una segunda fila de encabezado (se fusiona con la primera).
SUBHEADER = {"c_usocfdi", "c_tasaocuota"}


def snake(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def fecha(serial):
    return xlrd.xldate_as_datetime(serial, 0).date().isoformat() if serial else None


def valor(cell, key, ancho):
    v = cell.value
    if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK) or v == "":
        return None
    if isinstance(v, str):
        return v.strip() or None
    if key.startswith("fecha") or "vigencia" in key:
        return fecha(v)
    if key == "clave":
        return str(int(v)).zfill(ancho)
    return int(v) if v == int(v) else v


def encabezado(sheet, base_key):
    """Devuelve (meta, fila del encabezado) de una hoja."""
    v = next(r for r in range(sheet.nrows) if sheet.cell_value(r, 0) == "Versión CFDI")
    meta_keys = [snake(c) for c in sheet.row_values(v)]
    meta = {k: valor(c, k, 0) for k, c in zip(meta_keys, sheet.row(v + 1), strict=True) if k}

    # Fila cuya primera celda es el nombre del catálogo; si no hay, la primera no vacía.
    resto = range(v + 2, sheet.nrows)
    h = next((r for r in resto if snake(sheet.cell_value(r, 0)) == base_key), None)
    if h is None:
        h = next(r for r in resto if any(sheet.row_values(r)))
    return meta, h


def extraer_hoja(sheet, base):
    base_key = snake(base)
    meta, h = encabezado(sheet, base_key)
    headers = sheet.row_values(h)
    primera = h + 1
    if base_key in SUBHEADER:
        sub = sheet.row_values(h + 1)
        headers = [s or t for t, s in zip(headers, sub, strict=True)]
        primera = h + 2

    claves = []
    for t in headers:
        k = snake(t)
        claves.append("clave" if k == base_key else k)

    ancho = ZFILL.get(base_key, 0)
    items = []
    for r in range(primera, sheet.nrows):
        item = {k: valor(c, k, ancho) for k, c in zip(claves, sheet.row(r), strict=True) if k}
        # filas vacías o de subencabezado (sin clave) se descartan
        if any(x is not None for x in item.values()) and item.get("clave", True) is not None:
            items.append(item)
    return meta, items


def main():
    if OUT.is_file():  # existía como archivo vacío
        OUT.unlink()
    OUT.mkdir(exist_ok=True)

    wb = xlrd.open_workbook(XLS, on_demand=True)
    grupos = defaultdict(list)  # catálogo -> hojas (CodigoPostal y Colonia vienen partidos)
    for name in wb.sheet_names():
        grupos[re.sub(r"_(Parte_)?\d+$", "", name)].append(name)

    for base, hojas in grupos.items():
        meta, items = None, []
        for name in hojas:
            m, i = extraer_hoja(wb.sheet_by_name(name), base)
            meta = meta or m
            items += i
            wb.unload_sheet(name)
        out = OUT / f"{base.lower()}.json"
        out.write_text(json.dumps({"meta": meta, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{base.lower():28} {len(items):>6}")


if __name__ == "__main__":
    main()
