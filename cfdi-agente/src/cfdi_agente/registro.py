"""Registro JSONL local: una línea por ejecución de preguntar. Apagado salvo que CFDI_REGISTRO tenga la ruta."""
import json
import os
from dataclasses import asdict


def escribir(ejecucion) -> None:
    """Agrega la ejecución (un dataclass) como una línea JSON si CFDI_REGISTRO tiene la ruta del archivo."""
    if ruta := os.environ.get("CFDI_REGISTRO", "").strip():
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(ejecucion), ensure_ascii=False) + "\n")
