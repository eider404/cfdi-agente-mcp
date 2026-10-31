# Spike T-1 — resultados

Posición del id esperado entre los 5 primeros de la búsqueda combinada (RRF de BM25 + vector).
Entre paréntesis, posición en FTS / vector (top 20) como diagnóstico. En la variante nodo, un campo
esperado acierta con su nodo padre.

| # | categoría | pregunta | esperado | campo: top 5 (FTS / vec) | nodo: top 5 (FTS / vec) |
|---|---|---|---|---|---|
| 1 | llenado | ¿Qué UsoCFDI registro si el receptor es residente en el extranjero con RFC genérico? | `anexo20:I/Receptor/UsoCFDI` | 1 (1 / 2) | 2 (1 / 4) |
| 2 | llenado | ¿Cuándo debo usar PUE y cuándo PPD en el método de pago? | `anexo20:I/Comprobante/MetodoPago` | 1 (1 / 1) | 3 (2 / 6) |
| 3 | llenado | Si en el concepto pongo ObjetoImp 02, ¿tengo que desglosar los impuestos del concepto? | `anexo20:I/Conceptos/Concepto/ObjetoImp` | 1 (1 / 1) | 1 (7 / 4) |
| 4 | llenado | En el resumen de impuestos del comprobante (no en el concepto), ¿cómo se calcula la Base de cada traslado? | `anexo20:I/Impuestos/Traslados/Traslado/Base` | 2 (11 / 1) | 2 (10 / 1) |
| 5 | llenado | ¿Qué tipo de relación uso para relacionar una nota de crédito con la factura original? | `anexo20:I/CfdiRelacionados/TipoRelacion` | 1 (1 / 1) | 1 (1 / 1) |
| 6 | errores | ¿Qué significa el error CFDI40147? | `matriz:CFDI40147` | 2 (1 / 14) | 2 (1 / 14) |
| 7 | errores | Me rechazan el CFDI porque el TipoCambio no es 1 y la moneda es pesos mexicanos | `matriz:CFDI40114` | 1 (1 / 1) | 1 (1 / 1) |
| 8 | errores | Error al timbrar: el concepto no contiene el nodo de impuestos | `matriz:CFDI40171` | 1 (1 / 2) | 1 (1 / 2) |
| 9 | errores | Validación fallida: la clave de régimen fiscal del receptor no corresponde con el tipo de persona | `matriz:CFDI40158` | 1 (1 / 1) | 1 (1 / 1) |
| 10 | errores | Con ObjetoImp 07, ¿qué validación aplica al IVA en los traslados del concepto? | `matriz:CFDI140227` | 1 (1 / 1) | 1 (1 / 1) |
| 11 | coloquial | Le facturo a un cliente que me va a pagar hasta el mes que entra, ¿qué pongo en cómo me pagó? | `anexo20:I/Comprobante/FormaPago` | 4 (13 / 11) | no salió (9 / 9) |
| 12 | coloquial | ¿De qué régimen pongo a mi cliente cuando le hago su factura? | `anexo20:I/Receptor/RegimenFiscalReceptor` | 5 (7 / 5) | no salió (14 / 9) |
| 13 | coloquial | ¿Qué código postal va del cliente, el de su casa o el que trae su constancia? | `anexo20:I/Receptor/DomicilioFiscalReceptor` | 4 (6 / 6) | no salió (10 / 6) |
| 14 | coloquial | Mi cliente dice que la factura la va a usar para otra cosa que no es lo que puse, ¿la tengo que hacer de nuevo? | `faq:1` | no salió (— / 2) | no salió (— / 2) |
| 15 | coloquial | No me deja timbrar porque le hice una rebaja a un producto más grande que lo que cuesta | `matriz:CFDI40169` | no salió (— / 4) | 5 (— / 2) |

## Resumen

| variante | total | llenado | errores | coloquial | sección I |
|---|---|---|---|---|---|
| campo | 13/15 | 5/5 | 5/5 | 3/5 | 8/8 |
| nodo | 11/15 | 5/5 | 5/5 | 1/5 | 5/8 |

## Los 5 primeros por pregunta

**1.** ¿Qué UsoCFDI registro si el receptor es residente en el extranjero con RFC genérico? — esperado `anexo20:I/Receptor/UsoCFDI`
- campo: `anexo20:I/Receptor/UsoCFDI`, `matriz:CFDI40153`, `matriz:CFDI40155`, `matriz:CFDI40151`, `anexo20:I/Receptor/ResidenciaFiscal`
- nodo: `matriz:CFDI40153`, `anexo20:I/Receptor`, `matriz:CFDI40155`, `matriz:CFDI40151`, `matriz:CFDI40161`

**2.** ¿Cuándo debo usar PUE y cuándo PPD en el método de pago? — esperado `anexo20:I/Comprobante/MetodoPago`
- campo: `anexo20:I/Comprobante/MetodoPago`, `faq:11`, `pagos20:II/Pago/CadPago`, `pagos20:II/Pago/ImpuestosP`, `pagos20:I/Conceptos/Concepto/Descripcion`
- nodo: `faq:11`, `matriz:CFDI40105`, `anexo20:I/Comprobante`, `faq:14`, `faq:31`

**3.** Si en el concepto pongo ObjetoImp 02, ¿tengo que desglosar los impuestos del concepto? — esperado `anexo20:I/Conceptos/Concepto/ObjetoImp`
- campo: `anexo20:I/Conceptos/Concepto/ObjetoImp`, `pagos20:I/Conceptos/Concepto/ObjetoImp`, `anexo20:I/Conceptos/Concepto/Impuestos/Retenciones`, `anexo20:I/Conceptos/Concepto/Impuestos`, `matriz:CFDI140226`
- nodo: `anexo20:I/Conceptos/Concepto`, `matriz:CFDI140226`, `anexo20:I/Conceptos/Concepto/Impuestos`, `matriz:CFDI140227`, `anexo20:I/Conceptos/Concepto/Impuestos/Retenciones`

**4.** En el resumen de impuestos del comprobante (no en el concepto), ¿cómo se calcula la Base de cada traslado? — esperado `anexo20:I/Impuestos/Traslados/Traslado/Base`
- campo: `anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado/Base`, `anexo20:I/Impuestos/Traslados/Traslado/Base`, `anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado`, `anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado/TipoFactor`, `anexo20:I/Impuestos`
- nodo: `faq:3`, `anexo20:I/Impuestos/Traslados/Traslado`, `anexo20:I/Impuestos`, `matriz:CFDI40215`, `matriz:CFDI40174`

**5.** ¿Qué tipo de relación uso para relacionar una nota de crédito con la factura original? — esperado `anexo20:I/CfdiRelacionados/TipoRelacion`
- campo: `anexo20:I/CfdiRelacionados/TipoRelacion`, `anexo20:ap5/IV/B`, `pagos20:I/CfdiRelacionados/TipoRelacion`, `anexo20:I/CfdiRelacionados/CfdiRelacionado`, `anexo20:ap6/A/II`
- nodo: `anexo20:I/CfdiRelacionados`, `anexo20:I/CfdiRelacionados/CfdiRelacionado`, `faq:21`, `faq:39`, `anexo20:I/Receptor`

**6.** ¿Qué significa el error CFDI40147? — esperado `matriz:CFDI40147`
- campo: `matriz:CFDI40999`, `matriz:CFDI40147`, `matriz:CFDI40160`, `matrizpagos20:CRP20999`, `matriz:CFDI40161`
- nodo: `matriz:CFDI40999`, `matriz:CFDI40147`, `matriz:CFDI40106`, `matriz:CFDI40152`, `matriz:CFDI40123`

**7.** Me rechazan el CFDI porque el TipoCambio no es 1 y la moneda es pesos mexicanos — esperado `matriz:CFDI40114`
- campo: `matriz:CFDI40114`, `matriz:CFDI40116`, `matriz:CFDI40115`, `matriz:CFDI40117`, `matriz:CFDI40118`
- nodo: `matriz:CFDI40114`, `matriz:CFDI40115`, `matriz:CFDI40116`, `matriz:CFDI40117`, `matriz:CFDI40118`

**8.** Error al timbrar: el concepto no contiene el nodo de impuestos — esperado `matriz:CFDI40171`
- campo: `matriz:CFDI40171`, `matriz:CFDI40172`, `matriz:CFDI40182`, `matriz:CFDI40175`, `matriz:CFDI40173`
- nodo: `matriz:CFDI40171`, `matriz:CFDI40172`, `matriz:CFDI40173`, `matriz:CFDI140226`, `matriz:CFDI140227`

**9.** Validación fallida: la clave de régimen fiscal del receptor no corresponde con el tipo de persona — esperado `matriz:CFDI40158`
- campo: `matriz:CFDI40158`, `anexo20:I/Receptor/RegimenFiscalReceptor`, `matriz:CFDI40141`, `matriz:CFDI40161`, `anexo20:I/Emisor/RegimenFiscal`
- nodo: `matriz:CFDI40158`, `matriz:CFDI40141`, `matriz:CFDI40161`, `matriz:CFDI40159`, `anexo20:I/Receptor`

**10.** Con ObjetoImp 07, ¿qué validación aplica al IVA en los traslados del concepto? — esperado `matriz:CFDI140227`
- campo: `matriz:CFDI140227`, `matriz:CFDI140226`, `anexo20:I/Conceptos/Concepto/ObjetoImp`, `anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado/Importe`, `anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado/Impuesto`
- nodo: `matriz:CFDI140227`, `matriz:CFDI140226`, `anexo20:I/Conceptos/Concepto/Impuestos/Traslados/Traslado`, `faq:13`, `anexo20:I/Conceptos/Concepto/Impuestos/Traslados`

**11.** Le facturo a un cliente que me va a pagar hasta el mes que entra, ¿qué pongo en cómo me pagó? — esperado `anexo20:I/Comprobante/FormaPago`
- campo: `faq:28`, `faq:7`, `pagos20:intro`, `anexo20:I/Comprobante/FormaPago`, `anexo20:I/Comprobante/MetodoPago`
- nodo: `faq:28`, `faq:7`, `faq:11`, `faq:31`, `faq:14`

**12.** ¿De qué régimen pongo a mi cliente cuando le hago su factura? — esperado `anexo20:I/Receptor/RegimenFiscalReceptor`
- campo: `anexo20:I/Conceptos/Concepto/ACuentaTerceros/RegimenFiscalACuentaTerceros`, `faq:21`, `faq:7`, `anexo20:I/Emisor/RegimenFiscal`, `anexo20:I/Receptor/RegimenFiscalReceptor`
- nodo: `faq:21`, `faq:7`, `faq:28`, `faq:39`, `anexo20:I/Conceptos/Concepto/ACuentaTerceros`

**13.** ¿Qué código postal va del cliente, el de su casa o el que trae su constancia? — esperado `anexo20:I/Receptor/DomicilioFiscalReceptor`
- campo: `anexo20:I/Conceptos/Concepto/ACuentaTerceros/DomicilioFiscalACuentaTerceros`, `anexo20:I/Comprobante/LugarExpedicion`, `faq:29`, `anexo20:I/Receptor/DomicilioFiscalReceptor`, `faq:18`
- nodo: `faq:18`, `faq:29`, `faq:24`, `faq:17`, `faq:7`

**14.** Mi cliente dice que la factura la va a usar para otra cosa que no es lo que puse, ¿la tengo que hacer de nuevo? — esperado `faq:1`
- campo: `faq:7`, `faq:21`, `faq:34`, `faq:37`, `faq:39`
- nodo: `faq:7`, `faq:21`, `faq:34`, `faq:28`, `faq:42`

**15.** No me deja timbrar porque le hice una rebaja a un producto más grande que lo que cuesta — esperado `matriz:CFDI40169`
- campo: `anexo20:I/Conceptos/Concepto/Parte/NoIdentificacion`, `matriz:CFDI40110`, `anexo20:I/Conceptos/Concepto/NoIdentificacion`, `matrizpagos20:CRP20261`, `anexo20:I/Conceptos/Concepto/Parte/ClaveProdServ`
- nodo: `matriz:CFDI40120`, `matriz:CFDI40118`, `faq:5`, `matriz:CFDI40110`, `matriz:CFDI40169`

## Texto de los fragmentos esperados de la sección I (variante campo)

### `anexo20:I/Receptor/UsoCFDI`

```
Anexo 20, sección I · Nodo Receptor · Campo UsoCFDI
Se debe registrar la clave que corresponda al uso que le dará al comprobante fiscal el receptor.La clave que solicite el receptor (física o moral) se registre en este campo, debe corresponder con los valores indicados en el catálogo c_UsoCFDI y el valor registrado en el campo RegimenFiscalReceptor, debe corresponder a un valor de la columna Régimen Fiscal Receptor de dicho catálogo.Ejemplo: UsoCFDI= D01
Tablas y notas de la guía para este campo:
c_UsoCFDI | Descripción | Aplica para tipo persona | Régimen Fiscal Receptor
Física | Moral
D01 | Honorarios médicos, dentales y gastos hospitalarios. | Sí | No | 605
En el caso de que se emita un CFDI a un residente en el extranjero con RFC genérico (XEXX010101000), en este campo se debe registrar la clave “S01” (Sin efectos fiscales).
Nota: las claves válidas y vigentes se consultan en el catálogo c_UsoCFDI; la tabla anterior es la que muestra la guía y puede no estar completa.
```

### `anexo20:I/Comprobante/MetodoPago`

```
Anexo 20, sección I · Nodo Comprobante · Campo MetodoPago
Se debe registrar la clave que corresponda depende si se paga en una sola exhibición o en parcialidades, las distintas claves de método de pago se encuentran incluidas en el catálogo c_MetodoPago.Ejemplo: Si un contribuyente realiza el pago en una sola exhibición debe registrar en el campo de método de pago lo siguiente:MetodoPago = PUE
Tablas y notas de la guía para este campo:
c_MetodoPago Descripción
PUE Pago en una sola exhibición
PPD Pago en parcialidades o diferido
Se debe registrar la clave “PUE” (Pago en una sola exhibición), cuando se realice dicho pago al momento de emitir el comprobante.Se debe registrar la clave “PPD” (Pago en parcialidades o diferido), cuando se emita el comprobante de la operación y con posterioridad se vaya a liquidar en un solo pago el saldo total o en varias parcialidades. En caso de que al momento de la operación se realice el pago de la primera parcialidad, se debe emitir el comprobante por el monto total de la operación y un segundo comprobante con el Complemento para recepción de Pagos por la parcialidad.
Nota: las claves válidas y vigentes se consultan en el catálogo c_MetodoPago; la tabla anterior es la que muestra la guía y puede no estar completa.
```

### `anexo20:I/Conceptos/Concepto/ObjetoImp`

```
Anexo 20, sección I · Nodo Conceptos/Concepto · Campo ObjetoImp
Se debe registrar la clave correspondiente para indicar si la operación comercial es objeto o no de impuesto.Las claves vigentes se encuentran incluidas en el catálogo c_ObjetoImp.Si el valor registrado en este campo es “02” (Sí objeto de impuesto), se deben desglosar los Impuestos a nivel de Concepto.Si el valor registrado en este campo es “01” (No objeto de impuesto) o “03” (Sí objeto del impuesto y no obligado al desglose) no se desglosan impuestos a nivel Concepto.Ejemplo:ObjetoImp= 02
Tablas y notas de la guía para este campo:
c_ObjetoImp | Descripción
02 | Sí objeto de impuesto
Nota: las claves válidas y vigentes se consultan en el catálogo c_ObjetoImp; la tabla anterior es la que muestra la guía y puede no estar completa.
```

### `anexo20:I/Impuestos/Traslados/Traslado/Base`

```
Anexo 20, sección I · Nodo Impuestos/Traslados/Traslado · Campo Base
Se debe registrar el monto de la base del impuesto trasladado, agrupado por Impuesto, TipoFactor y TasaOCuota, el cual debe tener hasta la cantidad de decimales que soporte la moneda.No se permiten valores negativos y debe ser igual al redondeo de la suma de los importes de los campos Base trasladados registrados en los conceptos, donde el impuesto del concepto sea igual al campo Impuesto de este apartado y la TasaOCuota del concepto sea igual al campo TasaOCuota de este apartado.Ejemplo:Por cada tipo de impuesto se debe registrar el importe que corresponda, en el caso de servicios contables el importe de la base que le corresponde es de $15,000.00.En caso de que solo existan conceptos con TipoFactor Exento, la suma de este campo debe ser igual al redondeo de la suma de los importes de los campos Base registrados en los conceptos.
Tablas y notas de la guía para este campo:
Base | Impuesto | TipoFactor | TasaOCuota | Importe
15000.00 | XXXX | XXXX | XXXX | XXXX
Base= 15000.00
```

### `anexo20:I/CfdiRelacionados/TipoRelacion`

```
Anexo 20, sección I · Nodo CfdiRelacionados · Campo TipoRelacion
Se debe registrar la clave de la relación que existe entre este comprobante que se está generando y el o los CFDI previos.Las diferentes claves de Tipo de relación se encuentran incluidas en el catálogo c_TipoRelacion publicado en el Portal del SAT.Cuando el tipo de relación tenga la clave “01” o “02”, no se deben registrar notas de crédito y débito con comprobante de tipo “T” (Traslado), “P” (Pago) o “N” (Nómina).Cuando el tipo de relación tenga la clave “03”, no se deben registrar devoluciones de mercancías sobre comprobantes de tipo “E” (Egreso), “P” (Pago) o “N” (Nómina).Cuando el tipo de relación tenga la clave “04”, si este documento que se está generando es de tipo “I” (Ingreso) o “E” (Egreso), puede sustituir a un comprobante de tipo “I” (Ingreso) o “E” (Egreso), en otro caso debe de sustituir a un comprobante del mismo tipo.Cuando el tipo de relación sea “05”, este documento que se está generando debe ser de tipo “T” (Traslado), y los documentos relacionados deben ser un comprobante de tipo “I” (Ingreso) o “E” (Egreso).Cuando el tipo de relación sea “06”, este documento que se está generando debe ser de tipo “I” (Ingreso) o “E” (Egreso) y los documentos relacionados deben ser de tipo “T” (Traslado).Cuando el tipo de relación sea “07”, este documento que se está generando debe ser de tipo “I” (Ingreso) o “E” (Egreso) y los documentos relacionados deben ser de tipo “I” (Ingreso) o “E” (Egreso).Ejemplo:TipoRelacion= 01
Tablas y notas de la guía para este campo:
c_TipoRelacion | Descripción
01 | Nota de crédito de los documentos relacionados
02 | Nota de débito de los documentos relacionados
03 | Devolución de mercancía sobre facturas o traslados previos
04 | Sustitución de los CFDI previos
05 | Traslados de mercancías facturados previamente
06 | Factura generada por los traslados previos
07 | CFDI por aplicación de anticipo
Nota: las claves válidas y vigentes se consultan en el catálogo c_TipoRelacion; la tabla anterior es la que muestra la guía y puede no estar completa.
```

### `anexo20:I/Comprobante/FormaPago`

```
Anexo 20, sección I · Nodo Comprobante · Campo FormaPago
Se debe registrar la clave de la forma de pago de los bienes, la prestación de los servicios, el otorgamiento del uso o goce, o la forma en que se recibe el donativo contenidos en el comprobante.En el caso de que se haya recibido el pago de la contraprestación al momento de la emisión del comprobante fiscal, los contribuyentes deberán consignar en éste la clave vigente correspondiente a la forma en que se recibió el pago de conformidad con el catálogo c_FormaPago publicado en el Portal del SAT.En este supuesto no se debe emitir adicionalmente un CFDI al que se le incorpore el “Complemento para recepción de pagos”, porque el comprobante ya está pagado.En el caso de aplicar más de una forma de pago en una transacción, los contribuyentes deben incluir en este campo la clave vigente del catálogo c_FormaPago de la forma de pago con la que se líquida la mayor cantidad del pago. En caso de que se reciban distintas formas de pago con el mismo importe, el contribuyente debe registrar a su consideración una de las formas de pago con las que se recibió el pago de la contraprestación.En el caso de que no se reciba el pago de la contraprestación al momento de la emisión del comprobante fiscal (pago en parcialidades o diferido), los contribuyentes deberán seleccionar la clave “99” (Por definir) del catálogo c_FormaPago publicado en el Portal del SAT.En este supuesto la clave del método de pago debe ser “PPD” (Pago en parcialidades o diferido) y cuando se reciba el pago total o parcial se debe emitir adicionalmente un CFDI al quese le incorpore el “Complemento para recepción de pagos” por cada pago que se reciba.En el caso de donativos entregados en especie, en este campo se debe registrar la clave “12” (Dación en pago).Las diferentes claves de forma de pago se encuentran incluidas en el catálogo c_FormaPago.Ejemplo:FormaPago= 02
Tablas y notas de la guía para este campo:
c_FormaPago | Descripción
01 | Efectivo
02 | Cheque nominativo
03 | Transferencia electrónica de fondos
99 | Por definir
Cuando el tipo de comprobante sea “E” (Egreso), se deberá registrar como forma de pago la misma clave vigente que se registró en el CFDI “I” (Ingreso) que dio origen a este comprobante, derivado ya sea de una devolución, descuento o bonificación, conforme al catálogo de formas de pago del Anexo 20, opcionalmente se podrá registrar la clave vigente de forma de pago con la que se está efectuando el descuento, devolución o bonificación en su caso.Ejemplo:Un contribuyente realiza la compra de un producto por un valor de $1,000.00, y se le emite un CFDI de tipo “I” (Ingreso). La compra se pagó con forma de pago “01” (Efectivo), posteriormente, éste realiza la devolución de dicho producto, por lo que el contribuyente emisor del comprobante debe emitir un CFDI de tipo “E” (Egreso) por dicha devolución, registrar la forma de pago “01” (Efectivo), puesto que esta es la forma de pago registrada en el CFDI tipo “I” (Ingreso) que se generó en la operación de origen.FormaPago= 01
Nota: las claves válidas y vigentes se consultan en el catálogo c_FormaPago; la tabla anterior es la que muestra la guía y puede no estar completa.
```

### `anexo20:I/Receptor/RegimenFiscalReceptor`

```
Anexo 20, sección I · Nodo Receptor · Campo RegimenFiscalReceptor
Se debe registrar la clave vigente del régimen fiscal del contribuyente receptor.Las claves de los diversos regímenes se encuentran incluidas en el catálogo c_RegimenFiscal publicado en el Portal del SAT.Cuando se trate de operaciones con residentes en el extranjero y se registre el valor “XEXX010101000” en este campo se debe registrar la clave “616” Sin obligaciones fiscales.Ejemplo: En el caso de que el receptor sea una persona física inscrita en el Régimen Arrendamiento, debe registrar lo siguiente: RegimenFiscal= 606
Tablas y notas de la guía para este campo:
Aplica para tipo persona
c_RegimenFiscal | Descripción | Física | Moral
606 | Arrendamiento | Si | No
Nota: las claves válidas y vigentes se consultan en el catálogo c_RegimenFiscal; la tabla anterior es la que muestra la guía y puede no estar completa.
```

### `anexo20:I/Receptor/DomicilioFiscalReceptor`

```
Anexo 20, sección I · Nodo Receptor · Campo DomicilioFiscalReceptor
Se debe registrar el código postal del domicilio fiscal del receptor del comprobante.El código postal, en caso de que sea diferente de los RFC genéricos, debe estar asociado a la clave de RFC registrado en el campo Rfc de este Nodo.Ejemplo:DomicilioFiscalReceptor=01001
```
