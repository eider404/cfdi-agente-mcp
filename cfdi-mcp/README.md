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

Reconstruye desde cero los documentos, los fragmentos y los 16 catálogos. `cfdi.db` no se sube a git.

## Levantar el servidor

```bash
uv run --env-file .env python -m cfdi_mcp.servidor            # Streamable HTTP en http://127.0.0.1:8000/mcp
uv run --env-file .env python -m cfdi_mcp.servidor --stdio    # stdio
```

El servidor vectoriza las consultas con el modelo guardado en `cfdi.db`; por eso necesita `OPENAI_API_KEY`.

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
  "run", "--env-file", ".env", "python", "-m", "cfdi_mcp.servidor", "--stdio"]}}}
```

Si Claude Desktop no encuentra `uv`, usar su ruta absoluta (`which uv`).

## Herramientas

- `buscar(consulta, n=5)`: búsqueda combinada (palabras sin acentos + significado) en la sección I y los apéndices 1, 2, 3, 5 y 6 del
  Anexo 20, las preguntas frecuentes y la matriz de errores; de 1 a 20 resultados con id, documento, sección, tipo y texto
  completo. Consulta vacía = error.
- `leer_fragmento(id)`: un fragmento completo por id; id inexistente = error.
- `consultar_catalogo(catalogo, clave?, texto?)`: la entrada exacta de una clave, las que contienen un texto (sin
  acentos ni mayúsculas) o todas; máximo 50 más el total. Catálogo no cargado = error; clave inexistente = `entradas: []`.
- `listar_catalogos()`: catálogos cargados con versión, vigencia y número de entradas.

`c_TasaOCuota` no tiene clave propia: se consulta por el valor como va en el XML (`0.160000`) y devuelve las filas fijas
con ese valor y los rangos que lo contienen.

## Pruebas

```bash
uv run pytest -q
```
