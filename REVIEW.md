# Instrucciones de revisión

En este repo, un fallo grave es que alguien reciba una respuesta fiscal que las fuentes del SAT no respaldan: una cita que no dice eso, una clave que no existe en su catálogo, o una respuesta inventada cuando tocaba `no_encontrado`. También lo es que una pregunta real, con RFC, montos o clientes, salga de la máquina o quede en un log por una vía nueva. Las previstas son la llamada al modelo y a los embeddings de OpenAI, `conversaciones.db` y el registro opcional de `CFDI_REGISTRO`, los dos últimos locales y fuera de git. Eso siempre es Important.

- Toda afirmación sobre el comportamiento lleva archivo y línea como evidencia.
- Si un error es parte de un patrón, dilo, para arreglar todos los casos.
- Si cambia un parser o la ingesta, comprueba que los ids y el orden de los fragmentos que ya existían no cambian: `preguntas.yaml` y las conversaciones guardadas los citan.
- Si cambia el prompt o el validador de `agente.py`, comprueba que lo que está fuera de alcance sigue saliendo como `no_encontrado`.
- Si cambia `index.html`, el texto del modelo y de los fragmentos se pinta con `textContent`, nunca como HTML.
- Una prueba que usa red o la API de OpenAI es un error de la prueba.
- Omite `uv.lock`, `docs/fuentes/`, `docs/originales/` y lo que ya comprueba la CI.
- Estilo y nombres son Nit. Reporta cinco como máximo.
- Un error que ya estaba antes del PR es Pre-existing: va a un issue, no a este PR.
- Tres rondas como máximo. Lee primero los comentarios que ya tiene el PR: no repitas lo publicado ni lo cerrado y, desde la segunda ronda, mira solo los commits nuevos. Si en la tercera queda algo Important, di que hay que replantear el enfoque.
- Si el PR toca lo que decide qué pasa (`.github/`, `.claude/`, `scripts/`, `ruff.toml`, `ty.toml`, `REVIEW.md`, `AGENTS.md`, `CLAUDE.md`, `tests/aceptacion/`, `cfdi-mcp/tests/conftest.py` o un `pyproject.toml`), dilo al principio: es de riesgo alto.
- Un `noqa` o un `ty: ignore` nuevo lleva su motivo al lado. Si no lo lleva, repórtalo.
