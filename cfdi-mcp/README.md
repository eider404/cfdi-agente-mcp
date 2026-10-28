# cfdi-mcp

Fuentes del SAT → `cfdi.db` y herramientas MCP para consultarla. El spike T-1 (granularidad y búsqueda) vive en `spike/`.

## Construir `cfdi.db`

1. Generar los catálogos JSON (`docs/catalogos/`, no se suben a git), desde la raíz del repo:

   ```bash
   uv run --with xlrd scripts/extract_catalogos.py
   ```

2. Copiar `.env.example` a `.env` y poner `OPENAI_API_KEY`. Dentro de `cfdi-mcp/`:

   ```bash
   uv run --env-file .env python -m cfdi_mcp.ingesta
   ```

Reconstruye desde cero los fragmentos y los 16 catálogos. `cfdi.db` no se sube a git.

## Levantar el servidor

```bash
uv run python -m cfdi_mcp.servidor            # Streamable HTTP en http://127.0.0.1:8000/mcp
uv run python -m cfdi_mcp.servidor --stdio    # stdio
```

Opciones: `--puerto 8000`, `--db cfdi.db` (relativo al directorio actual).

## Claude Code

Con el servidor corriendo:

```bash
claude mcp add --transport http cfdi-mcp http://127.0.0.1:8000/mcp
```

## Claude Desktop (stdio)

En `claude_desktop_config.json`:

```json
{"mcpServers": {"cfdi-mcp": {"command": "uv", "args": ["--directory", "/ruta/absoluta/a/fiscal-agent/cfdi-mcp",
  "run", "python", "-m", "cfdi_mcp.servidor", "--stdio"]}}}
```

Si Claude Desktop no encuentra `uv`, usar su ruta absoluta (`which uv`).

## Herramientas

- `consultar_catalogo(catalogo, clave?, texto?)`: la entrada exacta de una clave, las que contienen un texto (sin
  acentos ni mayúsculas) o todas; máximo 50 más el total. Catálogo no cargado = error; clave inexistente = `entradas: []`.
- `listar_catalogos()`: catálogos cargados con versión, vigencia y número de entradas.

`c_TasaOCuota` no tiene clave propia: se consulta por el valor como va en el XML (`0.160000`) y devuelve las filas fijas
con ese valor y los rangos que lo contienen.

## Pruebas

```bash
uv run pytest -q
```
