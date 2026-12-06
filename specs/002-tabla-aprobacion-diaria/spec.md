# Feature Specification: Tabla diaria de aprobación de cantidades

**Feature Branch**: `main` (sin rama propia)

**Created**: 2026-12-06

**Status**: Draft

**Input**: Implementa el cambio propuesto P-01 (aprobación humana) de
[specs/001-motor-pronostico-existente/spec.md](../001-motor-pronostico-existente/spec.md).
Para una tienda y un día, entrega una tabla por producto con la cantidad sugerida, lo que haría
el dueño, una explicación corta y una columna para que la persona apruebe o escriba otra
cantidad. La tabla se exporta para abrirla en una planilla. **No cambia el motor.**

## Contexto y decisiones tomadas

- **Motor**: se usa tal como lo documenta la spec 001 (reglas RO-001 a RO-038). Esta
  funcionalidad solo toma sus resultados y los presenta.
- **Datos**: cliente A (FreshRetailNet-50K), el único que tiene stock por hora y cantidades según
  costos (spec 001, RO-036).
- **Decisiones del 2026-12-06** (respuestas a las preguntas previas):
  1. **Costos**: se elige un escenario de costos por tienda, entre los tres existentes. La tabla
     lo muestra como `supuesto`.
  2. **Productos con problemas de datos**: llevan cantidad sugerida y además un aviso.
  3. **Alcance**: la funcionalidad termina al exportar. No lee la planilla de vuelta.
  4. **Formato de las cantidades**: se muestran con un decimal, sin convertir a unidades enteras.
  5. **Historia insuficiente** (cambio posterior, mismo día): un producto con menos de 8 semanas
     de historia lleva como sugerencia lo que haría el dueño, con la marca y su aviso, en vez de
     quedar sin sugerencia (principio V).

## User Scenarios & Testing *(mandatory)*

### HU-1 - Decidir cuánto producir mañana (Priority: P1)

Cada tarde, la persona encargada de producción abre la tabla de su tienda para el día
siguiente. Ve por producto cuánto sugiere el sistema, cuánto haría el dueño y por qué.
En la columna de decisión aprueba la sugerencia o escribe otra cantidad.

**Why this priority**: es el principio III de la constitución (la persona decide) y el uso diario
de la herramienta.

**Independent Test**: se genera la tabla de una tienda para un día de la prueba final del cliente
A y se abre en una planilla. Debe tener una fila por producto, con las columnas de RF-003 y la
columna de decisión vacía.

**Acceptance Scenarios**:

1. **Given** una tienda, un día *d* y un escenario de costos, **When** se genera y exporta la
   tabla, **Then** la planilla muestra una fila por producto con la cantidad sugerida, lo que
   haría el dueño, la explicación y la columna de decisión vacía.
2. **Given** la tabla abierta, **When** la persona escribe «ok» o un número en la columna de
   decisión, **Then** la planilla lo acepta sin perder el resto de la información.

---

### HU-2 - Saber qué productos no tienen sugerencia (Priority: P2)

La persona ve de inmediato qué productos están marcados «por encargo». Esos productos no tienen
cantidad sugerida, y la explicación dice que conviene producir solo lo encargado.

**Why this priority**: evita producir según un número sin respaldo (spec 001, RO-027 y P-06).

**Independent Test**: en la tabla exportada, filtrar la columna «Por encargo» = «sí». Ninguna
de esas filas tiene cantidad sugerida.

**Acceptance Scenarios**:

1. **Given** un producto marcado «por encargo» por el motor, **When** se exporta la tabla,
   **Then** su fila dice «sí» en «Por encargo», la cantidad sugerida está vacía y la explicación
   lo dice en palabras simples.

---

### HU-3 - Saber qué productos tienen datos con problemas (Priority: P3)

La persona ve qué productos tienen problemas de datos y cuál es el problema, para revisar con más
cuidado antes de aprobar y para corregirlo en su sistema.

**Why this priority**: es el principio IV de la constitución (se audita y se avisa, no se
corrige).

**Independent Test**: en la tabla exportada, filtrar la columna «Problema de datos» que no esté
vacía. Cada fila filtrada tiene una descripción y conserva su cantidad sugerida.

**Acceptance Scenarios**:

1. **Given** un producto con filas marcadas por la auditoría en su historia, **When** se exporta
   la tabla, **Then** su fila describe el problema en «Problema de datos», tiene cantidad
   sugerida y la explicación pide revisarlo.

### Edge Cases

- **El dueño no tiene dato**: el día de referencia (*d* − 7) no hay registro del producto. La
  columna del dueño queda vacía y la explicación dice «sin venta registrada hace una semana».
- **Hubo quiebre el día de referencia**: lo que haría el dueño sigue siendo lo vendido (lo que él
  ve en su caja), y la explicación agrega «la semana pasada se acabó antes de cerrar».
- **Cantidad sugerida igual a 0**: se muestra «0,0». No se deja vacía, porque vacío significa
  «sin sugerencia».
- **El motor vuelve al método del dueño**: si para el tipo de demanda del producto ningún modelo
  mejora al menos 2 % (RO-026), la cantidad sugerida es la del dueño y la explicación lo dice.
- **El producto es «por encargo» y además tiene problemas de datos**: se marcan las dos cosas;
  la cantidad sugerida queda vacía.
- **Historia insuficiente**: un producto con menos de 8 semanas de historia antes de *d* lleva
  como sugerencia lo que haría el dueño, sin colchón. Su origen dice «historia insuficiente» y la
  explicación incluye el aviso (RN-004).
- **Historia insuficiente y sin dato del dueño**: si además no hay venta registrada en *d* − 7,
  la cantidad sugerida y la del dueño quedan vacías, y la explicación dice las dos cosas.
- **Toda la tienda tiene historia corta**: si ningún producto llega a 8 semanas, igual se exporta
  la tabla; todas las filas tienen origen «historia insuficiente».
- **Pedido imposible**: si la tienda no existe, no tiene ningún dato antes de *d* o falta el
  escenario de costos, no se exporta ninguna tabla y se muestra un mensaje que dice qué falta.
- **Ya hay datos del día *d***: no se usan. La tabla se calcula solo con datos anteriores a *d*.

## Requirements *(mandatory)*

### Requisitos funcionales (RF)

- **RF-001**: El sistema DEBE recibir una tienda, un día *d* (el día a producir) y uno de los
  tres escenarios de costos de la spec 001 (celda 45), y generar la tabla de esa tienda para *d*.
- **RF-002**: La tabla DEBE tener exactamente una fila por cada producto del catálogo de la
  tienda que tenga historia antes de *d*.
- **RF-003**: Cada fila DEBE tener estas columnas, en este orden:
  1. Producto
  2. Categoría
  3. Por encargo («sí» o vacío)
  4. Problema de datos (descripción o vacío)
  5. Origen de la sugerencia («motor», «método del dueño», «sin sugerencia» o «historia
     insuficiente»)
  6. Cantidad sugerida (estimado)
  7. Lo que haría el dueño (medido)
  8. Explicación
  9. Decisión
- **RF-004**: Sobre la tabla DEBE ir un encabezado visible con: la tienda, el día *d*, el último
  día de datos usado, el escenario de costos marcado «supuesto», la fecha en que se generó la
  tabla y la instrucción para la columna de decisión.
- **RF-005**: La cantidad sugerida DEBE ser la que calcula el motor (pronóstico + colchón según
  costos, RO-032) para el escenario elegido, salvo en los casos de RN-002 a RN-004.
- **RF-006**: Lo que haría el dueño DEBE ser la venta registrada del producto en el mismo día de
  la semana anterior (*d* − 7), igual que el método del dueño del motor (RO-019 y RO-020).
- **RF-007**: El sistema DEBE marcar «por encargo» los productos que el motor marca así
  (RO-027), sin cantidad sugerida.
- **RF-008**: El sistema DEBE llenar «Problema de datos» en los productos que tengan, en la
  historia usada, al menos una fila marcada por la auditoría (RO-007 y RO-008). La descripción
  dice qué problema es y cuántos días afecta.
- **RF-009**: Cada fila DEBE llevar una explicación en lenguaje simple, según RN-006.
- **RF-010**: La columna «Decisión» DEBE exportarse vacía en todas las filas.
- **RF-011**: El sistema DEBE exportar la tabla en un archivo que se abra directamente en una
  planilla de uso común. Las tildes y la ñ se deben ver bien, y las cantidades se deben reconocer
  como números, no como texto.
- **RF-012**: Si el pedido no se puede cumplir (ver los casos límite), el sistema NO DEBE
  exportar ninguna tabla y DEBE decir qué falta.

### Reglas de negocio (RN)

- **RN-001 Sin mirar el futuro**: toda cifra de la tabla usa solo datos anteriores al día *d*
  (principio II). El último día de datos que muestra el encabezado es *d* − 1 o anterior.
- **RN-002 Le gana al dueño o no se usa**: si para el tipo de demanda del producto el motor
  vuelve al método del dueño (RO-026), la cantidad sugerida es igual a lo que haría el dueño, sin
  colchón, y el origen dice «método del dueño» (principio V).
- **RN-003 Por encargo**: un producto «por encargo» no tiene cantidad sugerida y su origen dice
  «sin sugerencia» (P-06).
- **RN-004 Historia insuficiente**: con menos de 56 días de historia antes de *d* (RO-012), el
  motor no tiene con qué demostrar que le gana al dueño. Por eso la cantidad sugerida es igual a
  lo que haría el dueño, sin colchón, el origen dice «historia insuficiente» y la explicación
  lleva el aviso (principio V). Si tampoco hay venta en *d* − 7, la sugerencia queda vacía.
- **RN-005 Los datos con problemas se avisan, no se corrigen**: la tabla avisa, pero nunca muestra
  un dato del cliente modificado. La cantidad sugerida de esos productos se calcula igual que la
  de los demás, con el motor sin cambios (principio IV; spec 001, RO-008).
- **RN-006 Explicación**: tiene como máximo 160 caracteres y no usa términos técnicos (WAPE,
  ADI, CV², cuantil, razón crítica, boosting, Holt-Winters, TSB, modelo global). Según el
  origen, dice:
  - **motor**: cuánto se espera vender, cuánto se sugiere y si se sugiere más o menos que lo
    esperado porque en este escenario cuesta más que falte o que sobre. Ejemplo: «Se espera
    vender 12,3. Se sugiere 13,1: que falte cuesta más que que sobre.»
  - **método del dueño**: «El sistema no mejora lo suficiente en este producto; se sugiere lo
    mismo que la semana pasada.»
  - **sin sugerencia**: «Ventas muy irregulares: producir solo lo encargado.»
  - **historia insuficiente**: «Menos de 8 semanas de ventas: se sugiere lo mismo que la
    semana pasada.»
  - Si hay problema de datos, agrega «Revisar: hay datos con problemas.»
- **RN-007 Formato de las cantidades**: la cantidad sugerida y lo que haría el dueño se muestran
  con un decimal y nunca son negativas. Una cantidad sin dato se deja vacía; un cero es «0,0».
- **RN-008 Cifras con etiqueta**: los títulos de las columnas y el encabezado dicen si cada cifra
  es medida, estimada o supuesta: sugerida = estimado, dueño = medido, escenario = supuesto
  (principio VI).
- **RN-009 La persona decide**: ninguna cantidad se da por aprobada en la tabla. La columna de
  decisión acepta «ok» (aprueba la sugerencia) o un número (otra cantidad). El encabezado lo
  explica (principio III).
- **RN-010 Orden de las filas**: primero los productos con problema de datos, luego los «por
  encargo» y luego el resto. Dentro de cada grupo se ordenan por producto.
- **RN-011 Sin datos personales**: la tabla no contiene datos de personas. Usa los
  identificadores de tienda, producto y categoría de la fuente (principio VIII).

### Key Entities

- **Pedido de tabla**: tienda, día *d* y escenario de costos.
- **Fila de producto**: producto, categoría, marcas (por encargo, problema de datos), origen,
  cantidad sugerida, cantidad del dueño, explicación y decisión.
- **Encabezado**: tienda, día *d*, último día de datos, escenario (supuesto), fecha de
  generación e instrucción de decisión.
- **Escenario de costos**: uno de los tres de la spec 001 (margen y recuperación); se trata como
  `supuesto`.

## Success Criteria *(mandatory)*

### Criterios de aceptación (CA)

Todos se comprueban abriendo la tabla exportada en una planilla, sin leer código. Para probarlos
se usa cualquier tienda del cliente A con *d* = 2024-06-26, el primer día de la prueba final
(spec 001, RO-R01).

- **CA-01**: La planilla abre el archivo sin pasos extra. Las tildes y la ñ se ven bien, y las
  cantidades se pueden sumar como números. (RF-011)
- **CA-02**: El encabezado muestra la tienda, el día *d*, el último día de datos, el escenario de
  costos con la palabra «supuesto», la fecha de generación y la instrucción de decisión.
  (RF-004, RN-008)
- **CA-03**: El último día de datos del encabezado es anterior al día *d*. (RN-001)
- **CA-04**: Las columnas son exactamente las nueve de RF-003, en ese orden. Las de cantidad
  dicen «estimado» y «medido» en su título. (RF-003, RN-008)
- **CA-05**: No hay dos filas con el mismo producto. (RF-002)
- **CA-06**: La columna «Decisión» está vacía en el 100 % de las filas. (RF-010, RN-009)
- **CA-07**: Toda fila con «Por encargo» = «sí» tiene la cantidad sugerida vacía y el origen
  «sin sugerencia». Ninguna fila sin esa marca tiene ese origen. (RF-007, RN-003)
- **CA-08**: Toda fila con «Problema de datos» lleno tiene cantidad sugerida, salvo que también
  sea «por encargo» o que su cantidad del dueño esté vacía, y su explicación contiene «Revisar».
  (RF-008, RN-005, RN-006)
- **CA-09**: Toda fila con origen «método del dueño» o «historia insuficiente» tiene la cantidad
  sugerida igual a lo que haría el dueño (las dos vacías si el dueño no tiene dato). (RN-002,
  RN-004)
- **CA-10**: Ninguna cantidad es negativa y todas tienen exactamente un decimal. La cantidad
  sugerida solo está vacía en filas con origen «sin sugerencia» o con la cantidad del dueño
  vacía. (RN-007)
- **CA-16**: Toda fila con origen «historia insuficiente» tiene en la explicación el aviso
  «Menos de 8 semanas de ventas». (RN-004, RN-006)
- **CA-11**: Ninguna explicación supera los 160 caracteres ni contiene los términos técnicos
  de RN-006. (RN-006)
- **CA-12**: Las filas siguen el orden de RN-010: primero las que tienen problema de datos,
  luego las «por encargo» y luego el resto. (RN-010)
- **CA-13**: Al escribir «ok» o un número en la columna de decisión de cualquier fila, la
  planilla lo acepta y no cambia ninguna otra celda. (HU-1)
- **CA-14**: Lo que haría el dueño de 5 productos tomados al azar coincide con su venta
  registrada del día *d* − 7 en los datos de origen. La comprobación se hace mirando los datos de
  origen, no el código. (RF-006)
- **CA-15**: Ninguna columna contiene nombres, correos ni otros datos de personas. (RN-011)

## Assumptions

- La persona que decide sabe abrir y filtrar una planilla.
- El motor ya entrega, por producto y día, el pronóstico, la cantidad según costos, el tipo de
  demanda, el modelo elegido y la marca «por encargo» (spec 001). Esta funcionalidad no los
  recalcula de otra forma.
- Con los datos del cliente A, las cantidades están en la escala del publicador, no en unidades
  (spec 001, S-09). El encabezado lo avisa.
- El separador decimal sigue la costumbre local de quien abre la planilla (en Chile, la coma).
- Se exporta una tabla por tienda y por día.

## Fuera de alcance

- Cambiar el motor o el notebook (spec 001).
- Leer la planilla de vuelta, validar las decisiones o guardar la cantidad final.
- Pedir el margen por producto (P-08). Se usa un escenario supuesto por tienda.
- Calcular una cantidad para los productos «por encargo» o registrar lo encargado (P-06).
- Convertir cantidades a unidades enteras (P-09).
- El cliente B (Online Retail II): no tiene costos ni cantidades (spec 001, RO-036).
- Varias tiendas o varios días en una misma tabla.
- Enviar la tabla a alguien de forma automática, avisos o recordatorios.
- Una pantalla o aplicación propia: la tabla se abre en una planilla.
- Corregir datos del cliente (principio IV).
