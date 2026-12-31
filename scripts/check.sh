#!/bin/bash
# scripts/check.sh: lo que tiene que pasar antes de un PR.
# Corre igual en Git Bash, en Ubuntu (nube y CI) y desde un clon limpio.
set -u
cd "$(dirname "$0")/.." || exit 1

command -v uv > /dev/null || { echo "Falta uv: https://docs.astral.sh/uv/" >&2; exit 1; }

fallas=()
avisos=()
bloquea() { local n="$1"; shift; echo "== $n"; "$@" || fallas+=("$n"); }
# Si algo ya falló no avisa: on-stop.sh solo devuelve el final de la salida, y ahí tiene que verse la falla
avisa() { [ ${#fallas[@]} -eq 0 ] || return 0; local n="$1"; shift; echo "== $n (solo avisa)"; "$@" || avisos+=("$n"); }

# Versiones fijas: subir una cambia lo que se exige. La configuración va explícita para que ningún pyproject.toml la afloje
linter() { uvx ruff@0.17.8 check . --config ruff.toml --output-format concise "$@"; }
tipos() { (cd "$1" && uvx ty@1.5.0 check --config-file ../ty.toml --python .venv --output-format concise src); }

# Las pruebas de cfdi-mcp leen docs/catalogos/, que no está en git
if [ -z "$(ls -A docs/catalogos 2> /dev/null)" ]; then
  echo "== Generando docs/catalogos"
  uv run --with xlrd scripts/extract_catalogos.py > /dev/null || fallas+=("catálogos")
fi

for paquete in cfdi-mcp cfdi-agente; do
  echo "== Pruebas de $paquete"
  (cd "$paquete" && uv run pytest -q) || fallas+=("pruebas de $paquete")
done

# Después de las pruebas, que crean el .venv de cada paquete
avisa "linter" linter
for paquete in cfdi-mcp cfdi-agente; do
  avisa "tipos de $paquete" tipos "$paquete"
done
avisa "complejidad" linter --select C901  # nunca bloquea

[ ${#avisos[@]} -eq 0 ] || echo "Avisos: ${avisos[*]}"
if [ ${#fallas[@]} -gt 0 ]; then
  echo "Falló: ${fallas[*]}"
  exit 1
fi
echo "Todo pasó"
