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
- `CFDI_RAZONAMIENTO`: nivel de razonamiento (`thinking` de Pydantic AI: `low`, `medium`, `high`…; por omisión
  `medium`). Vacío = el que traiga el modelo; `gpt-5.4-mini` no razona si no se le pide.
- `CFDI_MCP_URL`: por omisión `http://127.0.0.1:8000/mcp`.
- `CFDI_REGISTRO`: ruta de un JSONL local (p. ej. `registro.jsonl`); vacía = no se registra nada. Si su carpeta
  no existe, se crea. Nunca sale de la máquina y está fuera de git.

**Requisito:** `cfdi-mcp` corriendo (ver `../cfdi-mcp/README.md`, "Levantar el servidor").

## Preguntar por CLI

```bash
uv run --env-file .env python -m cfdi_agente.preguntar "¿Qué uso de CFDI pongo si compro papelería?"
```

Muestra `[tipo]`, el texto, las fuentes (sección e id de cada cita), las claves de catálogo y el aviso. Cada llamada es
independiente: ante una `repregunta`, vuelve a preguntar con la pregunta completa más el dato que faltaba.

## Chat (navegador)

Con cfdi-mcp corriendo:

```bash
uv run --env-file .env python -m cfdi_agente.chat   # --puerto para otro que no sea 8001, --db para otra base
```

y abrir <http://127.0.0.1:8001>. Solo escucha en `127.0.0.1`.

Las conversaciones aparecen en la barra lateral: se puede abrir una anterior (con sus respuestas guardadas) y seguir
preguntando. En un seguimiento ("¿y para persona moral?") un reescritor convierte lo que escribiste en una pregunta
completa y el agente responde esa; cuando cambia, se ve "Entendí: …". Un seguimiento cuesta una llamada más al modelo
(≈ US$0.0005).

El texto de la respuesta aparece mientras se genera, cuando sus citas y claves ya pasaron la revisión. Las citas, las
claves y el aviso aparecen con la respuesta completa. Si la respuesta cita un fragmento que habla del subsidio para el
empleo sin dar una de sus claves, el texto espera hasta que lo nombre, para que su aviso (ver "Herramienta") no aparezca
a media lectura; si no lo nombra, aparece completa al final.

Se guardan en `conversaciones.db`, en el directorio desde donde se corre (`cfdi-agente/`); `--db` para otra ruta.
**Para empezar de cero, borrar el archivo.** Trae lo que escribiste (RFC, montos, clientes): se queda en la máquina y
fuera de git (`*.db`), como `registro.jsonl`.

### Contrato para el JS

- `GET /` → la página (`src/cfdi_agente/index.html`).
- `POST /preguntar`, cuerpo JSON `{"pregunta": "…", "conversacion": <id> | null}` (sin `conversacion` o `null` =
  conversación nueva) → `text/event-stream`. Bloques separados por una línea en blanco,
  con líneas `event: <nombre>` y `data: <JSON>` separadas por `\n`. Las líneas que empiezan con `:` son pings (cada
  15 s): ignorarlas. Se lee con `fetch` + `response.body.getReader()` + `TextDecoder` (EventSource solo hace GET).
- Eventos:
  - `avance` → `{"mensaje": "…"}`, cero o más. Mensajes posibles: "Entendiendo tu pregunta…" (solo en un
    seguimiento, mientras corre el reescritor), "Buscando en la documentación…", "Leyendo un
    fragmento…", "Consultando c_UsoCFDI…" (o "Consultando un catálogo…"), "Revisando qué catálogos hay…", "Revisando
    citas y claves…". Ningún `avance` trae texto, citas ni claves.
  - `entendi` → `{"pregunta": "…"}`: la pregunta completa de un seguimiento, solo si difiere de lo escrito.
  - `parcial` → `{"texto": "…"}`, cero o más: el texto acumulado hasta ese momento (reemplazar, no concatenar). Solo
    llega si las citas y claves de ese intento ya pasaron la revisión, y nunca trae citas ni claves. Si el modelo
    entrega `texto` antes que las listas, no llega ninguno y la respuesta aparece completa. Un reintento puede volver
    a empezar el texto; en nómina, también a media frase: si el texto da una clave que no está en `claves`, dejan de
    llegar `parcial` y ese intento se rechaza. Si trata del subsidio para el empleo, trae su aviso desde el primero.
    No se guarda.
  - `conversacion` → `{"id", "numero"}`: el turno ya se guardó; llega justo antes de `respuesta`.
  - `respuesta` → `{"tipo", "texto", "citas": [{"id", "seccion"}], "claves": [{"catalogo", "clave"}], "aviso"}`, una
    vez, al final; reemplaza el texto parcial; `seccion` puede ser `null`.
  - `error` → `{"mensaje"}`, una vez, al final (pregunta vacía, conversación inexistente, cfdi-mcp caído, falla del
    reescritor, del modelo o de la API). Quita el texto parcial. Un turno con `error` no se guarda.
  - Después de `respuesta` o `error` el stream se cierra.
  - Orden en un seguimiento: `avance` "Entendiendo tu pregunta…" → `entendi` (si difiere) → `avance`… →
    `parcial`… → `conversacion` → `respuesta`. En el primer turno, sin los dos primeros.
- `GET /conversaciones` → `[{"id", "titulo", "creada", "actualizada"}]`, la más reciente primero; `titulo` es la
  primera pregunta.
- `GET /conversaciones/<id>` → `{"id", "titulo", "creada", "actualizada", "turnos": [{"numero", "pregunta",
  "completa", "respuesta", "fecha"}]}` (`pregunta` como se escribió, `completa` la que respondió el agente,
  `respuesta` con la forma del evento `respuesta`); 404 `{"error"}` si no existe.
- `GET /fragmento?id=<id>` (id con `encodeURIComponent`) → 200 `{"id", "documento", "seccion", "texto"}`; 404
  `{"error"}` si el id no existe; 400 sin id; 503 si cfdi-mcp está caído.
- Pintar todo con `textContent` (texto del modelo y de los fragmentos), nunca como HTML. Copiar con
  `navigator.clipboard.writeText` (funciona en `127.0.0.1`).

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
- Si la respuesta es del recibo de nómina y trata del subsidio para el empleo, el código antepone a `texto` un aviso
  fijo (`AVISO_SUBSIDIO`), seguido de una línea en blanco: la guía del SAT se refiere al decreto de 2013 y desde el 1 de
  mayo de 2024 aplica otro. Se activa con las claves 002, 007 y 008 de `c_TipoOtroPago` y 071 y 107 de
  `c_TipoDeduccion`, o si el texto nombra ese subsidio. Se agrega después de validar y sale igual en la CLI, por MCP y en el chat.
- Antes de entregar, un validador comprueba cada cita (salió de `buscar` o `leer_fragmento` en esa ejecución) y cada
  clave (existe según `consultar_catalogo`; la de un catálogo no cargado, como `c_TipoCadenaPago`, debe aparecer en un
  fragmento citado) y le pide al modelo corregir hasta 2 veces; si no lo logra, `preguntar` devuelve `no_encontrado`
  con un texto fijo. La guía de Nómina 1.2 solo se puede citar si la pregunta es del recibo de nómina, y una clave de un
  catálogo de nómina (`c_TipoPercepcion`…) solo pasa si un fragmento citado la da como clave de ese catálogo.

## Registro

Con `CFDI_REGISTRO`, cada ejecución de `preguntar` (CLI, MCP o runner) agrega una línea JSON con `fecha`, `pregunta`,
`modelo`, `herramientas` (`[{nombre, args}]` que llamó el modelo), `recuperados` (ids de `buscar`/`leer_fragmento`),
`rechazos` (lo que contestó el validador), `verificada`, `respuesta` y `tokens` (`{entrada, salida, pedidos}`). Las
ejecuciones del chat también se registran (pasan por `ejecutar`); en un seguimiento se registra la pregunta completa
(la que respondió el agente) y la relación con lo escrito queda en `conversaciones.db`. Las
ejecuciones que fallan con excepción (`cfdi-mcp` caído, error de la API) no se registran.

## Evaluar

Con `cfdi-mcp` corriendo:

```bash
uv run --env-file .env python -m cfdi_agente.evaluar [--ids 3,7,12]
CFDI_REGISTRO=registro.jsonl uv run --env-file .env python -m cfdi_agente.evaluar    # guarda también los tokens
```

Responde `../preguntas.yaml` en orden y escribe, pregunta por pregunta, `evaluaciones/<AAAA-MM-DD-HHMMSS>.md`
(uno por corrida; dos corridas en el mismo minuto no se pisan; fuera de git). Cada sección trae dos marcas de
diagnóstico, no un puntaje:

- `recuperado`: `sí` si `buscar` o `leer_fragmento` devolvieron algún id esperado; `no` si ninguno; `—` si no espera
  ninguno.
- `validador`: `sí` si se aceptó la salida (con los rechazos previos, si hubo); `no` si se agotaron los intentos.

Y una línea `Revisión: [ ] pasa  [ ] falla` para el autor. Una excepción detiene la corrida; lo ya escrito queda.

## Pruebas

```bash
uv run pytest -q    # sin red ni cfdi-mcp
```
