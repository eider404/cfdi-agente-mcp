# Seguridad

## Cómo avisar de un fallo

Usa **Report a vulnerability** en la pestaña Security de este repo: solo lo ve el dueño. No abras un issue público ni incluyas datos reales. Es un proyecto personal, sin plazo de respuesta.

## Para qué sirve este documento

Es el modelo de amenazas: qué hay que proteger, de quién y con qué. Vale mientras el programa lo use una sola persona, en un ordenador donde nadie más tiene una cuenta en uso. Si se despliega para más gente, hay que rehacerlo (ver el final).

## Qué hay que proteger, de peor a menos malo

1. **Que se publiquen las conversaciones.** `cfdi-agente/conversaciones.db` guarda cada pregunta y respuesta del chat, y `registro.jsonl`, si se enciende, cada ejecución. El programa no necesita RFC, montos ni nombres de clientes, y no los pide. Se protegen como si los tuvieran, porque nada impide escribirlos y este repo es público: lo que se sube no se puede recoger.
2. **Que se filtre una llave de OpenAI.** Están en el `.env` de cada paquete. Cuesta dinero, pero se revoca.
3. **Que se borren las conversaciones.** No hay copias.

Aparte de los datos, es grave **dar una respuesta fiscal que las fuentes del SAT no respaldan**. Los criterios están en [`REVIEW.md`](../REVIEW.md).

`cfdi.db` y `docs/catalogos/` no son secretos y se reconstruyen, aunque volver a ingerir cuesta dinero.

## De quién

- **Una web ajena** abierta en el navegador mientras el chat está levantado.
- **Un descuido**, propio o de un agente de código, que suba datos o una llave al repo.
- **El propio modelo**, cuando afirma algo que las fuentes no dicen.
- **OpenAI** recibe lo que se escribe en la pregunta, también al buscar en la documentación. En un seguimiento recibe además los turnos anteriores de esa conversación ([`reescritor.py:45`](../cfdi-agente/src/cfdi_agente/reescritor.py#L45)).
- **Otros proveedores, si se usan.** Con `CFDI_MODELO` se puede cambiar de modelo, y entonces las preguntas van a ese proveedor ([`README.md:12`](../cfdi-agente/README.md#L12)); las búsquedas siguen pasando por OpenAI. Desde Claude Code o Claude Desktop ([`:93`](../cfdi-agente/README.md#L93) y [`:101`](../cfdi-agente/README.md#L101)), la pregunta y la respuesta pasan también por Anthropic.

Mandar las preguntas a esos servicios está aceptado, con una regla para todos: **no escribas RFC ni nombres de clientes reales**. Para saber qué clave o campo usar no hacen falta.

## Qué barreras hay hoy

| Barrera | Dónde | Qué no cubre |
|---|---|---|
| El chat solo escucha en `127.0.0.1` | [`chat.py:28`](../cfdi-agente/src/cfdi_agente/chat.py#L28) y [`:136`](../cfdi-agente/src/cfdi_agente/chat.py#L136) | Las webs abiertas en este mismo ordenador |
| cfdi-mcp escucha en `127.0.0.1` y rechaza un `Host` u `Origin` ajeno | Por omisión de la librería `mcp`, en [`servidor.py:110`](../cfdi-mcp/src/cfdi_mcp/servidor.py#L110) | Ninguna prueba del repo lo fija |
| El texto del modelo y de los fragmentos se pinta con `textContent`, nunca como HTML | [`index.html:67`](../cfdi-agente/src/cfdi_agente/index.html#L67), [`:95`](../cfdi-agente/src/cfdi_agente/index.html#L95), [`:109`](../cfdi-agente/src/cfdi_agente/index.html#L109) y [`:138`](../cfdi-agente/src/cfdi_agente/index.html#L138) | Ninguna prueba del repo lo fija |
| El validador comprueba citas y claves antes de mostrar una respuesta | [`agente.py:319`](../cfdi-agente/src/cfdi_agente/agente.py#L319) | Que la cita respalde el texto, y los casos del [issue 14](https://github.com/eider404/cfdi-agente-mcp/issues/14) |
| Git ignora `.env`, `*.db`, `*.jsonl` y `evaluaciones/` | [`.gitignore:6`](../.gitignore#L6), [`:10`](../.gitignore#L10), [`:13`](../.gitignore#L13) y [`:14`](../.gitignore#L14) | `conversaciones.db-journal`, el temporal de SQLite: si el chat se corta mientras guarda, puede quedar en disco con preguntas. Tampoco un archivo con otra extensión, si se elige con `--db` o `CFDI_REGISTRO` |
| GitHub detecta secretos y frena su subida | Ajustes del repo | Un RFC o un nombre: no son secretos para GitHub |
| Claude Code tiene prohibido leer llaves y conversaciones, y pregunta antes de gastar | [`.claude/settings.json:4`](../.claude/settings.json#L4), [`:19`](../.claude/settings.json#L19) y [`:45`](../.claude/settings.json#L45) | Compara texto: un script puede no coincidir. Los hilos de Projects en la nube no reciben estas reglas |
| La CI solo puede leer el repo y fija sus acciones por commit | [`ci.yml:9`](../.github/workflows/ci.yml#L9), [`:16`](../.github/workflows/ci.yml#L16) y [`:19`](../.github/workflows/ci.yml#L19) | Una dependencia de Python maliciosa |

## Riesgo conocido, sin arreglar

**El chat no comprueba `Host` ni `Origin`.** Con peticiones directas, contesta a una pregunta con `Origin` ajeno y entrega la lista de conversaciones con un `Host` ajeno. Una web abierta en el navegador podría hacerle preguntas que paga el dueño y, con un truco de DNS, quizá leer conversaciones. No se ha probado desde un navegador, que podría frenar parte. Mientras no se arregle, cierra el chat cuando no lo uses.

## Qué no nos preocupa

- **Otro programa en este ordenador, o alguien con la cuenta del dueño abierta.** Ya puede leer los archivos directamente. Con otra cuenta en uso esto no valdría: el chat no pide acceso y respondería también a esa persona.
- **Alguien en la red local.** Nada escucha fuera de `127.0.0.1`.
- **Que se lea el código o la documentación del SAT.** Son públicos.
- **Instrucciones escondidas en los fragmentos.** Salen de archivos del repo, que solo cambian con un PR.

## Qué queda por decidir

- Cuánto tiempo guardan OpenAI y los demás proveedores lo que reciben: `TBD`.
- Si la cuenta de OpenAI tiene un límite de gasto: `TBD`.
- **Antes de desplegarlo para más gente** hace falta, como mínimo: acceso con cuenta, conversaciones separadas por persona, un límite de gasto por persona, rechazar peticiones de otras webs y avisar de qué se guarda y qué va a OpenAI. Hoy no existe nada de eso.
