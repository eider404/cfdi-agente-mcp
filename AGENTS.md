# cfdi-agente-mcp

`cfdi-mcp` y `cfdi-agente` son dos proyectos uv separados, cada uno con su `.venv` y su `uv.lock`: corre sus comandos dentro de su carpeta.

## Pruebas

- Todo junto, desde la raíz: `bash scripts/check.sh`. Es lo que tiene que pasar antes de dar algo por terminado.
- Las pruebas de cfdi-mcp leen `docs/catalogos/`, que no está en git. `check.sh` lo genera si falta; a mano es `uv run --with xlrd scripts/extract_catalogos.py` desde la raíz.
- Ninguna prueba usa red ni la API de OpenAI. Si una la necesita, el error está en la prueba.

## Lo que cuesta dinero o no se recupera

- `cfdi_mcp.ingesta` y `cfdi_agente.evaluar` llaman a la API de OpenAI y cuestan dinero, así que córrelos solo cuando te lo pida.
- La ingesta borra y reescribe `cfdi.db`. Detén el servidor antes, porque si sigue corriendo puede leer una base vacía o a medias.
- `cfdi-agente/conversaciones.db` y `registro.jsonl` tienen preguntas reales con RFC, montos y clientes. No se leen, no se borran y no salen de la máquina.
- Las llaves están en el `.env` de cada paquete. Para saber qué variables hay, lee `.env.example`.
