# cfdi-agente-mcp

`cfdi-mcp` y `cfdi-agente` son dos proyectos uv separados, cada uno con su `.venv` y su `uv.lock`: corre sus comandos dentro de su carpeta.

## Pruebas

- Las pruebas se corren en cada paquete: `uv run pytest -q` dentro de `cfdi-mcp/` y dentro de `cfdi-agente/`. Las dos tienen que pasar antes de dar algo por terminado.
- Las pruebas de cfdi-mcp leen `docs/catalogos/`, que no está en git. Si falta, genéralo desde la raíz con `uv run --with xlrd scripts/extract_catalogos.py`.
- Ninguna prueba usa red ni la API de OpenAI. Si una la necesita, el error está en la prueba.

## Lo que cuesta dinero o no se recupera

- Todo esto llama a la API de OpenAI y cuesta dinero, así que córrelo solo cuando te lo pida: `cfdi_mcp.ingesta`, `cfdi_agente.evaluar`, `cfdi_agente.preguntar`, los scripts de `spike/`, y cada pregunta en `cfdi_agente.chat` o llamada a `buscar` del servidor MCP. Levantar el chat o el servidor no cuesta.
- La ingesta borra y reescribe `cfdi.db`. Detén el servidor antes, porque si sigue corriendo puede leer una base vacía o a medias.
- `cfdi-agente/conversaciones.db` y `registro.jsonl` tienen preguntas reales con RFC, montos y clientes. No se leen, no se borran y no salen de la máquina.
- Las llaves están en el `.env` de cada paquete. Para saber qué variables hay, lee `.env.example`.
