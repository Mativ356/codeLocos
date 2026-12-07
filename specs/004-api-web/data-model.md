# Data Model: API web

Modelos de Django por app. Las cantidades son números de punto flotante (`FloatField`), como en
el motor: se guardan con todos sus decimales, sin redondear (RF-011, principio IV). Se redondean
solo al comparar y al mostrar (RN-008, D12). Todos los modelos de una empresa se borran en cascada con ella, y la
empresa con su cuenta (RF-046). Las fechas sin hora son `date`; las marcas de tiempo son con zona
(`USE_TZ`), mostradas en hora de Chile.

## cuentas

### Usuario

| Campo | Tipo | Reglas |
|---|---|---|
| correo | texto, único | se guarda en minúsculas y sin espacios al borde (RF-001) |
| nombre | texto, 1 a 120 | |
| password | hash de Django | validadores de RF-002 |
| creado | marca de tiempo | |

Nada más de la persona se guarda (RN-012).

## empresas

### Empresa

| Campo | Tipo | Reglas |
|---|---|---|
| usuario | uno a uno con Usuario | una cuenta, una empresa (RF-004) |
| nombre | texto, 1 a 120 | |
| rubro | elección | `panaderia_pasteleria`, `frutas_verduras`, `comida_preparada`, `carniceria`, `flores` |
| modo | elección | `produce`, `compra`, `ambas` |
| vende_en_unidades | booleano o vacío | se fija al aprobar el archivo de historia (RN-003, D12) |

**Derivado**: `escenario` sale del rubro (RN-004): `panaderia` para panadería y pastelería y
comida preparada; `frutas` para frutas y verduras, carnicería y flores.

**Edición**: solo mientras ningún producto esté confirmado (RF-005).

### Local

| Campo | Tipo | Reglas |
|---|---|---|
| empresa | FK Empresa | al menos uno por empresa |
| nombre | texto, 1 a 80 | único en la empresa sin distinguir mayúsculas ni espacios al borde (RN-006) |
| dias | lista de 0 a 6 | 0 = lunes; al menos un día |
| abre, cierra | hora | `abre` < `cierra` |

## ventas

### ArchivoVentas

| Campo | Tipo | Reglas |
|---|---|---|
| empresa | FK | |
| tipo | elección | `historia` o `cierre` |
| extension | texto | `.csv` o `.xlsx`; el nombre del archivo no se guarda (RF-048) |
| subido | marca de tiempo | |
| original | archivo o vacío | en `media/originales/`, nombre aleatorio; vacío cuando se borra (RF-048) |
| columnas | lista de texto | los encabezados del archivo, solo mientras está el original; al dar el veredicto quedan solo los asignados (RF-048) |
| asignacion | JSON | `{fecha, producto, cantidad, local, categoria}` → nombre de columna o vacío |
| estado | elección | `subido` → `revisado`; `reemplazado` si llega otro antes de confirmar productos |
| veredicto | elección o vacío | `aprobado`, `aprobado_con_observaciones`, `rechazado` |
| revision | JSON | resumen, motivos, observaciones y problemas con su conteo y un ejemplo (RF-013 a RF-015) |

**Transiciones**: `subido` (con original) → `revisado` (original borrado). Uno `subido` sin revisar
por más de 24 horas pierde su original (D8). Al llegar otro archivo de historia antes de confirmar
productos, el anterior pasa a `reemplazado` y se borran sus ventas y líneas (RF-016).

### LineaProblema

| Campo | Tipo | Reglas |
|---|---|---|
| archivo | FK ArchivoVentas | solo de archivos no rechazados (RF-048) |
| fila | entero | número de fila en el archivo: 2 = primera línea de datos |
| problema | elección | `fecha_ilegible`, `fecha_futura`, `producto_vacio`, `local_vacio`, `cantidad_no_numero`, `cantidad_negativa`, `local_no_coincide`, `repetida`, y en el cierre `otra_fecha` |
| valores | JSON | solo las columnas asignadas, tal como venían |
| producto | texto o vacío | para contar las líneas y días descartados por producto (RF-025) |
| fecha | fecha o vacío | si se pudo leer |

### Producto

| Campo | Tipo | Reglas |
|---|---|---|
| empresa | FK | |
| nombre | texto | como viene en el archivo; único en la empresa |
| categoria | texto o vacío | la de su primera línea (como la spec 003) |
| duracion | elección | `un_dia` o `varios_dias`; parte en `un_dia` (RF-018) |
| confirmado | booleano | falso = **propuesta** |
| se_vende | booleano | falso = «ya no se vende» |
| primera_fecha | fecha | primera fecha con venta mayor que 0, para la venta media (RF-017) |

**Entra al motor** si `duracion = un_dia`, `confirmado` y `se_vende` (RF-019).

### Venta

| Campo | Tipo | Reglas |
|---|---|---|
| empresa, local, producto | FK | |
| fecha | fecha | |
| cantidad | número | ≥ 0; ya sumada por día (RF-012) |
| origen | elección | `archivo`, `cierre`, `cero_cierre` (sin líneas el día que se cerró: `supuesto`), `no_abrio` |
| corregida | booleano | la persona cambió lo vendido al cerrar (RF-037) |

Única por (local, producto, fecha). Es la historia de la empresa (D9).

## jornadas

### Corrida

| Campo | Tipo | Reglas |
|---|---|---|
| empresa | FK | |
| estado | elección | `en_cola`, `aprendiendo`, `listo`, `fallo`; una sola activa por empresa (D10) |
| proceso | texto | identificador del proceso del servidor que la lanzó; si no es el actual, la corrida quedó a medias (D10) |
| motivo | elección | `productos_confirmados`, `cierre`, `reintento` |
| creada, iniciada, terminada | marcas de tiempo | |
| error | texto o vacío | mensaje para la persona; el detalle técnico va al log |
| resultado | JSON o vacío | del `Resultado` de la spec 003: franja, días de historia, semanas faltantes, fecha sugerida, escenario, supuestos, avisos, conteo, diagnóstico y series; más `filas_agregadas`, las filas en 0 de los extremos (D9), ya sumadas a `ceros_asumidos` |

**Transiciones**: `en_cola` → `aprendiendo` → `listo` o `fallo`; `fallo` → (reintento) una corrida
nueva en `en_cola`. Una activa de otro proceso del servidor, o con más de 10 minutos, pasa a
`fallo` al consultarla o al lanzar otra (D10).

### Produccion

| Campo | Tipo | Reglas |
|---|---|---|
| empresa | FK | |
| fecha | fecha | la sugerida por la corrida (RN-001); única por empresa |
| corrida | FK Corrida | la última que la calculó |
| estado | elección | `pendiente`, `aprobada`, `cerrada` |

El aviso de día incompleto (RN-001) no se guarda: depende del reloj y se calcula al leer.

**Transiciones**:
- `pendiente` → `aprobada` cuando todas sus filas con aprobación están aprobadas, sea con
  «aprobar todo» o al aprobar la última fila (RF-030);
- `aprobada` → `pendiente` al reabrir (RF-030);
- `aprobada` → `cerrada` al guardar el cierre (RF-039).

Una corrida lista reemplaza las filas de la producción de su fecha mientras ninguna fila esté
aprobada (RF-040, D14).

### FilaProduccion

| Campo | Tipo | Reglas |
|---|---|---|
| produccion | FK | |
| local, producto | FK | |
| tipo | elección | `un_dia` o `varios_dias` (RF-026) |
| columnas | JSON | las 9 columnas de la spec 002 tal como las da el motor; vacío en `varios_dias` |
| orden | entero | el de la spec 002 dentro del local (RF-024) |
| sugerida | número o vacío | «Cantidad sugerida (estimado)» |
| propuesta | número o vacío | RN-003; vacío si no hay sugerida |
| aprobada | número o vacío | |
| motivo | elección o vacío | `pedido_grande`, `evento`, `clima`, `otro`; obligatorio si `aprobada ≠ propuesta` y hay propuesta (RF-028) |
| aprobada_por | FK Usuario o vacío | |
| aprobada_en | marca de tiempo o vacía | |
| vendido_semana_pasada | número o vacío | para `varios_dias` (RF-026) |
| lineas_descartadas, dias_descartados | enteros | RF-025 |

### Cierre

| Campo | Tipo | Reglas |
|---|---|---|
| produccion | uno a uno | la del día que se cierra (RF-032) |
| archivo | FK ArchivoVentas o vacío | vacío si «el local no abrió» |
| no_abrio | booleano | RF-033 |
| produjo_lo_aprobado | booleano o vacío | vacío si no abrió |
| dia_raro | elección o vacío | `evento_cerca`, `clima_extremo`, `cerre_antes`, `otro` (RF-038) |
| guardado | marca de tiempo | |

Volver a cerrar (RF-040) borra el cierre anterior con sus filas y sus ventas del día, y guarda el
nuevo.

### FilaCierre

| Campo | Tipo | Reglas |
|---|---|---|
| cierre | FK | |
| local, producto | FK | |
| tipo | elección | `un_dia` o `varios_dias`; el contrato lo devuelve en «deducir» y «resultados» |
| sugerida | número o vacío | la propuesta para aprobar (RF-043) |
| aprobada | número o vacío | vacío en `varios_dias` |
| producido | número o vacío | vacío si es de varios días y no se escribió (RF-035) |
| vendido | número | |
| vendido_origen | elección | `archivo`, `sin_lineas` (supuesto), `corregido` |
| producido_corregido | booleano | |
| sobro | número o vacío | |
| estado | elección o vacío | `revisar_datos`, `no_se_produjo`, `se_agoto`, `quedo_bien`, `sobro`, `no_abrio` (RN-009); vacío si no se sabe lo producido (varios días sin escribirlo o un producto nuevo) |
| acerto | elección o vacío | `sugerencia`, `cambio`, `las_dos_igual`, `no_se_sabe` (RN-010) |

## Qué devuelve cada cifra

Las etiquetas de RN-011 van en la respuesta de la API junto a cada cifra o en un campo
`etiquetas` de la respuesta (ver [contracts/api.md](contracts/api.md)).
