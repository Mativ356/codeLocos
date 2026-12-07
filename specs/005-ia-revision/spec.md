# Feature Specification: IA en la revisión del archivo

**Feature Branch**: `005-ia-revision`

**Created**: 2026-12-07

**Status**: Implementada

**Input**: [Servilleta 005](servilleta.md) de Matías (aprobada el 2026-12-07 con sus 5 decisiones).
La IA propone las columnas, propone la duración de cada producto y explica la revisión del
archivo en palabras, sobre la API de la [spec 004](../004-api-web/spec.md).

## Contexto y decisiones tomadas

- **Sobre la 004, sin cambiar sus reglas**: el veredicto, las líneas que no se usan, las ventas y
  todas las cifras siguen saliendo de las reglas de la 004. La IA agrega propuestas y un texto.
- **Decisiones del 2026-12-07** (servilleta, aprobadas las 5):
  1. **Alcance**: columnas, duración y explicación; nada más.
  2. **Proveedores**: `qwen4-35b-a3b` principal y `glm-5.4` de respaldo, por el endpoint
     compatible con OpenAI de Model Studio (Alibaba, Singapur). Jev (Typesafe) entra solo si
     mejora la propuesta de duración en la medición.
  3. **Privacidad**: se declara en la app y en el README qué se manda y a quién; la constitución
     no cambia. Las columnas que parecen datos de personas no se mandan.
  4. **Llamadas en el momento**, con un tiempo máximo, no en segundo plano.
  5. **Tiempo**: la 005 se hace antes de la 006, con el método completo.
- **Cuota**: 1 millón de fichas gratis por modelo en `qwen4-35b-a3b` y en `glm-5.4`. Las pruebas
  de desarrollo usan `glm-5.4`; la medición usa los dos.
- **Las reglas de la 004 ya aciertan encabezados comunes** («descripcion», «sucursal», «familia»,
  «cant»). La IA solo sirve si acierta donde las reglas no: encabezados que no reconocen
  («Glosa», «Detalle», «Bodega») y trampas («Nombre Cliente», que las reglas toman como
  producto). La medición incluye esos casos.
- **La demo no sirve para medir la duración**: sus productos y categorías son códigos («116»,
  «280»), porque FreshRetailNet viene anonimizado. La duración se mide con una lista escrita por
  nosotros, marcada **ilustrativa**.

## User Scenarios & Testing *(mandatory)*

### Historia A - Que la app reconozca mis columnas aunque se llamen distinto (Priority: P1)

La persona sube el archivo tal como sale de su caja. La app propone qué columna es cada dato
aunque los encabezados no se parezcan a «fecha», «producto» o «cantidad», y la persona corrige
lo que quiera antes de revisar. Cubre la parte de IA de HU-06.

**Why this priority**: es el primer contacto con la app; si la propuesta falla, la persona tiene
que asignar todo a mano.

**Independent Test**: subir un archivo con encabezados «Fec. Emisión; Glosa; Cant. Vendida;
Bodega; Rubro» y recibir la asignación correcta, marcada como propuesta por la IA.

**Acceptance Scenarios**:

1. **Given** un archivo con encabezados que las reglas no reconocen, **When** se sube con la IA
   configurada, **Then** la propuesta asigna cada dato a su columna y dice que salió de la IA.
2. **Given** un archivo con una columna «Nombre Cliente» y otra «Descripción», **When** se sube,
   **Then** el producto es «Descripción», y «Nombre Cliente» no se asigna ni se manda a la IA si
   sus valores parecen datos de personas.
3. **Given** la IA sin configurar, sin respuesta a tiempo o con una respuesta que no sirve,
   **When** se sube el archivo, **Then** la propuesta es la de las reglas, como en la 004, y lo
   dice.

---

### Historia B - Que la app proponga cuánto dura cada producto (Priority: P1)

Al aprobarse el archivo, la persona ve sus productos con una duración propuesta por la IA a
partir del nombre, la categoría y el rubro, y solo corrige las excepciones. Cubre la parte de IA
de HU-09.

**Why this priority**: con muchos productos, marcar a mano los de varios días es lento, y un
producto de varios días que entra al motor recibe una sugerencia sin sentido.

**Independent Test**: aprobar un archivo de una panadería con «Marraqueta», «Hallulla» y «Torta
de mil hojas» y ver «1 día», «1 día» y «varios días», cada uno marcado **propuesta** y propuesto
por la IA.

**Acceptance Scenarios**:

1. **Given** un archivo aprobado, **When** la persona abre sus productos, **Then** cada uno trae
   la duración propuesta y de dónde salió (IA o regla).
2. **Given** un producto sobre el que la IA no responde, **When** se ve la lista, **Then** queda
   en «1 día», propuesto por la regla, como en la 004.
3. **Given** la duración propuesta por la IA, **When** la persona la cambia o confirma, **Then**
   todo sigue como en la 004: solo los de un día confirmados entran al motor.

---

### Historia C - Que la app me explique la revisión en palabras (Priority: P1)

Con el veredicto, la persona lee un texto corto que le dice qué encontró la app, qué no se usará
y qué cambiar en su sistema, sin tener que interpretar la lista de problemas. Cubre la parte de
IA de HU-07, HU-35, HU-36 y HU-37.

**Why this priority**: un rechazo sin explicación deja a la persona sin saber qué hacer.

**Independent Test**: revisar un archivo con líneas repetidas y cantidades negativas y leer un
texto que nombra los dos problemas con sus conteos, idénticos a los de la revisión.

**Acceptance Scenarios**:

1. **Given** cualquier veredicto, **When** termina la revisión, **Then** la respuesta trae una
   explicación marcada como escrita por la IA.
2. **Given** una explicación de la IA con un número que la revisión no tiene, **When** se valida,
   **Then** se descarta y la persona ve la explicación armada por reglas con los textos de la
   revisión.
3. **Given** un archivo corregido que se vuelve a subir (HU-36), **When** se revisa, **Then** la
   explicación habla solo de los problemas que quedan.

---

### Edge Cases

- **Respuesta que no es JSON o con columnas que no existen**: se descarta entera y van las reglas.
- **La IA asigna la misma columna a dos datos**: se descarta entera.
- **La IA propone una columna que se excluyó por parecer datos de personas**: se descarta entera.
- **Principal sin cuota o con error**: se intenta el respaldo; si también falla, las reglas.
- **Respaldo que solo responde razonando**: no se le manda la opción que apaga el razonamiento.
- **Muchos productos**: la duración se pide en tandas; una tanda que falla deja esos productos en
  «1 día» por la regla, y las demás tandas valen.
- **Nombre de producto que la IA devuelve escrito distinto**: no se usa; solo valen los nombres
  exactos que se mandaron.
- **Explicación vacía o demasiado larga**: se descarta.
- **Archivo rechazado antes de leer las líneas** (no se puede leer, faltan columnas): la
  explicación usa los motivos del rechazo.
- **Fechas en el texto**: una fecha escrita en otro formato («25 de junio de 2024») cuenta como
  número que se valida contra las fechas de la revisión.

## Requirements *(mandatory)*

### Functional Requirements

**Configuración**

- **RF-001**: La IA DEBE ser opcional. Sin `DASHSCOPE_API_KEY`, la app DEBE funcionar como en la
  spec 004, con la sola diferencia de RF-007, y todas sus pruebas DEBEN pasar.
- **RF-002**: Cada llamada DEBE ir primero al modelo principal y, si falla (error, sin cuota,
  respuesta que no sirve o tiempo agotado), al de respaldo; si también falla, se usan las reglas.
  El detalle técnico va al registro; la persona solo ve de dónde salió la propuesta o el texto.
- **RF-003**: Cada llamada DEBE tener un tiempo máximo configurable (por omisión, 15 segundos).
- **RF-004**: Los extras de `IA_EXTRAS` DEBEN mandarse solo al modelo principal.
- **RF-005**: Cada parte (columnas, duración, explicación) DEBE poder apagarse por separado en la
  configuración. Una parte que en la medición no mejora a las reglas queda apagada por omisión.

**Qué se manda (principio VIII)**

- **RF-006**: A la IA se le DEBE mandar solo:
  - para las columnas: los encabezados y hasta 5 valores de ejemplo por columna;
  - para la duración: el rubro, y el nombre y la categoría de cada producto;
  - para la explicación: el veredicto, el resumen, los motivos, las observaciones y los problemas
    con su conteo y su ejemplo, tal como los guarda la revisión.

  Nunca el archivo completo, el nombre de la empresa, los locales con sus horarios ni datos de la
  cuenta.
- **RF-007**: Al subir un archivo, la app DEBE marcar las columnas que parecen datos de personas:
  aquellas donde la mayoría de los valores de ejemplo con texto parecen RUT, correo o teléfono.
  Esas columnas no se mandan a la IA y no se proponen como ningún dato, tampoco por las reglas
  (con o sin IA), y la respuesta avisa cuáles son. La persona igual puede asignarlas a mano.
- **RF-008**: La respuesta de la subida DEBE decir, cuando se usó la IA, qué se mandó y a quién
  («encabezados y 5 valores por columna a Model Studio de Alibaba Cloud»), y el README DEBE
  decirlo para las tres partes.

**Columnas**

- **RF-009**: Al subir un archivo de historia, la propuesta de columnas DEBE pedirse a la IA y,
  si no sirve, salir de las reglas de la 004. La respuesta DEBE decir el origen: `ia` o `reglas`.
- **RF-010**: Una propuesta de la IA solo sirve si cada columna que nombra existe en el archivo,
  no está excluida y no se repite. Si no, se descarta entera.
- **RF-011**: El archivo del cierre DEBE seguir usando la asignación del archivo aprobado (RF-033
  de la 004), sin IA.

**Duración**

- **RF-012**: Al aprobarse un archivo de historia, la app DEBE pedir a la IA la duración de cada
  producto («1 día» o «varios días»). Cada producto DEBE guardar de dónde salió su duración
  propuesta: `ia` o `regla`. Lo que no responda la IA queda en «1 día», `regla`.
- **RF-013**: La duración DEBE pedirse en tandas de un tamaño configurable, y cada tanda vale por
  sí sola.
- **RF-014**: La propuesta de la IA DEBE quedar **propuesta** hasta que la persona confirme, como
  en la 004 (RF-018); la IA nunca confirma.
- **RF-015**: Los productos nuevos que llegan en un cierre parten en «1 día» por la regla, como en
  la 004, sin IA.

**Explicación**

- **RF-016**: Al dar el veredicto de un archivo de historia, cualquiera que sea, la app DEBE pedir
  a la IA una explicación corta (hasta unas 120 palabras), en español de Chile y tuteando, que
  diga qué encontró, qué no se usará y qué hacer.
- **RF-017**: Cada número del texto de la IA, fechas incluidas, DEBE estar entre los números de la
  revisión. Si no, o si el texto está vacío o es demasiado largo, se descarta y la explicación se
  arma por reglas con los textos de la revisión (principio VI).
- **RF-018**: La explicación DEBE guardarse con la revisión, con su origen (`ia` o `reglas`), y
  devolverse donde hoy se devuelve la revisión.

**Medición**

- **RF-019**: Un comando DEBE medir las tres partes contra las reglas, con los modelos reales y
  con 3 conjuntos de prueba escritos por nosotros, marcados como ilustrativos:
  - unos 15 juegos de encabezados de cajas y planillas chilenas, con su asignación correcta y
    trampas;
  - unos 60 productos de los 5 rubros, con su duración;
  - las revisiones de la demo y de los archivos con problemas de las pruebas de la 004.

  Informa aciertos, tiempos y fichas por parte y por modelo. Los resultados se anotan en las
  tareas.

### Reglas de negocio

- **RN-001 La IA no decide** (principio III): propone columnas y duraciones que la persona
  confirma, y escribe un texto; nunca cambia el veredicto, una línea ni una cifra.
- **RN-002 La IA no corrige datos** (principio IV): no se le pide limpiar ni completar nada.
- **RN-003 Cifras** (principio VI): la explicación no agrega cifras; las que nombra son las de la
  revisión, con sus etiquetas. El texto va marcado como escrito por IA.
- **RN-004 Datos de personas**: un valor parece RUT si tiene la forma «12.345.678-5» o
  «12345678-5»; correo, si tiene «@» y un dominio; teléfono, si tiene 8 o más dígitos con «+56»
  o empieza con 9 y tiene 9 dígitos. Es una regla simple y declarada: puede dejar pasar formas
  raras.
- **RN-005 Mejora medida** (principio I): una parte se usa por omisión solo si en la medición
  acierta más que las reglas:
  - **columnas**: más datos bien asignados en el conjunto de encabezados;
  - **duración**: más productos bien clasificados que dejar todos en «1 día»;
  - **explicación**: todas las del conjunto pasan la validación de números y nombran cada
    problema y cada motivo con su conteo.

### Key Entities

- **Producto** (spec 004): suma de dónde salió su duración propuesta (`ia` o `regla`).
- **ArchivoVentas.revision** (spec 004): suma la explicación con su origen, y la subida guarda el
  origen de la propuesta de columnas.
- **Proveedor de IA**: un modelo con su dirección y su clave, principal o respaldo. No se guarda
  en la base: sale de la configuración.

### Cobertura (principio VII)

| Historia | En esta spec | Qué queda fuera |
|---|---|---|
| HU-06 Confirmar mis columnas | La propuesta con IA | La columna de agotado |
| HU-07 Saber si mi archivo sirve | La explicación en palabras | Ver en qué paso va mientras analiza (frontend) |
| HU-08 Saber qué líneas no se usan | La explicación nombra cada problema | Anuladas, precio cero y códigos que no son productos |
| HU-09 Revisar mis productos | La duración propuesta con IA | Los productos nuevos de un cierre |
| HU-35, HU-36 Qué cambiar y volver a subir | La explicación de cada revisión | — |
| HU-37 Qué mejorar | La explicación de las observaciones | «Productos con dos nombres» |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Sin clave de IA, las pruebas de la 004 (272) y las de antes (76) pasan sin cambios.
- **SC-002**: Con un proveedor falso, ninguna prueba manda a la IA una columna con RUT, correo o
  teléfono, ni datos fuera de RF-006.
- **SC-003**: Ninguna explicación con un número que no está en la revisión llega a la persona.
- **SC-004**: En la medición, cada parte que queda encendida mejora a las reglas según RN-005, y
  las cifras se anotan como **medidas** sobre conjuntos **ilustrativos**.
- **SC-005**: Subir y revisar la demo con la IA tarda, cada uno, como máximo el tiempo máximo más
  unos segundos; el tiempo típico se mide y se anota.
- **SC-006**: Las fichas que gasta la demo completa (subir, revisar y proponer duraciones) se
  miden y se anotan.

## Assumptions

- Los proveedores procesan lo que se les manda para responder. Typesafe declara que no entrena
  con los datos de sus clientes; la política de Alibaba Cloud se revisa y se cita en el README.
- Los conjuntos de prueba son nuestros: no vienen de clientes reales y se marcan ilustrativos.
- Las pruebas automáticas no usan la red; la medición con modelos reales es manual.
