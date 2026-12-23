#!/bin/bash
# scripts/check.sh: lo que tiene que pasar antes de un PR.
# Corre igual en Git Bash, en Ubuntu (nube y CI) y desde un clon limpio.
set -u
cd "$(dirname "$0")/.." || exit 1

command -v uv > /dev/null || { echo "Falta uv: https://docs.astral.sh/uv/" >&2; exit 1; }

fallas=()

# Las pruebas de cfdi-mcp leen docs/catalogos/, que no está en git
if [ -z "$(ls -A docs/catalogos 2> /dev/null)" ]; then
  echo "== Generando docs/catalogos"
  uv run --with xlrd scripts/extract_catalogos.py > /dev/null || fallas+=("catálogos")
fi

for paquete in cfdi-mcp cfdi-agente; do
  echo "== Pruebas de $paquete"
  (cd "$paquete" && uv run pytest -q) || fallas+=("pruebas de $paquete")
done

if [ ${#fallas[@]} -gt 0 ]; then
  echo "Falló: ${fallas[*]}"
  exit 1
fi
echo "Todo pasó"
