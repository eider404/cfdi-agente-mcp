# cfdi-agente

Agente que responde dudas de llenado y de errores de validación del CFDI 4.0 usando solo las herramientas de
`cfdi-mcp` (`buscar`, `leer_fragmento`, `consultar_catalogo`, `listar_catalogos`). No toca `cfdi.db`.

## Configurar

```bash
cp .env.example .env    # y poner OPENAI_API_KEY
```

- `CFDI_MODELO`: nombre de modelo de Pydantic AI, `proveedor:modelo` (por omisión `openai:gpt-5.4-mini`). Para otro
  proveedor: `uv add "pydantic-ai-slim[anthropic]"` (o `google`…), su llave en `.env` y `CFDI_MODELO=anthropic:…`,
  sin tocar código.
- `CFDI_MCP_URL`: por omisión `http://127.0.0.1:8000/mcp`.

**Requisito:** `cfdi-mcp` corriendo (ver `../cfdi-mcp/README.md`, "Levantar el servidor").

## Preguntar por CLI

```bash
uv run --env-file .env python -m cfdi_agente.preguntar "¿Qué uso de CFDI pongo si compro papelería?"
```

Muestra `[tipo]`, el texto, las fuentes (sección e id de cada cita), las claves de catálogo y el aviso. Cada llamada es
independiente: ante una `repregunta`, vuelve a preguntar con la pregunta completa más el dato que faltaba.

## Claude Code (stdio)

Con `cfdi-mcp` corriendo:

```bash
claude mcp add cfdi-agente -- uv --directory /ruta/absoluta/a/fiscal-agent/cfdi-agente run --env-file .env python -m cfdi_agente.preguntar --stdio
```

## Claude Desktop (stdio)

En `claude_desktop_config.json`:

```json
{"mcpServers": {"cfdi-agente": {"command": "uv", "args": ["--directory", "/ruta/absoluta/a/fiscal-agent/cfdi-agente",
  "run", "--env-file", ".env", "python", "-m", "cfdi_agente.preguntar", "--stdio"]}}}
```

Si Claude Desktop no encuentra `uv`, usar su ruta absoluta (`which uv`).

## Herramienta

- `preguntar(pregunta)` → `{tipo, texto, citas: [{id, seccion}], claves: [{catalogo, clave}], aviso}`. `tipo` es
  `respuesta`, `repregunta` o `no_encontrado`. Pregunta vacía = error; `cfdi-mcp` caído = error con el comando
  para levantarlo.
- Antes de entregar, un validador comprueba cada cita (salió de `buscar` o `leer_fragmento` en esa ejecución) y cada
  clave (existe según `consultar_catalogo`; la de un catálogo no cargado, como `c_ClaveProdServ`, debe aparecer en un
  fragmento citado) y le pide al modelo corregir hasta 2 veces; si no lo logra, `preguntar` devuelve `no_encontrado`
  con un texto fijo.

## Pruebas

```bash
uv run pytest -q    # sin red ni cfdi-mcp
```
