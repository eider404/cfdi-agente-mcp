# cfdi-agente-mcp

`cfdi-mcp` y `cfdi-agente` son dos proyectos uv separados, cada uno con su `.venv` y su `uv.lock`: corre sus comandos dentro de su carpeta.

## Pruebas

- Antes de dar algo por terminado tiene que pasar `bash scripts/check.sh` desde la raíz: genera `docs/catalogos/` si falta y corre las pruebas de los dos paquetes. Para un solo paquete, `uv run pytest -q` dentro de su carpeta.
- Las pruebas de cfdi-mcp leen `docs/catalogos/`, que no está en git. Si falta, genéralo desde la raíz con `uv run --with xlrd scripts/extract_catalogos.py`.
- Ninguna prueba usa red ni la API de OpenAI. Si una la necesita, el error está en la prueba.

## Lo que cuesta dinero o no se recupera

- Todo esto llama a la API de OpenAI y cuesta dinero, así que córrelo solo cuando te lo pida: `cfdi_mcp.ingesta`, `cfdi_agente.evaluar`, `cfdi_agente.preguntar`, los scripts de `spike/`, y cada pregunta en `cfdi_agente.chat` o llamada a `buscar` del servidor MCP. Levantar el chat o el servidor no cuesta.
- La ingesta borra y reescribe `cfdi.db`. Detén el servidor antes, porque si sigue corriendo puede leer una base vacía o a medias.
- `cfdi-agente/conversaciones.db` y `registro.jsonl` tienen preguntas reales con RFC, montos y clientes. No se leen, no se borran y no salen de la máquina.
- Las llaves están en el `.env` de cada paquete. Para saber qué variables hay, lee `.env.example`.

## Encargos largos

- El modelo de amenazas está en `docs/SECURITY.md`. El repo es público: ni RFC, ni montos, ni clientes reales en commits, PR o issues.
- Lo acordado está en `SPEC.md`. Si tienes que apartarte, toma la opción más segura y anótala en `implementation-notes.md`. Los dos se borran en el último commit antes del merge; lo importante pasa al PR.
- Los tests de `tests/aceptacion/` están aprobados. Si uno parece equivocado, para y dilo. Los nuevos se proponen en `tests/propuesta/` y los mueve eider404.
- El PR trae la salida de lo que corriste, lo que no comprobaste, las decisiones, el riesgo (bajo, medio o alto) y cómo revertirlo.
- El merge lo hace eider404. Si tras tres rondas de revisión queda algo importante, para y propone otro enfoque.

## Commits y PR

- El único autor es el dueño del repo. No agregues `Co-authored-by`, enlaces de sesión ni menciones a Claude en commits o PR, y no cambies la identidad de git para firmar como Claude.
