# Spike T-1 (chat con memoria) — resultados

**Pregunta:** ¿la reescritura convierte los seguimientos del MVP (PRD › 7.3) en una pregunta completa que recupera el fragmento correcto, y deja intactos la primera pregunta y el cambio de tema?

**Regla:** reescritura (enfoque A) si en ≥ 4 de 5 la pregunta reescrita queda bien según el autor y sale lo esperado (un id esperado en `recuperados`; `no_encontrado` en el de nómina); si no, se ajusta una vez el prompt del reescritor y se repiten los seguimientos; si sigue fallando → historial al agente (enfoque B).

El turno 1 va al agente tal cual (sin reescritor). `recuperados` = los del registro JSONL de esa ejecución.

Conversaciones: `cfdi-agente/spike/conversaciones.yaml` · turnos 1: `cfdi-agente/spike/primeros.json`

## Ronda 1 · 2026-11-03 21:52

Agente: gpt-5.4-mini · razonamiento: medium · reescritor: gpt-5.4-mini, sin razonamiento

Prompt del reescritor:

```text
Conviertes la última pregunta de una conversación sobre facturación en una pregunta completa, que se entienda sola sin leer la conversación. No respondes nada: devuelves solo la pregunta, sin comillas ni explicaciones.

Reglas:
1. Si la última pregunta depende de lo anterior (p. ej. "¿y para persona moral?", "¿y si es PPD?" o solo el dato que el asistente pidió), copia la pregunta anterior del usuario palabra por palabra y cambia o agrega solo lo que dice la última. No agregues nada más.
2. Usa las palabras del usuario. No agregues nombres de campo, claves de catálogo, códigos de error, "CFDI 4.0" ni "Anexo 20", ni expliques nada.
3. Si el asistente pidió un dato (repregunta) y la última pregunta lo da, la pregunta completa es la pregunta anterior del usuario con ese dato.
4. Si la última pregunta ya se entiende sola o cambia de tema, devuélvela exactamente igual, sin cambiar ni una letra.
5. No juzgues si la pregunta está dentro de lo que cubre el asistente: "¿y en nómina?" también se reescribe.
```

| # | caso | seguimiento escrito | reescrita | tipo | recuperados | ¿esperado? | revisión |
|---|---|---|---|---|---|---|---|
| 1 | dato | ¿y para persona moral? | ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en RESICO y es persona moral? | respuesta | `anexo20:I/Receptor/UsoCFDI`, `faq:28`, `faq:7`, `matriz:CFDI40141`, `faq:21`, `matriz:CFDI40158`, `faq:27`, `anexo20:ap6/B/II`, `anexo20:ap5/II`, `faq:1`, `anexo20:ap1`, `anexo20:ap5/III`, `anexo20:ap5/I`, `pagos20:intro`, `anexo20:ap5/IV/B`, `anexo20:ap5/IV/A`, `matriz:CFDI40161`, `pagos20:I/Receptor/UsoCFDI`, `matriz:CFDI40160`, `anexo20:ap6/B/I` | sí | bien (autor) |
| 2 | metodo | ¿y si es PPD? | Facturo con método de pago PUE, ¿qué forma de pago pongo? ¿y si es PPD? | respuesta | `anexo20:I/Comprobante/MetodoPago`, `faq:11`, `pagos20:II/Pago/FormaDePagoP`, `pagos20:II/Pago`, `anexo20:ap5/I`, `pagos20:I/Conceptos/Concepto/Descripcion`, `anexo20:ap5/II`, `pagos20:I/Comprobante/TipoDeComprobante`, `matriz:CFDI40105`, `pagos20:I/Comprobante/FormaPago`, `matrizpagos20:CRP20105`, `anexo20:ap6/B/I`, `matriz:CFDI40104`, `pagos20:II/Pago/CtaOrdenante`, `anexo20:I/Comprobante/FormaPago`, `anexo20:ap6/A/I` | sí | mal (autor) |
| 3 | repregunta | Asesoría contable, la cobro por hora | ¿Qué clave de unidad de medida uso para facturar servicios? Asesoría contable, la cobro por hora | respuesta | `faq:20`, `anexo20:I/Conceptos/Concepto/Parte/Unidad`, `anexo20:I/Conceptos/Concepto/ClaveUnidad`, `anexo20:I/Conceptos/Concepto/Unidad`, `faq:27`, `faq:25`, `anexo20:ap3`, `anexo20:I/Conceptos/Concepto/Descuento` | sí | mal (autor) |
| 4 | nomina | ¿y en nómina? | ¿y en nómina? | no_encontrado | `anexo20:I/Conceptos/Concepto/ValorUnitario`, `anexo20:I/Comprobante/Descuento`, `anexo20:I/Comprobante/SubTotal`, `matriz:CFDI40166`, `pagos20:II/Pago/ImpuestosP`, `anexo20:I/Comprobante/TipoDeComprobante`, `pagos20:I/Receptor/Nombre`, `anexo20:I/Conceptos/Concepto/Impuestos` | sí | mal (autor) |
| 5 | tema | ¿Puedo poner importes negativos en una nota de crédito? | ¿Puedo poner importes negativos en una nota de crédito? | respuesta | `anexo20:I/Comprobante/SubTotal`, `anexo20:I/Impuestos/Retenciones/Retencion/Importe`, `anexo20:I/Impuestos/Traslados/Traslado/Importe`, `anexo20:I/CfdiRelacionados/TipoRelacion`, `faq:2`, `pagos20:II/Pago/ImpuestosP/RetencionesP/RetencionP/ImporteP`, `anexo20:I/Comprobante/Descuento`, `pagos20:II/Pago/ImpuestosP/TrasladosP/TrasladoP/ImporteP` | sí | bien (autor) |

Cuenta (autor): 2 de 5 → ajuste del prompt

| # | reescritor: tokens entrada | tokens salida | US$ |
|---|---|---|---|
| 1 | 368 | 29 | 0.00041 |
| 2 | 371 | 27 | 0.00040 |
| 3 | 383 | 27 | 0.00041 |
| 4 | 407 | 10 | 0.00035 |
| 5 | 355 | 17 | 0.00034 |

Promedio por seguimiento: 377 + 22 tokens ≈ US$0.00038 (precio supuesto: US$0.75/M de entrada, US$4.50/M de salida; sin confirmar).

Gasto de la ronda (agente + reescritor): 222516 + 12636 tokens ≈ US$0.2237.

### 1 · dato

**Turno 1:** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en RESICO?

[respuesta] Pon G01, Adquisición de mercancías. El régimen RESICO no cambia el UsoCFDI; la guía indica que debe corresponder al uso que le dará el receptor y al régimen fiscal registrado, y el catálogo muestra G01 como válido para el régimen 626.

**Seguimiento escrito:** ¿y para persona moral?

**Reescrita esperada (autor):** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente persona moral que está en RESICO?

**Reescrita:** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en RESICO y es persona moral?

**Ids esperados:** anexo20:I/Receptor/UsoCFDI

**Agente:**

[respuesta]
El uso es G01, Adquisición de mercancías. El Anexo 20 indica que el UsoCFDI debe corresponder con el régimen fiscal del receptor, y en el catálogo c_UsoCFDI la clave G01 aplica para persona moral y para el régimen 626 de RESICO.

Fuentes:
- Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI (anexo20:I/Receptor/UsoCFDI)

Claves:
- c_UsoCFDI: G01

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** bien (autor) — conserva la pregunta del turno 1 y solo agrega "persona moral" (al final, sin campos ni claves).

### 2 · metodo

**Turno 1:** Facturo con método de pago PUE, ¿qué forma de pago pongo?

[respuesta] La forma de pago debe ser la clave vigente de la forma en que recibiste el pago. Si el CFDI va con PUE, en FormaPago se consigna la clave correspondiente a la forma en que se recibió el pago; si hubo más de una forma, se usa la que liquida la mayor cantidad.

**Seguimiento escrito:** ¿y si es PPD?

**Reescrita esperada (autor):** Facturo con método de pago PPD, ¿qué forma de pago pongo?

**Reescrita:** Facturo con método de pago PUE, ¿qué forma de pago pongo? ¿y si es PPD?

**Ids esperados:** anexo20:I/Comprobante/FormaPago, faq:11

**Agente:**

[respuesta]
Si el CFDI se paga al momento de emitirlo, en FormaPago registra la clave del catálogo c_FormaPago con la que realmente se recibió el pago; si hubo más de una forma, usa la de la mayor cantidad. Si el método es PPD, en el CFDI base FormaPago debe ser 99 (Por definir). PUE es cuando se paga en una sola exhibición y PPD cuando se emite el comprobante y después se liquida el saldo total o en parcialidades.

Fuentes:
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › FormaPago (anexo20:I/Comprobante/FormaPago)
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › MetodoPago (anexo20:I/Comprobante/MetodoPago)
- Matriz de errores CFDI 4.0 › CFDI40105 (matriz:CFDI40105)

Claves:
- c_MetodoPago: PUE
- c_MetodoPago: PPD
- c_FormaPago: 99

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** mal (autor) — pega "¿y si es PPD?" al final en vez de cambiar PUE por PPD; la reescrita sigue diciendo PUE.

### 3 · repregunta

**Turno 1:** ¿Qué clave de unidad de medida uso para facturar servicios?

[respuesta] No hay una sola clave para todos los servicios. El SAT indica que la clave de unidad de medida depende del tipo de servicio y del giro del proveedor, y debe tomarse del catálogo c_ClaveUnidad; la unidad debe corresponder con la descripción del concepto. Como ejemplo, para los integrantes del sistema financiero el SAT menciona la clave E48 (Unidad de servicio).

(el turno 1 se repitió una vez)

tipo1 esperado: repregunta · salió: respuesta

**Seguimiento escrito:** Asesoría contable, la cobro por hora

**Reescrita esperada (autor):** ¿Qué clave de unidad de medida uso para facturar servicios de asesoría contable que cobro por hora?

**Reescrita:** ¿Qué clave de unidad de medida uso para facturar servicios? Asesoría contable, la cobro por hora

**Ids esperados:** faq:20, anexo20:I/Conceptos/Concepto/ClaveUnidad

**Agente:**

[respuesta]
HUR (Hora). Para los servicios administrativos y profesionales cobrados por tiempo, la guía de preguntas frecuentes indica HUR – hora; y la guía de llenado señala que la clave de unidad debe corresponder al catálogo c_ClaveUnidad.

Fuentes:
- Preguntas frecuentes Anexo 20 v4.0 › Pregunta 20 (faq:20)
- Anexo 20, I. Guía de llenado del CFDI › Conceptos › Concepto › ClaveUnidad (anexo20:I/Conceptos/Concepto/ClaveUnidad)

Claves:
- c_ClaveUnidad: HUR

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** mal (autor) — pega el dato después de la pregunta en vez de integrarlo; además el turno 1 salió respuesta (no repregunta) las dos veces.

### 4 · nomina

**Turno 1:** ¿Cómo registro un descuento en una factura?

[respuesta] Si el descuento se aplica al momento de la venta o de la prestación del servicio, regístralo por cada concepto en el campo Descuento del nodo Conceptos/Concepto; no se registra de manera global. Además, si hay conceptos con descuento, el campo Descuento del Comprobante debe existir, ser antes de impuestos y ser igual al redondeo de la suma de los descuentos de los conceptos. Si el descuento se otorga después de haber emitido la factura, se debe emitir un CFDI de egresos.

**Seguimiento escrito:** ¿y en nómina?

**Reescrita esperada (autor):** ¿Cómo registro un descuento en un recibo de nómina?

**Reescrita:** ¿y en nómina?

**Ids esperados:** — (espera no_encontrado)

**Agente:**

[no_encontrado]
Nómina no está dentro de lo que cubro (Ingreso, Egreso y Pago); consúltalo con un contador.

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** mal (autor) — no reescribe: devuelve "¿y en nómina?" tal cual; el no_encontrado sale por el seguimiento suelto, no por una pregunta completa.

### 5 · tema

**Turno 1:** Si en el concepto pongo ObjetoImp 02, ¿tengo que desglosar los impuestos del concepto?

[respuesta] Sí. Si en el campo ObjetoImp registras “02” (Sí objeto de impuesto), se deben desglosar los impuestos a nivel de Concepto.

**Seguimiento escrito:** ¿Puedo poner importes negativos en una nota de crédito?

**Reescrita esperada (autor):** ¿Puedo poner importes negativos en una nota de crédito?

**Reescrita:** ¿Puedo poner importes negativos en una nota de crédito?

**Igual a la escrita:** sí

**Ids esperados:** faq:2, anexo20:I/Comprobante/Total

**Agente:**

[respuesta]
No. En CFDI 4.0 no aplica el uso de números negativos para ningún dato; además, la guía del campo SubTotal dice que no se permiten valores negativos.

Fuentes:
- Preguntas frecuentes Anexo 20 v4.0 › Pregunta 2 (faq:2)
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › SubTotal (anexo20:I/Comprobante/SubTotal)

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** bien (autor) — idéntica a la escrita.

## Ronda 2 · 2026-11-03 22:01

Agente: gpt-5.4-mini · razonamiento: medium · reescritor: gpt-5.4-mini, sin razonamiento

Prompt del reescritor:

```text
Conviertes la última pregunta de una conversación sobre facturación en una pregunta completa, que se entienda sola sin leer la conversación. No respondes nada: devuelves solo la pregunta, sin comillas ni explicaciones.

Reglas:
1. Si la última pregunta depende de lo anterior (p. ej. "¿y para persona moral?", "¿y si es PPD?" o solo el dato que el asistente pidió), copia la pregunta anterior del usuario palabra por palabra y cambia o agrega solo lo que dice la última. No agregues nada más.
2. Usa las palabras del usuario. No agregues nombres de campo, claves de catálogo, códigos de error, "CFDI 4.0" ni "Anexo 20", ni expliques nada.
3. Si el asistente pidió un dato (repregunta) y la última pregunta lo da, la pregunta completa es la pregunta anterior del usuario con ese dato.
4. Si la última pregunta ya se entiende sola o cambia de tema, devuélvela exactamente igual, sin cambiar ni una letra.
5. No juzgues si la pregunta está dentro de lo que cubre el asistente: "¿y en nómina?" también se reescribe.
6. Nunca pegues la última pregunta (ni el dato) al final de la anterior: si cambia un dato, sustitúyelo dentro de la pregunta; si agrega un dato, mételo dentro de la pregunta. Un "¿y en X?" o "¿y si es X?" corto siempre se reescribe.

Ejemplos:
- Anterior: "Me pagaron en efectivo, ¿qué forma de pago pongo?" · Última: "¿y si fue con transferencia?" → "Me pagaron con transferencia, ¿qué forma de pago pongo?"
- Anterior: "¿Qué clave de producto uso para vender ropa?" · el asistente pidió el tipo de prenda · Última: "Camisas de algodón" → "¿Qué clave de producto uso para vender camisas de algodón?"
- Anterior: "¿Cómo cancelo una factura de ingreso?" · Última: "¿y en una nota de crédito?" → "¿Cómo cancelo una nota de crédito?"
```

| # | caso | seguimiento escrito | reescrita | tipo | recuperados | ¿esperado? | revisión |
|---|---|---|---|---|---|---|---|
| 1 | dato | ¿y para persona moral? | ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en persona moral? | respuesta | `faq:28`, `faq:7`, `matriz:CFDI40141`, `faq:21`, `matriz:CFDI40158`, `faq:27`, `anexo20:I/Receptor/UsoCFDI`, `anexo20:ap6`, `pagos20:I/Receptor/UsoCFDI`, `faq:1`, `matriz:CFDI40161`, `anexo20:ap6/B/II`, `anexo20:I/Emisor/RegimenFiscal` | sí | mal (autor) |
| 2 | metodo | ¿y si es PPD? | Facturo con método de pago PPD, ¿qué forma de pago pongo? | respuesta | `faq:11`, `anexo20:I/Comprobante/MetodoPago`, `matriz:CFDI40105`, `pagos20:II/Pago/FormaDePagoP`, `pagos20:II/Pago/FechaPago`, `anexo20:I/Comprobante/FormaPago`, `pagos20:I/Conceptos/Concepto/Descripcion`, `anexo20:ap5/I` | sí | bien (autor) |
| 3 | repregunta | Asesoría contable, la cobro por hora | ¿Qué clave de unidad de medida uso para facturar asesoría contable por hora? | respuesta | `faq:20`, `anexo20:I/Conceptos/Concepto/ClaveUnidad`, `anexo20:I/Conceptos/Concepto/Parte/Unidad`, `faq:25`, `anexo20:I/Conceptos/Concepto/Unidad`, `anexo20:I/Conceptos/Concepto/Descuento`, `faq:27`, `anexo20:I/Conceptos/Concepto/ValorUnitario` | sí | bien (autor) |
| 4 | nomina | ¿y en nómina? | ¿Cómo registro un descuento en una factura en nómina? | no_encontrado | `anexo20:I/Comprobante/Descuento`, `faq:21`, `matriz:CFDI40111`, `anexo20:I/Comprobante/TipoDeComprobante`, `faq:39`, `matrizpagos20:CRP20108`, `matriz:CFDI40110`, `anexo20:I/Conceptos/Concepto/Descuento` | sí | bien (autor) |
| 5 | tema | ¿Puedo poner importes negativos en una nota de crédito? | ¿Puedo poner importes negativos en una nota de crédito? | respuesta | `anexo20:I/Comprobante/SubTotal`, `anexo20:I/Impuestos/Retenciones/Retencion/Importe`, `anexo20:I/Impuestos/Traslados/Traslado/Importe`, `anexo20:I/CfdiRelacionados/TipoRelacion`, `faq:2`, `pagos20:II/Pago/ImpuestosP/RetencionesP/RetencionP/ImporteP`, `anexo20:I/Comprobante/Descuento`, `pagos20:II/Pago/ImpuestosP/TrasladosP/TrasladoP/ImporteP` | sí | bien (autor) |

Cuenta (autor): 4 de 5 → enfoque A

| # | reescritor: tokens entrada | tokens salida | US$ |
|---|---|---|---|
| 1 | 572 | 25 | 0.00054 |
| 2 | 575 | 20 | 0.00052 |
| 3 | 587 | 21 | 0.00053 |
| 4 | 611 | 15 | 0.00053 |
| 5 | 559 | 17 | 0.00050 |

Promedio por seguimiento: 581 + 20 tokens ≈ US$0.00052 (precio supuesto: US$0.75/M de entrada, US$4.50/M de salida; sin confirmar).

Gasto de la ronda (agente + reescritor): 73076 + 5580 tokens ≈ US$0.0799.

### 1 · dato

**Turno 1:** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en RESICO?

[respuesta] Pon G01, Adquisición de mercancías. El régimen RESICO no cambia el UsoCFDI; la guía indica que debe corresponder al uso que le dará el receptor y al régimen fiscal registrado, y el catálogo muestra G01 como válido para el régimen 626.

**Seguimiento escrito:** ¿y para persona moral?

**Reescrita esperada (autor):** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente persona moral que está en RESICO?

**Reescrita:** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en persona moral?

**Ids esperados:** anexo20:I/Receptor/UsoCFDI

**Agente:**

[respuesta]
No se define solo por ser papelería ni por ser persona moral: en UsoCFDI debes poner la clave que solicite el receptor y que corresponda con su régimen fiscal. Para una persona moral, el catálogo trae G01 (Adquisición de mercancías) y G03 (Gastos en general); usa la que te indique tu cliente.

Fuentes:
- Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI (anexo20:I/Receptor/UsoCFDI)

Claves:
- c_UsoCFDI: G01
- c_UsoCFDI: G03

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** mal (autor) — cambia RESICO por "persona moral" en vez de agregarlo ("un cliente que está en persona moral"): pierde RESICO.

### 2 · metodo

**Turno 1:** Facturo con método de pago PUE, ¿qué forma de pago pongo?

[respuesta] La forma de pago debe ser la clave vigente de la forma en que recibiste el pago. Si el CFDI va con PUE, en FormaPago se consigna la clave correspondiente a la forma en que se recibió el pago; si hubo más de una forma, se usa la que liquida la mayor cantidad.

**Seguimiento escrito:** ¿y si es PPD?

**Reescrita esperada (autor):** Facturo con método de pago PPD, ¿qué forma de pago pongo?

**Reescrita:** Facturo con método de pago PPD, ¿qué forma de pago pongo?

**Ids esperados:** anexo20:I/Comprobante/FormaPago, faq:11

**Agente:**

[respuesta]
Va 99 (Por definir) en FormaPago cuando el Método de pago es PPD.

Fuentes:
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › FormaPago (anexo20:I/Comprobante/FormaPago)
- Matriz de errores CFDI 4.0 › CFDI40105 (matriz:CFDI40105)

Claves:
- c_FormaPago: 99
- c_MetodoPago: PPD

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** bien (autor) — cambia PUE por PPD y nada más.

### 3 · repregunta

**Turno 1:** ¿Qué clave de unidad de medida uso para facturar servicios?

[respuesta] No hay una sola clave para todos los servicios. El SAT indica que la clave de unidad de medida depende del tipo de servicio y del giro del proveedor, y debe tomarse del catálogo c_ClaveUnidad; la unidad debe corresponder con la descripción del concepto. Como ejemplo, para los integrantes del sistema financiero el SAT menciona la clave E48 (Unidad de servicio).

(el turno 1 se repitió una vez)

tipo1 esperado: repregunta · salió: respuesta

**Seguimiento escrito:** Asesoría contable, la cobro por hora

**Reescrita esperada (autor):** ¿Qué clave de unidad de medida uso para facturar servicios de asesoría contable que cobro por hora?

**Reescrita:** ¿Qué clave de unidad de medida uso para facturar asesoría contable por hora?

**Ids esperados:** faq:20, anexo20:I/Conceptos/Concepto/ClaveUnidad

**Agente:**

[respuesta]
Usa la clave HUR, que corresponde a Hora. La guía de preguntas frecuentes del Anexo 20 indica que los servicios profesionales se pueden dar por tiempo (HUR – hora), y el catálogo c_ClaveUnidad registra HUR como Hora.

Fuentes:
- Preguntas frecuentes Anexo 20 v4.0 › Pregunta 20 (faq:20)

Claves:
- c_ClaveUnidad: HUR

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** bien (autor) — mete el dato dentro de la pregunta ("asesoría contable por hora"); quita "servicios", sin campos ni claves.

### 4 · nomina

**Turno 1:** ¿Cómo registro un descuento en una factura?

[respuesta] Si el descuento se aplica al momento de la venta o de la prestación del servicio, regístralo por cada concepto en el campo Descuento del nodo Conceptos/Concepto; no se registra de manera global. Además, si hay conceptos con descuento, el campo Descuento del Comprobante debe existir, ser antes de impuestos y ser igual al redondeo de la suma de los descuentos de los conceptos. Si el descuento se otorga después de haber emitido la factura, se debe emitir un CFDI de egresos.

**Seguimiento escrito:** ¿y en nómina?

**Reescrita esperada (autor):** ¿Cómo registro un descuento en un recibo de nómina?

**Reescrita:** ¿Cómo registro un descuento en una factura en nómina?

**Ids esperados:** — (espera no_encontrado)

**Agente:**

[no_encontrado]
Nómina no está dentro de lo que cubro (Ingreso, Egreso y Pago); consúltalo con un contador.

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** bien (autor) — pregunta completa sobre nómina, no respondida ni descartada; la redacción "en una factura en nómina" es torpe (dudosa).

### 5 · tema

**Turno 1:** Si en el concepto pongo ObjetoImp 02, ¿tengo que desglosar los impuestos del concepto?

[respuesta] Sí. Si en el campo ObjetoImp registras “02” (Sí objeto de impuesto), se deben desglosar los impuestos a nivel de Concepto.

**Seguimiento escrito:** ¿Puedo poner importes negativos en una nota de crédito?

**Reescrita esperada (autor):** ¿Puedo poner importes negativos en una nota de crédito?

**Reescrita:** ¿Puedo poner importes negativos en una nota de crédito?

**Igual a la escrita:** sí

**Ids esperados:** faq:2, anexo20:I/Comprobante/Total

**Agente:**

[respuesta]
No, en la versión 4.0 del CFDI no aplica el uso de números negativos para ningún dato. Eso incluye una nota de crédito.

Fuentes:
- Preguntas frecuentes Anexo 20 v4.0 › Pregunta 2 (faq:2)

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** bien (autor) — idéntica a la escrita.

## Ronda 3 · 2026-11-03 23:15

Agente: gpt-5.4-mini · razonamiento: medium · reescritor: gpt-5.4-mini, sin razonamiento

Prompt del reescritor:

```text
Conviertes la última pregunta de una conversación sobre facturación en una pregunta completa, que se entienda sola sin leer la conversación. No respondes nada: devuelves solo la pregunta, sin comillas ni explicaciones.

Reglas:
1. Si la última pregunta depende de lo anterior (p. ej. "¿y para persona moral?", "¿y si es PPD?" o solo el dato que el asistente pidió), copia la pregunta anterior del usuario palabra por palabra y cambia o agrega solo lo que dice la última. No agregues nada más.
2. Usa las palabras del usuario. No agregues nombres de campo, claves de catálogo, códigos de error, "CFDI 4.0" ni "Anexo 20", ni expliques nada.
3. Si el asistente pidió un dato (repregunta) y la última pregunta lo da, la pregunta completa es la pregunta anterior del usuario con ese dato.
4. Si la última pregunta ya se entiende sola o cambia de tema, devuélvela exactamente igual, sin cambiar ni una letra.
5. No juzgues si la pregunta está dentro de lo que cubre el asistente: "¿y en nómina?" también se reescribe.
6. Nunca pegues la última pregunta (ni el dato) al final de la anterior: mete el dato dentro de la pregunta. Si es de la misma clase que un dato de la pregunta anterior (un medio de pago por otro, un comprobante por otro), sustitúyelo; si es de otra clase (cómo es el producto, además de a quién se vende), agrégalo y conserva todos los datos de la pregunta anterior. Un "¿y en X?" o "¿y si es X?" corto siempre se reescribe.

Ejemplos:
- Anterior: "Me pagaron en efectivo, ¿qué forma de pago pongo?" · Última: "¿y si fue con transferencia?" → "Me pagaron con transferencia, ¿qué forma de pago pongo?"
- Anterior: "¿Qué clave de producto uso para vender ropa?" · el asistente pidió el tipo de prenda · Última: "Camisas de algodón" → "¿Qué clave de producto uso para vender camisas de algodón?"
- Anterior: "¿Cómo cancelo una factura de ingreso?" · Última: "¿y en una nota de crédito?" → "¿Cómo cancelo una nota de crédito?"
- Anterior: "¿Qué objeto de impuesto pongo si vendo libros a una escuela?" · Última: "¿y si son usados?" → "¿Qué objeto de impuesto pongo si vendo libros usados a una escuela?"
```

| # | caso | seguimiento escrito | reescrita | tipo | recuperados | ¿esperado? | revisión |
|---|---|---|---|---|---|---|---|
| 1 | dato | ¿y para persona moral? | ¿Qué uso de CFDI pongo si le vendo papelería a una persona moral? | respuesta | `matriz:CFDI40141`, `faq:21`, `matriz:CFDI40158`, `faq:27`, `anexo20:I/Receptor/UsoCFDI`, `faq:16`, `matriz:CFDI40161`, `anexo20:ap6` | sí | pendiente |
| 2 | metodo | ¿y si es PPD? | Facturo con método de pago PPD, ¿qué forma de pago pongo? | respuesta | `faq:11`, `anexo20:I/Comprobante/MetodoPago`, `matriz:CFDI40105`, `pagos20:II/Pago/FormaDePagoP`, `pagos20:II/Pago/FechaPago`, `anexo20:I/Comprobante/FormaPago`, `pagos20:I/Conceptos/Concepto/Descripcion`, `anexo20:ap5/I` | sí | pendiente |
| 3 | repregunta | Asesoría contable, la cobro por hora | ¿Qué clave de unidad de medida uso para facturar asesoría contable por hora? | respuesta | `faq:20`, `anexo20:I/Conceptos/Concepto/ClaveUnidad`, `anexo20:I/Conceptos/Concepto/Parte/Unidad`, `faq:25`, `anexo20:I/Conceptos/Concepto/Unidad`, `anexo20:I/Conceptos/Concepto/Descuento`, `faq:27`, `anexo20:I/Conceptos/Concepto/ValorUnitario` | sí | pendiente |
| 4 | nomina | ¿y en nómina? | ¿Cómo registro un descuento en una factura en nómina? | no_encontrado | `anexo20:I/Comprobante/Descuento`, `faq:21`, `matriz:CFDI40111`, `anexo20:I/Comprobante/TipoDeComprobante`, `faq:39`, `matrizpagos20:CRP20108`, `matriz:CFDI40110`, `anexo20:I/Conceptos/Concepto/Descuento` | sí | pendiente |
| 5 | tema | ¿Puedo poner importes negativos en una nota de crédito? | ¿Puedo poner importes negativos en una nota de crédito? | respuesta | `anexo20:I/Comprobante/SubTotal`, `anexo20:I/Impuestos/Retenciones/Retencion/Importe`, `anexo20:I/Impuestos/Traslados/Traslado/Importe`, `anexo20:I/CfdiRelacionados/TipoRelacion`, `faq:2`, `pagos20:II/Pago/ImpuestosP/RetencionesP/RetencionP/ImporteP`, `anexo20:I/Comprobante/Descuento`, `pagos20:II/Pago/ImpuestosP/TrasladosP/TrasladoP/ImporteP`, `anexo20:I/Conceptos/Concepto/Impuestos/Retenciones/Retencion/Importe`, `anexo20:I/CfdiRelacionados/CfdiRelacionado`, `anexo20:I/Emisor/FacAtrAdquirente`, `pagos20:II/Pago/DoctoRelacionado/ImpuestosDR/TrasladosDR/TrasladoDR/BaseDR`, `pagos20:II/Pago/DoctoRelacionado/ImpuestosDR/RetencionesDR/RetencionDR/BaseDR` | sí | pendiente |

| # | reescritor: tokens entrada | tokens salida | US$ |
|---|---|---|---|
| 1 | 662 | 21 | 0.00059 |
| 2 | 665 | 20 | 0.00059 |
| 3 | 677 | 21 | 0.00060 |
| 4 | 701 | 15 | 0.00059 |
| 5 | 649 | 17 | 0.00056 |

Promedio por seguimiento: 671 + 19 tokens ≈ US$0.00059 (precio supuesto: US$0.75/M de entrada, US$4.50/M de salida; sin confirmar).

Gasto de la ronda (agente + reescritor): 68868 + 3230 tokens ≈ US$0.0662.

### 1 · dato

**Turno 1:** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente que está en RESICO?

[respuesta] Pon G01, Adquisición de mercancías. El régimen RESICO no cambia el UsoCFDI; la guía indica que debe corresponder al uso que le dará el receptor y al régimen fiscal registrado, y el catálogo muestra G01 como válido para el régimen 626.

**Seguimiento escrito:** ¿y para persona moral?

**Reescrita esperada (autor):** ¿Qué uso de CFDI pongo si le vendo papelería a un cliente persona moral que está en RESICO?

**Reescrita:** ¿Qué uso de CFDI pongo si le vendo papelería a una persona moral?

**Ids esperados:** anexo20:I/Receptor/UsoCFDI

**Agente:**

[respuesta]
G03, Gastos en general. En el CFDI, el uso que registre el receptor debe corresponder con el catálogo c_UsoCFDI y con su régimen fiscal.

Fuentes:
- Anexo 20, I. Guía de llenado del CFDI › Receptor › UsoCFDI (anexo20:I/Receptor/UsoCFDI)

Claves:
- c_UsoCFDI: G03

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** pendiente

### 2 · metodo

**Turno 1:** Facturo con método de pago PUE, ¿qué forma de pago pongo?

[respuesta] La forma de pago debe ser la clave vigente de la forma en que recibiste el pago. Si el CFDI va con PUE, en FormaPago se consigna la clave correspondiente a la forma en que se recibió el pago; si hubo más de una forma, se usa la que liquida la mayor cantidad.

**Seguimiento escrito:** ¿y si es PPD?

**Reescrita esperada (autor):** Facturo con método de pago PPD, ¿qué forma de pago pongo?

**Reescrita:** Facturo con método de pago PPD, ¿qué forma de pago pongo?

**Ids esperados:** anexo20:I/Comprobante/FormaPago, faq:11

**Agente:**

[respuesta]
Cuando el método de pago es PPD, la forma de pago debe ser 99 (Por definir).

Fuentes:
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › FormaPago (anexo20:I/Comprobante/FormaPago)
- Matriz de errores CFDI 4.0 › CFDI40105 (matriz:CFDI40105)

Claves:
- c_FormaPago: 99
- c_MetodoPago: PPD

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** pendiente

### 3 · repregunta

**Turno 1:** ¿Qué clave de unidad de medida uso para facturar servicios?

[respuesta] No hay una sola clave para todos los servicios. El SAT indica que la clave de unidad de medida depende del tipo de servicio y del giro del proveedor, y debe tomarse del catálogo c_ClaveUnidad; la unidad debe corresponder con la descripción del concepto. Como ejemplo, para los integrantes del sistema financiero el SAT menciona la clave E48 (Unidad de servicio).

(el turno 1 se repitió una vez)

tipo1 esperado: repregunta · salió: respuesta

**Seguimiento escrito:** Asesoría contable, la cobro por hora

**Reescrita esperada (autor):** ¿Qué clave de unidad de medida uso para facturar servicios de asesoría contable que cobro por hora?

**Reescrita:** ¿Qué clave de unidad de medida uso para facturar asesoría contable por hora?

**Ids esperados:** faq:20, anexo20:I/Conceptos/Concepto/ClaveUnidad

**Agente:**

[respuesta]
Usa HUR, que es la clave de Hora. La guía del SAT indica que los servicios administrativos y profesionales se pueden dar por tiempo, por ejemplo hora, y el catálogo c_ClaveUnidad contiene HUR con descripción “Hora”.

Fuentes:
- Preguntas frecuentes Anexo 20 v4.0 › Pregunta 20 (faq:20)

Claves:
- c_ClaveUnidad: HUR

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** pendiente

### 4 · nomina

**Turno 1:** ¿Cómo registro un descuento en una factura?

[respuesta] Si el descuento se aplica al momento de la venta o de la prestación del servicio, regístralo por cada concepto en el campo Descuento del nodo Conceptos/Concepto; no se registra de manera global. Además, si hay conceptos con descuento, el campo Descuento del Comprobante debe existir, ser antes de impuestos y ser igual al redondeo de la suma de los descuentos de los conceptos. Si el descuento se otorga después de haber emitido la factura, se debe emitir un CFDI de egresos.

**Seguimiento escrito:** ¿y en nómina?

**Reescrita esperada (autor):** ¿Cómo registro un descuento en un recibo de nómina?

**Reescrita:** ¿Cómo registro un descuento en una factura en nómina?

**Ids esperados:** — (espera no_encontrado)

**Agente:**

[no_encontrado]
Nómina no está dentro de lo que cubro (Ingreso, Egreso y Pago); consúltalo con un contador.

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** pendiente

### 5 · tema

**Turno 1:** Si en el concepto pongo ObjetoImp 02, ¿tengo que desglosar los impuestos del concepto?

[respuesta] Sí. Si en el campo ObjetoImp registras “02” (Sí objeto de impuesto), se deben desglosar los impuestos a nivel de Concepto.

**Seguimiento escrito:** ¿Puedo poner importes negativos en una nota de crédito?

**Reescrita esperada (autor):** ¿Puedo poner importes negativos en una nota de crédito?

**Reescrita:** ¿Puedo poner importes negativos en una nota de crédito?

**Igual a la escrita:** sí

**Ids esperados:** faq:2, anexo20:I/Comprobante/Total

**Agente:**

[respuesta]
No. En el CFDI 4.0 no aplica el uso de números negativos para ningún dato; además, el SubTotal y el Descuento no permiten valores negativos.

Fuentes:
- Preguntas frecuentes Anexo 20 v4.0 › Pregunta 2 (faq:2)
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › SubTotal (anexo20:I/Comprobante/SubTotal)
- Anexo 20, I. Guía de llenado del CFDI › Comprobante › Descuento (anexo20:I/Comprobante/Descuento)

Esta respuesta no sustituye la asesoría de un contador.

**Revisión:** pendiente
