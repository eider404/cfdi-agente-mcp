---
name: verify
description: Comprueba un cambio de cfdi-agente-mcp corriendo de verdad el proyecto (ingesta, servidor MCP, CLI y chat) con datos de prueba. Úsala antes de hacer commit de un cambio en cfdi-mcp o cfdi-agente.
---

# Comprobar un cambio corriendo el proyecto

Primero `bash scripts/check.sh`. Las pruebas usan modelos y embeddings falsos; esto es lo que no cubren.

Todo se corre en Bash (Git Bash en Windows), sin pantalla y solo con preguntas inventadas.

## Reglas

- La ingesta, cada pregunta y cada `buscar` llaman a OpenAI y cuestan dinero. Haz las menos posibles. Si `cfdi-mcp/cfdi.db` existe y el cambio no toca la ingesta ni los parsers, reúsala.
- Nunca abras, imprimas ni copies un `.env`. No leas `conversaciones.db` ni `registro.jsonl`.
- Las pruebas no escriben en los datos reales: usa siempre la base y el registro de `verify` que ponen los comandos.

## La llave

En la nube llega en la variable `OPENAI_API_KEY`. Comprueba que existe sin mostrarla:

```bash
[ -n "${OPENAI_API_KEY:-}" ] && echo "hay llave" || echo "no hay variable"
```

En local, si no hay variable, agrega `--env-file .env` justo después de cada `uv run` de este documento que llame a OpenAI o levante un programa (ingesta, servidor, `preguntar`, chat), sin leer el archivo. Cada paquete tiene el suyo. Si no hay ni variable ni `.env`, detente y pide la llave; no inventes un resultado.

## 1. Preparar (desde la raíz)

```bash
[ -n "$(ls -A docs/catalogos 2> /dev/null)" ] || uv run --with xlrd scripts/extract_catalogos.py
(cd cfdi-mcp && uv sync) && (cd cfdi-agente && uv sync)
```

## 2. Construir cfdi.db (cuesta dinero)

Solo si no existe o el cambio toca la ingesta o los parsers. Detén antes cfdi-mcp: la ingesta borra y reescribe la base.

```bash
cd cfdi-mcp && uv run python -m cfdi_mcp.ingesta
```

Imprime los fragmentos por documento y las entradas de los 25 catálogos. Si el cambio toca los parsers, compara esos conteos con lo que esperabas.

## 3. Levantar cfdi-mcp (puerto 8000)

Si el 8000 ya responde, es un servidor que no levantaste tú: no lo detengas, pregunta.

Córrelo en segundo plano (en Claude Code, `run_in_background`):

```bash
cd cfdi-mcp && uv run python -m cfdi_mcp.servidor --puerto 8000
```

Está listo cuando `curl -s -o /dev/null http://127.0.0.1:8000/mcp` sale con 0.

**Para detenerlo** (antes de reingerir, para probar "cfdi-mcp apagado" y al terminar): detén esa tarea en segundo plano. Comprueba que el `curl` anterior ahora falla; en Windows puede quedar vivo el proceso de Python aunque `uv` haya terminado.

## 4. Probar el lado que cambió

| Cambió | Recorre |
|---|---|
| `cfdi-mcp` (ingesta, parsers) | pasos 2, 3 y 4a |
| `cfdi-mcp` (servidor, búsqueda, catálogos) | 4a |
| `cfdi_agente.agente` o `preguntar` | 4b |
| `chat`, `conversaciones`, `reescritor`, `index.html` | 4c |

### 4a. Herramientas MCP

Con cfdi-mcp levantado. Solo `buscar` cuesta. Cambia las llamadas para ejercitar lo que modificaste.

```bash
cd cfdi-agente && PYTHONIOENCODING=utf-8 uv run python - <<'EOF'
import asyncio
from pydantic_ai.mcp import MCPToolset

async def main():
    mcp = MCPToolset("http://127.0.0.1:8000/mcp")
    for nombre, args in [
        ("listar_catalogos", {}),
        ("consultar_catalogo", {"catalogo": "c_UsoCFDI", "clave": "G03"}),
        ("leer_fragmento", {"id": "anexo20:I/Receptor/UsoCFDI"}),
        ("buscar", {"consulta": "uso de CFDI para papeleria", "n": 3}),
        # Deben fallar, sin costo:
        ("leer_fragmento", {"id": "anexo20:no-existe"}),
        ("buscar", {"consulta": ""}),
    ]:
        try:
            print(nombre, args, "->", str(await mcp.direct_call_tool(nombre, args))[:300])
        except Exception as e:
            print(nombre, args, "-> ERROR", type(e).__name__, e)

asyncio.run(main())
EOF
```

Las dos últimas tienen que imprimir `ERROR`.

### 4b. CLI

```bash
cd cfdi-agente && CFDI_REGISTRO=verify-registro.jsonl uv run python -m cfdi_agente.preguntar "¿Qué uso de CFDI pongo si compro papelería?"
```

Sale `[respuesta]`, el texto, las fuentes con su id, las claves y el aviso.

Deben fallar, con código 1 y un mensaje sin traza:

```bash
cd cfdi-agente && uv run python -m cfdi_agente.preguntar "   "; echo "exit=$?"   # La pregunta está vacía
# con cfdi-mcp detenido:
cd cfdi-agente && CFDI_REGISTRO=verify-registro.jsonl uv run python -m cfdi_agente.preguntar "¿Qué es PPD?"; echo "exit=$?"   # No pude conectar
```

El segundo puede llegar a llamar al modelo antes de fallar al conectar.

### 4c. Chat (puerto 8001)

Con cfdi-mcp levantado, en segundo plano. `--db` evita abrir las conversaciones reales:

```bash
cd cfdi-agente && CFDI_REGISTRO=verify-registro.jsonl uv run python -m cfdi_agente.chat --puerto 8001 --db verify-conversaciones.db
```

Una pregunta (cuesta) y el stream SSE completo:

```bash
curl -sN http://127.0.0.1:8001/preguntar -H 'Content-Type: application/json' -d '{"pregunta": "Que uso de CFDI pongo si compro papeleria?"}'
```

Deben verse `avance`, opcionalmente `parcial`, luego `conversacion` y `respuesta`. Para un seguimiento (reescritor, `entendi`), agrega `"conversacion": <id>` al cuerpo.

Sin costo:

```bash
curl -s -w '  %{http_code}\n' 'http://127.0.0.1:8001/fragmento?id=anexo20:I/Receptor/UsoCFDI'   # 200
curl -s -w '  %{http_code}\n' http://127.0.0.1:8001/conversaciones                              # 200
# Deben fallar:
curl -sN http://127.0.0.1:8001/preguntar -H 'Content-Type: application/json' -d '{"pregunta": "  "}'   # event: error
curl -s -w '  %{http_code}\n' 'http://127.0.0.1:8001/fragmento?id=anexo20:no-existe'            # 404
curl -s -w '  %{http_code}\n' http://127.0.0.1:8001/fragmento                                   # 400
# Con cfdi-mcp detenido:
curl -s -w '  %{http_code}\n' 'http://127.0.0.1:8001/fragmento?id=anexo20:I/Receptor/UsoCFDI'   # 503
```

Si cambió `index.html`, `curl` no basta: toma una captura de http://127.0.0.1:8001 con un navegador sin pantalla. Si no hay ninguno, dilo y marca la parte visual como no comprobada.

## 5. Cerrar

Detén el chat y cfdi-mcp. Muestra los comandos que corriste y su salida (o la captura), qué caso de fallo probaste y cuántas llamadas de pago hiciste. Di también lo que no comprobaste.

Los archivos `verify-conversaciones.db` y `verify-registro.jsonl` están fuera de git y se pueden borrar.
