# Feature Specification: Motor genérico

**Feature Branch**: `main` (sin rama propia, como 001 y 002)

**Created**: 2026-12-07

**Status**: Draft

**Input**: Servilleta 003 de Matías (aprobada el 2026-12-07). Hoy el motor solo corre con
FreshRetailNet (cliente A). Se quiere que corra con las ventas de cualquier negocio que produce
perecibles, **sin cambiar el motor**: las mismas reglas de la spec 001 (RO-001 a RO-038) y la
misma tabla de la spec 002, aplicadas a una tabla de ventas cualquiera.

## Contexto y decisiones tomadas

- **Motor**: se usa tal como lo documenta la spec 001. Esta funcionalidad arma sus entradas a
  partir de una tabla de ventas genérica y devuelve sus resultados. No cambia ninguna regla ni
  ningún cálculo existente.
- **Quién lo usa**: la app web (spec 004) lo llama después de que la persona aprueba su archivo y
  confirma sus productos. Esta spec no incluye pantallas, cuentas ni IA.
- **Decisiones del 2026-12-07** (servilleta):
  1. **Mañana** es el día siguiente a la última fecha con ventas de la tabla, no la fecha del
     reloj. Así funcionan igual un negocio real y la demo con datos de 2024.
  2. **Historia de la empresa** en tres franjas: menos de 2 semanas no sirve; de 2 a 13 semanas
     todo va con el método del dueño; desde 13 semanas, motor completo.
  3. **Quiebres**: solo se corrigen si la tabla trae la fracción del día con stock. Con datos del
     usuario no se corrigen y se dice.
  4. **Costos**: los 3 escenarios que ya existen (spec 002, decisión 1), marcados `supuesto`.
  5. **Tienda de la demo**: la mediana de las 40 tiendas, no la mejor.

## User Scenarios & Testing *(mandatory)*

### HU-1 - Sugerencia de mañana con las ventas de mi negocio (Priority: P1)

Un negocio entrega su tabla de ventas por día (fecha, producto, cantidad y, si tiene varios,
local). Recibe, para el día siguiente a su última venta, una fila por local y producto con la
cantidad sugerida, lo que haría el dueño, el origen de la sugerencia y la explicación, con las
mismas reglas de la spec 002.

**Why this priority**: es lo que convierte el motor del notebook en un producto. Sin esto la app
no puede sugerir nada con datos de un cliente.

**Independent Test**: se entrega la tabla de ventas de una tienda de FreshRetailNet con solo
fecha, producto, categoría y cantidad, y se revisa que salga una fila por producto para el día
siguiente a la última fecha, con las columnas de la spec 002.

**Acceptance Scenarios**:

1. **Given** una tabla con 13 semanas o más de ventas, **When** se pide la sugerencia, **Then**
   cada producto sale con origen motor, método del dueño, historia insuficiente o por encargo,
   según las reglas RN-002 a RN-004 de la spec 002.
2. **Given** una tabla cuya última fecha es el 25-06-2024, **When** se pide la sugerencia,
   **Then** el día sugerido es el 26-06-2024.
3. **Given** una tabla sin columna de local, **When** se pide la sugerencia, **Then** todo se
   trata como un solo local.

---

### HU-2 - Saber si la app le gana a mi método (Priority: P1)

Junto con la sugerencia, el negocio recibe un diagnóstico medido: el error del agente contra el
de repetir la semana pasada, en días que la elección del modelo no vio, en total y por tipo de
demanda.

**Why this priority**: es el principio V. Sin el diagnóstico no se puede decir si la app sirve
(HU-11 y ruta 8 de las historias de usuario).

**Independent Test**: con la tabla de una tienda, el diagnóstico trae el error del agente, el
error del dueño y la mejora, cada cifra marcada `medido`, y el periodo en que se midió.

**Acceptance Scenarios**:

1. **Given** una tabla con 13 semanas o más, **When** se pide el diagnóstico, **Then** el modelo
   se elige con 4 semanas y el error se mide en las 4 semanas siguientes, como en el notebook.
2. **Given** que ningún modelo le gana al dueño por al menos 2 %, **When** se pide el diagnóstico,
   **Then** dice que se queda el método del dueño (RO-026).

---

### HU-3 - Empezar aunque tenga poca historia (Priority: P2)

Un negocio con menos de 13 semanas de ventas igual recibe una sugerencia, con el método del
dueño, y sabe cuántas semanas le faltan para que la app pruebe modelos.

**Why this priority**: evita que un negocio nuevo quede sin nada (ruta 7), sin inventar una
mejora que no se puede medir.

**Independent Test**: se recorta la tabla de una tienda a 6 semanas y se revisa que todos los
productos salgan con origen método del dueño y que se informen 7 semanas faltantes.

**Acceptance Scenarios**:

1. **Given** una tabla con menos de 2 semanas de ventas, **When** se pide la sugerencia, **Then**
   no se entrega sugerencia y se dice que el archivo no alcanza.
2. **Given** una tabla con 2 a 13 semanas, **When** se pide la sugerencia, **Then** todos los
   productos salen con el método del dueño y se informa cuántas semanas faltan para 13.

---

### HU-4 - Ver la historia de un producto (Priority: P2)

Para cada producto se entrega su venta por día y lo que pronosticaron el agente y el dueño en las
semanas medidas, para verlo en la app (HU-15 de las historias de usuario).

**Why this priority**: ayuda a confiar en la sugerencia, pero la app puede sugerir sin esto.

**Independent Test**: para un producto se entregan las fechas, la venta y los dos pronósticos, con
el mismo largo.

**Acceptance Scenarios**:

1. **Given** un producto con historia, **When** se pide su serie, **Then** cada fecha trae venta
   (`medido`) y pronósticos (`estimado`) solo para los días en que el motor pronosticó.

---

### HU-5 - Empresa de ejemplo y demo con datos reales (Priority: P3)

El equipo prepara, con un script y solo datos reales de FreshRetailNet: la empresa de ejemplo (las
40 tiendas del notebook en formato genérico), la tienda de la demo y los 7 archivos diarios para
cerrar el día.

**Why this priority**: la demo y la ruta 3 dependen de esto, pero el producto funciona sin ello.

**Independent Test**: el script genera la tabla de la empresa de ejemplo, la tabla de la tienda
de la demo y 7 archivos diarios del 26-06-2024 al 02-07-2024.

**Acceptance Scenarios**:

1. **Given** los archivos de FreshRetailNet, **When** se corren las 40 tiendas por separado,
   **Then** se publica la mejora de cada una y la demo usa la tienda mediana.
2. **Given** los archivos diarios generados, **When** se revisan, **Then** ninguno trae fechas
   posteriores a su propio día.

---

### Edge Cases

- **Producto nuevo** (empezó a venderse hace poco): los días antes de su primera venta no cuentan
  como historia. Si tiene menos de 8 semanas, sale «historia insuficiente» (RN-004 de la spec 002).
- **Día sin ninguna venta en todo el negocio** (por ejemplo, domingo cerrado): cuenta como venta
  cero. El motor ya repite el patrón por día de la semana.
- **Mañana cae en un día en que el negocio nunca vende**: sale igual; la sugerencia será cero o
  cercana a cero. Marcar días cerrados es de la spec 004.
- **Producto sin venta hace una semana**: lo que haría el dueño queda vacío, con el aviso de la
  spec 002.
- **Cantidades negativas, fechas que no se leen o filas repetidas**: no llegan aquí. La revisión
  del archivo (spec 004) las descarta y las cuenta antes de llamar al motor.
- **Tabla con varios locales**: el modelo global aprende con todos los productos de todos los
  locales, como en el notebook con las 40 tiendas.
- **Columna opcional a medias** (por ejemplo, descuento solo en algunos días): los días sin dato
  quedan como dato faltante, como hace el notebook con los descuentos anómalos (RO-008).

## Requirements *(mandatory)*

### Functional Requirements

- **RF-001**: El sistema DEBE recibir una tabla de ventas por día con fecha, producto y cantidad
  obligatorios, local opcional (si falta, un solo local) y, opcionales, categoría, fracción del
  día con stock, descuento, feriado y promoción.
- **RF-002**: El sistema DEBE usar solo las columnas opcionales que vienen. Una columna que no
  viene no se inventa ni se rellena.
- **RF-003**: El sistema DEBE calcular la sugerencia para el día siguiente a la última fecha con
  ventas de la tabla.
- **RF-004**: El sistema DEBE aplicar el motor de la spec 001 sin cambiar sus reglas: la misma
  clasificación de la demanda, los mismos candidatos, la elección por tipo con el margen de 2 %,
  la marca «por encargo» y la cantidad según costos.
- **RF-005**: Cada fila de la sugerencia DEBE seguir las reglas RN-002 a RN-010 de la spec 002:
  origen, cantidad sugerida, lo que haría el dueño, explicación, avisos y orden.
- **RF-006**: El sistema DEBE entregar un diagnóstico con el error del agente, el error de repetir
  la semana pasada y la mejora, en total y por tipo de demanda, eligiendo el modelo en 4 semanas y
  midiendo en las 4 siguientes. Cada cifra va marcada `medido`.
- **RF-007**: Con menos de 2 semanas de ventas, el sistema NO DEBE entregar sugerencia y DEBE
  decir que la historia no alcanza.
- **RF-008**: Con 2 a 13 semanas de ventas, el sistema DEBE sugerir con el método del dueño para
  todos los productos y DEBE informar cuántas semanas faltan para 13.
- **RF-009**: Desde 13 semanas, el sistema DEBE usar el motor completo.
- **RF-010**: La historia de cada producto DEBE contarse desde su primera venta.
- **RF-011**: El sistema DEBE corregir los quiebres solo cuando la tabla trae la fracción del día
  con stock, con la regla de la spec 001 (RO-016). Si no la trae, DEBE informar que no se
  corrigieron.
- **RF-012**: El sistema DEBE entregar, para cada producto, su venta por día y los pronósticos del
  agente y del dueño en las semanas medidas.
- **RF-013**: El sistema DEBE recibir uno de los 3 escenarios de costos existentes y marcarlo
  `supuesto`.
- **RF-014**: El equipo DEBE poder generar desde FreshRetailNet, con un solo script: la tabla de
  la empresa de ejemplo (40 tiendas), la distribución de la mejora por tienda, la tabla de la
  tienda mediana y 7 archivos diarios del 26-06-2024 al 02-07-2024. Los archivos generados no se
  suben al repositorio.

### Reglas de negocio

- **RN-001 Sin mirar el futuro**: según el principio II (constitución 3.0.1), la sugerencia de
  mañana usa solo lo registrado hasta hoy, los datos fijos del producto, el calendario de mañana y
  lo planificado para mañana (feriado, promoción, descuento), declarado como supuesto.
- **RN-002 Igual al notebook**: con las entradas de FreshRetailNet (incluidos los quiebres y lo
  planificado), la elección de modelo de cada producto y el pronóstico del primer día de la prueba
  final DEBEN ser iguales a los del motor actual.
- **RN-003 Los datos no se corrigen**: el motor no cambia ni rellena ventas (principio IV).
- **RN-004 Sin datos personales**: la tabla de entrada no trae datos de personas (principio VIII).

### Key Entities

- **Tabla de ventas**: una fila por local, producto y día, con la cantidad vendida y las columnas
  opcionales.
- **Sugerencia de mañana**: una fila por local y producto, con las columnas de la spec 002.
- **Diagnóstico**: errores del agente y del dueño, mejora, periodo medido, conteo por origen y
  detalle por tipo de demanda.
- **Serie de producto**: fechas, venta y pronósticos de un producto.
- **Franja de historia**: no alcanza, método del dueño o motor completo, con las semanas que faltan.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Con FreshRetailNet, la elección de modelo y el pronóstico del primer día coinciden
  con el motor actual en el 100 % de las 2.481 series.
- **SC-002**: Cambiar cualquier venta desde el día sugerido en adelante no cambia ninguna cifra
  de la sugerencia.
- **SC-003**: Las 36 pruebas existentes siguen pasando.
- **SC-004**: Con la tabla de una tienda (unos 60 productos y 13 semanas), la sugerencia y el
  diagnóstico están listos en menos de 30 segundos.
- **SC-005**: La mejora de las 40 tiendas, tienda por tienda, queda publicada con la etiqueta
  `medido`, y la demo usa la mediana.

## Assumptions

- La revisión del archivo, la confirmación de columnas y de productos, y la elección de qué
  productos entran (por ejemplo, solo los que duran un día) ocurren antes, en la spec 004.
- 13 semanas sale de las ventanas del motor: necesita 12 semanas y un día (4 de arranque y 8 para
  elegir y medir); la semana extra da margen.
- Los días sin ninguna venta del negocio cuentan como venta cero; los días cerrados se marcan en
  la spec 004.
- Los datos de FreshRetailNet se descargan como dice el README (CC BY 4.0, con cita).
- Fuera de esta spec: cambios a las reglas del motor, pantallas, cuentas, IA y la corrección de
  quiebres a partir de la hora del agotado.
