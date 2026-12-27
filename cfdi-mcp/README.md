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

Reconstruye desde cero los documentos, los fragmentos y los 25 catálogos de `docs/catalogos/` (unas 362 mil
entradas). `cfdi.db` no se sube a git.

**Detén el servidor antes de reingerir.** La ingesta borra `cfdi.db` y la vuelve a escribir (unos segundos); un
servidor que siga corriendo puede leer una base vacía o a medias en ese lapso.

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

- `buscar(consulta, n=8)`: búsqueda combinada (palabras sin acentos + significado) en la sección I y los apéndices 1, 2, 3, 5 y 6 del
  Anexo 20, las preguntas frecuentes, la matriz de errores CFDI 4.0, la guía de llenado de Pagos 2.0 (secciones I y II e
  introducción), la matriz de errores de Pagos 2.0 y la guía de llenado de Nómina 1.2 (secciones I y II,
  introducción y apéndices 1, 3 y 6: notas generales, preguntas y respuestas, y claves de percepciones, deducciones y
  otros pagos por régimen); de 1 a 20 resultados con id, documento, sección, tipo y texto completo.
  Consulta vacía = error.
- `leer_fragmento(id)`: un fragmento completo por id; id inexistente = error.
- `consultar_catalogo(catalogo, clave?, texto?)`: las entradas de una clave exacta, las que contienen un texto en su
  clave, descripción o atributos (sin acentos ni mayúsculas), las dos cosas o todas; máximo 50 más el total. Catálogo
  no cargado = error; clave inexistente = `entradas: []`.
- `listar_catalogos()`: catálogos cargados con versión, vigencia y número de entradas.

Catálogos (25, los de `docs/catalogos/`): los del comprobante (`c_UsoCFDI`, `c_RegimenFiscal`, `c_FormaPago`,
`c_MetodoPago`, `c_TipoDeComprobante`, `c_TipoRelacion`, `c_ObjetoImp`, `c_Impuesto`, `c_TipoFactor`,
`c_TasaOCuota`, `c_Exportacion`, `c_Moneda`, `c_Periodicidad`, `c_Meses`, `c_Pais`, `c_ClaveUnidad`),
`c_ClaveProdServ`, `c_CodigoPostal`, `c_Estado`, `c_Municipio`, `c_Localidad`, `c_Colonia`, `c_Aduana`,
`c_PatenteAduanal` y `c_NumPedimentoAduana`. Los propios de nómina (`c_TipoPercepcion`, `c_TipoDeduccion`…) no están:
solo hay las claves que muestra la guía. Reglas especiales:

- `c_TasaOCuota` no tiene clave propia: se consulta por el valor como va en el XML (`0.160000`) y devuelve las
  filas fijas con ese valor y los rangos que lo contienen.
- `c_Colonia`, `c_Municipio` y `c_Localidad` repiten la clave (es única con el código postal o con el estado):
  una clave devuelve todas sus filas y se acota con `texto` (`c_Colonia`, `clave="0001"`, `texto="01000"` → San
  Ángel).
- `c_NumPedimentoAduana` no tiene clave: la suya es `<ejercicio>-<aduana>-<patente>` (`2010-47-3807`), y también
  acepta el número de pedimento como va en el XML (`10  47  3807  8003832`, con o sin espacios): devuelve la fila
  de ese año, aduana y patente si el progresivo cabe en su `cantidad`. El 9.º dígito no se valida.
- `c_CodigoPostal`, `c_PatenteAduanal` y `c_NumPedimentoAduana` no traen descripción: sus datos van en los
  atributos.

## Pruebas

```bash
uv run pytest -q
```
