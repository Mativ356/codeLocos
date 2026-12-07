# Feature Specification: API web

**Feature Branch**: `004-api-web`

**Created**: 2026-12-07

**Status**: Implementada (2026-12-07)

**Input**: [Servilleta 004](servilleta.md) de Matías (aprobada el 2026-12-07 con sus 6 decisiones).
La app web alrededor del motor genérico (spec 003): una API que recorre las rutas 1 y 2 de las
[historias de usuario](../../docs/historias-de-usuario.md), de registrarse a aprobar la primera
producción, y después cerrar el día y ver cómo resultó.

## Contexto y decisiones tomadas

- **Motor**: se usa el de la spec 003 sin cambios. Esta funcionalidad guarda los datos de la
  empresa, arma su tabla de ventas, llama al motor y guarda lo que devuelve.
- **Quién la usa**: el frontend diseñado en Figma, que se conecta en la spec 006. La API sigue
  esas pantallas para que el frontend no la tenga que cambiar. Esta spec no incluye pantallas.
- **Contrato**: la lista de rutas de la API y sus respuestas, pantalla por pantalla, va en el plan
  (`contracts/`), porque es diseño y no requisito.
- **Historias**: los números HU-01 a HU-66 y las rutas son los de
  [historias-de-usuario.md](../../docs/historias-de-usuario.md).
- **Decisiones del 2026-12-07** (servilleta, aprobadas las 6):
  1. **Principio VIII enmendado** (constitución 4.0.0): los datos de ventas no llevan datos de
     personas; la cuenta guarda solo nombre, correo y contraseña con hash y se puede borrar; el
     archivo original se procesa y se borra.
  2. **Ciclo diario**: primero se cierra el día *d* y después se aprueba *d* + 1. Figma muestra el
     orden al revés; eso obligaría al motor a pronosticar dos días adelante, y no lo hace. El texto
     de Figma se ajusta en la spec 006.
  3. **Cantidades en unidades**: si las ventas de la empresa son números enteros, la cantidad que
     se propone aprobar es la sugerida redondeada a la unidad en la dirección de los costos.
  4. **Rubro → escenario de costos**: cada rubro usa uno de los 3 escenarios que ya existen,
     marcado `supuesto`.
  5. **Fuera de alcance**: la lista de «Fuera de esta spec». Lo que entra alcanza para la demo
     completa.
  6. **Spec 006 reservada** para conectar el frontend.

### Fechas de la demo

El archivo de la tienda de la demo trae ventas hasta el 25-06-2024. La app sugiere y la persona
aprueba la producción del 26-06-2024. Al cerrar el 26-06 con sus ventas, la app vuelve a aprender
y sugiere el 27-06. La app siempre muestra la fecha («Producción del 26-06-2024»), nunca solo
«mañana».

## User Scenarios & Testing *(mandatory)*

Las historias de esta spec van con letras (A a H) para no confundirlas con las HU de Figma.

### Historia A - Crear mi cuenta y mi empresa (Priority: P1)

Una persona se registra con su nombre, correo y contraseña, define su empresa (nombre, rubro, si
produce o compra, y sus locales con días y horas de atención) y llega a su panel, que solo deja
subir ventas. Cubre HU-01, HU-02, HU-03 y HU-65.

**Why this priority**: sin cuenta y empresa no hay dónde guardar nada; es el inicio de la demo.

**Independent Test**: registrarse, crear la empresa, cerrar sesión, volver a entrar y llegar al
panel de esa empresa.

**Acceptance Scenarios**:

1. **Given** un correo nuevo, **When** la persona se registra, **Then** queda con la sesión
   iniciada y el siguiente paso es definir su empresa.
2. **Given** un correo que ya tiene cuenta, **When** alguien intenta registrarse con él, **Then**
   no se crea otra cuenta y la respuesta ofrece iniciar sesión.
3. **Given** una cuenta sin empresa, **When** inicia sesión, **Then** el siguiente paso es
   definir la empresa; **Given** una cuenta con empresa, **Then** es el panel.
4. **Given** una sesión iniciada, **When** la persona cierra sesión, **Then** ninguna ruta
   privada responde con esa sesión.

---

### Historia B - Subir mis ventas y saber si sirven (Priority: P1)

La persona sube el archivo de ventas tal como sale de su caja (CSV o Excel). La app propone qué
columna es cada dato, muestra las primeras filas ya leídas y, cuando la persona confirma, revisa
el archivo y da un veredicto con el detalle de lo que encontró. Cubre HU-04 a HU-08 y las rutas 4,
5 y 6.

**Why this priority**: es lo que hace que la app sirva para cualquier negocio sin preparar nada.

**Independent Test**: subir `tienda_demo.csv`, confirmar las columnas propuestas y recibir
«aprobado» con el rango de fechas, días, semanas, productos y locales.

**Acceptance Scenarios**:

1. **Given** un archivo CSV con «;», coma decimal, fechas día-mes-año y codificación Latin-1,
   **When** se sube, **Then** se lee igual que el mismo archivo en el formato de la demo.
2. **Given** un archivo, **When** la app propone las columnas, **Then** la persona ve las
   primeras filas con cada fecha escrita como la entendió la app y puede corregir cualquier
   columna antes de seguir.
3. **Given** un archivo con líneas con problemas, **When** se revisa, **Then** cada problema
   trae cuántas líneas tiene, un ejemplo y la descarga de esas líneas con su número de fila, y
   ninguna se usa.
4. **Given** un archivo con 10 días de ventas, **When** se revisa, **Then** el veredicto es
   «rechazado» y dice que se necesitan al menos 14 días y que con 90 se usa el motor completo.
5. **Given** un archivo con 60 días y sin problemas, **When** se revisa, **Then** el veredicto
   es «aprobado con observaciones» y dice cuántas semanas faltan para 90 días.
6. **Given** un archivo `.xls` o uno dañado, **When** se sube, **Then** la app dice que no lo
   puede leer y qué hacer (por ejemplo, guardarlo como `.xlsx`).

---

### Historia C - Confirmar mis productos y que la app aprenda (Priority: P1)

Con el archivo aprobado, la persona ve la lista de productos con su categoría y su venta media,
dice cuáles duran un día y cuáles varios, marca los que ya no vende y confirma. La app aprende en
segundo plano y muestra en qué paso va. Cubre HU-09 y HU-10.

**Why this priority**: el motor solo corre con productos confirmados; es el paso que desbloquea
la producción.

**Independent Test**: confirmar los productos de la demo y ver la corrida pasar de «en cola» a
«listo».

**Acceptance Scenarios**:

1. **Given** un archivo aprobado, **When** se piden los productos, **Then** cada uno trae su
   categoría, su venta media por día (`medido`) y su duración «1 día» marcada **propuesta**.
2. **Given** la lista, **When** la persona cambia varios productos a «varios días» y marca uno
   como «ya no se vende», **Then** al confirmar solo los de un día que se siguen vendiendo
   entran al motor.
3. **Given** productos confirmados, **When** la app aprende, **Then** la corrida pasa por «en
   cola», «aprendiendo» y «listo», y mientras aprende dice qué hace: agrupar los productos según
   cómo se venden, probar modelos, compararlos con repetir la semana pasada y calcular las
   cantidades.
4. **Given** una corrida que falló, **When** la persona la reintenta, **Then** vuelve a «en
   cola».

---

### Historia D - Saber si la app me sirve (Priority: P1)

Con 90 días o más, la persona ve cuánto menos se equivoca la app que repetir la semana pasada en
sus últimas 4 semanas, cuántos productos hay en cada origen y el detalle por tipo de demanda. Con
menos, ve cuántas semanas le faltan. Cubre HU-11 y las rutas 7 y 8.

**Why this priority**: es el principio V: la persona decide si la usa con una cifra medida.

**Independent Test**: con la tienda de la demo y todos sus productos confirmados como «1 día», el
diagnóstico trae la misma mejora que `docs/mejora-por-tienda.md` para esa tienda.

**Acceptance Scenarios**:

1. **Given** 90 días o más, **When** se pide el diagnóstico, **Then** trae la mejora, los
   errores, el período medido y el detalle por tipo, todo `medido`.
2. **Given** 60 días, **When** se pide el diagnóstico, **Then** no hay cifras de mejora y dice
   que faltan 5 semanas.
3. **Given** un tipo de demanda en que ningún modelo le gana al dueño por al menos 2 %, **When**
   se pide el diagnóstico, **Then** el detalle por tipo lo dice (spec 003, RO-026). Aparte, el
   conteo por origen dice cuántas filas de la producción salen con «método del dueño»; los dos no
   tienen por qué coincidir, porque el diagnóstico mide la elección de las semanas de calibración
   y la producción usa la elección final.

---

### Historia E - Revisar, cambiar y aprobar la producción (Priority: P1)

La persona ve la producción de la fecha sugerida, local por local: cada producto con la cantidad
sugerida, lo que haría el dueño, el origen y la explicación. Puede ver la historia de un
producto, cambiar cantidades con un motivo, aprobar todo o producto por producto y descargar lo
aprobado como planilla. Cubre HU-13 a HU-20.

**Why this priority**: es el corazón de la demo y el principio III.

**Independent Test**: con la demo, cambiar una cantidad, escribir un número en la fila «sin
sugerencia» (el producto 860 de la tienda 768), aprobar todo y descargar la planilla con solo lo
aprobado.

**Acceptance Scenarios**:

1. **Given** la corrida lista, **When** se pide la producción, **Then** cada fila trae las
   columnas de la spec 002, el local, la cantidad propuesta para aprobar y cuántas líneas de ese
   producto se descartaron en la revisión, en cuántos días.
2. **Given** una empresa cuyas ventas son todas enteras y el escenario de panadería, **When** la
   sugerida es 12,3, **Then** la cantidad propuesta es 13; con el escenario de frutas es 12.
3. **Given** una fila «por encargo» o sin cantidad, **When** se intenta aprobar todo, **Then**
   no se aprueba nada y se listan las filas que necesitan un número.
4. **Given** una cantidad cambiada, **When** se ve la fila, **Then** muestra la sugerencia
   original, la cantidad nueva y el motivo.
5. **Given** la producción aprobada, **When** se descarga, **Then** la planilla trae solo las
   filas aprobadas, con quién y a qué hora.
6. **Given** un producto de varios días, **When** se ve la producción, **Then** aparece con «dura
   varios días», sin cantidad y sin aprobación.

---

### Historia F - Cerrar el día (Priority: P1)

Terminado el día, la persona sube el archivo de ventas de ese día y responde una sola pregunta:
«¿produjiste lo que aprobaste?». La app deduce lo vendido, lo que sobró y lo que se agotó; la
persona corrige lo que quiera y guarda. La app vuelve a aprender y sugiere el día siguiente.
Cubre HU-22 y HU-25.

**Why this priority**: cierra la demo y hace que la app aprenda de lo que pasó.

**Independent Test**: con la producción del 26-06-2024 aprobada, cerrar el día con
`dia_2024-06-26.csv` respondiendo «sí» y recibir la producción del 27-06-2024.

**Acceptance Scenarios**:

1. **Given** la producción del día aprobada, **When** se sube el archivo del día y se responde
   «sí», **Then** lo producido es lo aprobado y la app deduce lo vendido, lo que sobró y si se
   agotó.
2. **Given** un día que todavía no tiene la producción aprobada, **When** se intenta cerrar,
   **Then** no se puede, y la respuesta dice que primero hay que aprobar.
3. **Given** un día en que el local no abrió, **When** se cierra como «no abrió», **Then** no se
   pregunta nada: lo producido y lo vendido quedan en 0, la venta 0 se declara como supuesto y
   «cómo resultó» no compara nada.
4. **Given** un archivo que no trae ninguna línea del día que se cierra, **When** se sube,
   **Then** el cierre se rechaza y dice qué fechas trae el archivo.
5. **Given** un día cerrado, ningún producto del día siguiente aprobado y ninguna corrida en
   curso, **When** se vuelve a cerrar el mismo día, **Then** el nuevo cierre reemplaza al anterior
   y la sugerencia del día siguiente se recalcula.
6. **Given** un producto que no estaba en la lista, **When** aparece en el archivo del día,
   **Then** se guarda, se avisa y queda en Productos para confirmar su duración, sin entrar al
   motor todavía.

---

### Historia G - Ver cómo resultó (Priority: P2)

Después de cerrar el día, la persona ve, por producto, lo sugerido, lo aprobado, lo producido, lo
vendido, lo que sobró y si se agotó; si quedó bien, sobró o se agotó; y, donde cambió la
cantidad, quién acertó. Cubre HU-24.

**Why this priority**: muestra el valor de la app con lo que pasó de verdad, pero la producción
funciona sin esta vista.

**Independent Test**: cerrar el 26-06-2024 de la demo con un cambio hecho a mano y revisar las
reglas de la tabla con números calculados a mano.

**Acceptance Scenarios**:

1. **Given** un producto con 10 producidas y 9,5 vendidas, **When** se ve cómo resultó, **Then**
   sobró 0,5, no se agotó y quedó bien (sobró como máximo el 10 %).
2. **Given** un producto agotado al que se aprobó más de lo sugerido y se produjo lo aprobado,
   **When** se ve cómo resultó, **Then** acertó el cambio.
3. **Given** un producto agotado al que se aprobó menos de lo sugerido, **When** se ve cómo
   resultó, **Then** dice que no se puede saber quién acertó.

---

### Historia H - Mis datos (Priority: P2)

La persona puede descargar su historia de ventas y borrar su cuenta con la empresa y todos sus
datos. Ninguna otra cuenta ve sus datos. Cubre parte de HU-63 y HU-64.

**Why this priority**: es el principio VIII y la regla «datos privados» de las historias.

**Independent Test**: con dos cuentas, ninguna puede leer nada de la otra; al borrar una cuenta
no queda ningún dato de su empresa.

**Acceptance Scenarios**:

1. **Given** dos empresas, **When** una cuenta pide cualquier dato de la otra, **Then** la
   respuesta es la misma que si no existiera.
2. **Given** una cuenta, **When** la borra confirmando su contraseña, **Then** desaparecen la
   cuenta, la empresa, las ventas, las producciones, los cierres y los archivos.

---

### Edge Cases

- **Archivo con varias líneas del mismo día, local y producto** (boletas): se suman, y se
  informa cuántas líneas se sumaron. Si la fecha trae hora, se toma solo el día.
- **Líneas idénticas en todas las columnas del archivo**: se usa la primera copia (RO-009). Si
  eran ventas distintas, la explicación pide que el archivo traiga el número de boleta o la hora.
- **Fechas con año de 2 dígitos** («25-06-24»): no se leen y se informan como «fecha que no se
  lee»; la explicación pide el año completo.
- **Archivo con ventas agrupadas por semana o por mes**: más de la mitad de los días sin ninguna
  venta; se rechaza con esa explicación.
- **Última fecha del archivo = hoy** y todavía no llega la hora de cierre del local: se sugiere
  igual y se avisa que ese día puede estar incompleto.
- **Mañana es un día en que el local no abre**: se sugiere igual (cercano a 0, porque los días sin
  venta cuentan como 0). No sugerir en días cerrados es la ruta 15.
- **Se vendió más de lo producido** en el cierre: se avisa como problema de datos; no se marca
  como agotado ni se calcula quién acertó.
- **Producto sin líneas en el archivo del día**: vendió 0, y se declara.
- **Producto que no se produjo** (producido 0 y vendido 0): no se dice que se agotó; su estado es
  «no se produjo».
- **El servidor se reinicia con una corrida a medias**: la corrida queda «falló» y se puede
  reintentar.
- **Dos pedidos de aprender a la vez**: solo corre uno por empresa; el otro recibe el estado de
  la corrida en curso. Mientras hay una corrida en curso no se puede volver a cerrar el día.
- **Productos que no entran al motor** (varios días o «ya no se vende»): el motor igual recibe todo
  el rango de fechas de la historia (RN-015), para que la fecha sugerida y los días contados no
  cambien.
- **Días que se saltaron**: si la persona no cerró un día, la producción sigue esperando ese
  cierre; la fecha sugerida no sigue al calendario. Ponerse al día con varios días es la ruta 14.
- **Nombres de producto con datos de clientes** (por ejemplo, un encargo con el nombre de quien
  lo pidió): la app no los puede detectar sin IA; al subir el archivo avisa que el producto, el
  local y la categoría no deben traer datos de personas (RN-012).
- **Archivo abandonado** antes de confirmar las columnas: el archivo original se borra a las 24
  horas.
- **Más de un local**: ver RN-006. Aprobar y cerrar un día se hace para todos los locales juntos.

## Requirements *(mandatory)*

### Functional Requirements

**Cuenta**

- **RF-001**: La persona DEBE poder registrarse con nombre, correo y contraseña. El correo es
  único, sin distinguir mayúsculas. Si ya existe, no se crea otra cuenta y la respuesta ofrece
  iniciar sesión.
- **RF-002**: La contraseña DEBE tener al menos 8 caracteres, no ser solo números ni una
  contraseña común, y guardarse solo con hash.
- **RF-003**: La persona DEBE poder iniciar y cerrar sesión. Al entrar, la respuesta dice el
  siguiente paso: definir la empresa o ir al panel.

**Empresa**

- **RF-004**: Una cuenta tiene una empresa. La persona DEBE poder definirla con nombre, un rubro
  (panadería y pastelería, frutas y verduras, comida preparada, carnicería o flores), si produce,
  compra o ambas, y uno o más locales, cada uno con nombre, días de atención y horas de apertura
  y cierre.
- **RF-005**: La empresa DEBE poder editarse mientras no tenga productos confirmados. Si cambian
  los locales cuando ya hay un archivo aprobado, ese archivo se descarta con sus ventas y hay que
  subirlo de nuevo. Después de confirmar los productos, editarla es de la ruta 20.

**Panel**

- **RF-006**: El panel DEBE decir en qué paso está la empresa y qué está disponible: mientras no
  haya un archivo aprobado, solo subir ventas; el resto se informa bloqueado.
- **RF-007**: La app DEBE decir qué archivo necesita: fecha, producto y cantidad obligatorias;
  local si la empresa tiene varios; categoría opcional; desde 14 días para empezar y 90 días para
  el motor completo. DEBE ofrecer una plantilla CSV para descargar.

**Archivo de ventas**

- **RF-008**: La app DEBE leer CSV (separador «,» o «;», punto o coma decimal, UTF-8 con o sin
  BOM o Latin-1) y Excel `.xlsx` (primera hoja). Un `.xls` u otro formato se rechaza diciendo
  qué hacer. Un archivo de más de 50 MB se rechaza diciendo el límite.
- **RF-009**: La app DEBE proponer qué columna es la fecha, el producto, la cantidad, el local y
  la categoría, con reglas por el nombre de la columna, y mostrar las primeras 10 filas ya
  leídas, con cada fecha escrita como la entendió la app. La persona DEBE poder corregir
  cualquier columna antes de seguir. Las demás columnas solo sirven para detectar líneas
  repetidas (RF-012) y no se guardan. Al subir, la app avisa que el producto, el local y la
  categoría no deben traer datos de personas.
- **RF-010**: La app DEBE leer las fechas como día-mes-año (con «-» o «/») o año-mes-día, con año
  de 4 dígitos, y las fechas de Excel como fechas. Si la fecha trae hora, se toma solo el día.
- **RF-011**: En un CSV separado por «;», la cantidad usa coma decimal y el punto es separador de
  miles («1.500,5» = 1500,5). En un CSV separado por «,», usa punto decimal y no lleva separador
  de miles. En Excel, la cantidad se toma como el número de la celda. La cantidad se guarda con
  todos sus decimales, sin redondear.
- **RF-012**: La app DEBE sumar las líneas del mismo día, local y producto, e informar cuántas
  sumó. Antes, las líneas idénticas en todas las columnas del archivo original, también las que no
  se asignaron, cuentan como repetidas: se usa la primera copia.
- **RF-013**: La app DEBE marcar cada línea con problema, sin usarla, en uno de estos casos:
  fecha que no se lee, fecha posterior a hoy (hora de Chile), producto vacío, local vacío,
  cantidad que no es un número, cantidad negativa, local que no coincide (RN-006) y línea
  repetida. Cada problema DEBE informar cuántas líneas tiene y un ejemplo, y sus líneas DEBEN
  poder descargarse con su número de fila en el archivo.
- **RF-014**: La revisión DEBE informar desde qué fecha hasta cuál, cuántos días (de la primera a
  la última fecha, como cuenta el motor), cuántas semanas completas, cuántos productos, cuántos
  locales y cuántos días no tienen ninguna venta.
- **RF-015**: El veredicto DEBE ser uno de tres, con su motivo:
  - **rechazado**: el archivo no se lee; falta la fecha, el producto o la cantidad; quedan menos
    de 14 días; más de la mitad de los días no tiene ninguna venta; o los locales no calzan
    (RN-006);
  - **aprobado con observaciones**: hay líneas que no se usan, tiene menos de 90 días, o hay días
    sin ninguna venta, que se toman como venta 0 (`supuesto`);
  - **aprobado**: los demás casos.
- **RF-016**: La persona DEBE poder subir otro archivo en lugar del anterior hasta confirmar los
  productos. Cada archivo se revisa desde cero.

**Productos**

- **RF-017**: Con un archivo aprobado, la app DEBE listar sus productos con su categoría y su venta
  media por día (`medido`: lo vendido dividido por los días desde su primera venta hasta la
  última fecha del archivo, en todos los locales).
- **RF-018**: Cada producto DEBE tener una duración, «1 día» o «varios días», que parte en «1 día»
  marcada **propuesta**. La persona DEBE poder cambiar la duración de varios productos a la vez
  (por selección o por categoría), marcar productos como «ya no se vende» y confirmar la lista.
  Al confirmar, todas las propuestas quedan confirmadas. Un producto confirmado ya no se puede
  cambiar en esta spec (HU-66, ruta 21). Si ningún producto entraría al motor, no se puede
  confirmar y se dice por qué.
- **RF-019**: Solo los productos de un día, confirmados y que se siguen vendiendo DEBEN entrar al
  motor, con todo el rango de fechas de la historia (RN-015). Un producto confirmado después (por
  ejemplo, uno nuevo del cierre) entra la próxima vez que la app aprenda.

**Aprender**

- **RF-020**: Al confirmar los productos, y al guardar cada cierre, la app DEBE correr el motor
  de la spec 003 en segundo plano con la historia de la empresa. La corrida DEBE informar su
  estado: en cola, aprendiendo, listo o falló. Mientras aprende, la app describe los pasos del
  motor (agrupar, probar modelos, comparar con el dueño y calcular cantidades) sin afirmar en cuál
  va, porque el motor de la spec 003 no lo informa y no se cambia.
- **RF-021**: Una empresa DEBE tener como máximo una corrida activa (en cola o aprendiendo). Una
  corrida que quedó a medias (por ejemplo, si se reinició el servidor) DEBE quedar «falló». Una
  corrida fallida DEBE poder reintentarse.

**Diagnóstico y costos**

- **RF-022**: Con 90 días o más, la app DEBE entregar el diagnóstico de la spec 003 (mejora,
  errores, período medido y detalle por tipo de demanda, todo `medido`) y el conteo de productos
  por origen. Con 14 a 89 días, DEBE decir cuántas semanas faltan para 90 días y no dar cifras
  de mejora.
- **RF-023**: El escenario de costos DEBE salir del rubro (RN-004) y mostrarse como «valor típico
  de tu rubro», `supuesto`. En esta spec no se puede cambiar.

**Producción**

- **RF-024**: La producción DEBE ser para el día siguiente a la última fecha de la historia de
  la empresa (RN-001), con una fila por local y producto activo, en el orden de la spec 002
  (RN-010) dentro de cada local. Como los productos son texto, «por producto» es orden
  alfabético del texto («116» va antes que «44»).
- **RF-025**: Cada fila de un producto de un día DEBE traer las columnas de la spec 002 (sin
  cambiarlas), el local, la cantidad propuesta para aprobar (RN-003) y cuántas líneas de ese
  producto se descartaron en la revisión y en cuántos días distintos (contando las que tienen
  fecha legible). Cada fila DEBE decir a qué pestaña de la pantalla de producción pertenece:
  «Revisar» (con problema de datos o con líneas descartadas), «Por encargo» o «Varios días».
  Filtrar y buscar lo hace el frontend.
- **RF-026**: Cada producto de varios días DEBE aparecer con «dura varios días», sin cantidad, con
  lo vendido el mismo día de la semana anterior (`medido`) y sin aprobación.
- **RF-027**: Para cada producto que pasó por el motor completo (90 días o más), la app DEBE
  entregar su serie de la spec 003 (venta y pronósticos de las semanas medidas y la fecha
  sugerida) y el escenario de costos que se usó. Con menos de 90 días o en un producto de varios
  días, entrega su venta por día de las últimas 8 semanas y dice que no hay pronósticos.
- **RF-028**: La persona DEBE poder cambiar la cantidad de una fila por un número mayor o igual a
  0 (entero si la empresa vende en unidades, con hasta 1 decimal si no), eligiendo un motivo:
  pedido grande, evento, clima u otro. No hay texto libre (principio VIII). La fila DEBE guardar
  la sugerencia original. Escribir un número en una fila sin cantidad propuesta (RF-029) no es un
  cambio y no pide motivo.
- **RF-029**: La persona DEBE poder aprobar todo el día de una vez o producto por producto. Una
  fila sin cantidad (por encargo, o historia insuficiente sin dato del dueño) necesita que la
  persona escriba una, que puede ser 0. «Aprobar todo» no aprueba nada si falta alguna, y dice
  cuáles faltan. Cada aprobación DEBE guardar quién y a qué hora.
- **RF-030**: El día queda aprobado cuando todas sus filas con aprobación lo están, en todos los
  locales. La persona DEBE poder reabrir el día mientras no esté cerrado.
- **RF-031**: La persona DEBE poder descargar la producción como planilla CSV para Chile (como la
  de la spec 002: tildes y ñ legibles y cantidades como números), solo con las filas aprobadas.

**Cerrar el día**

- **RF-032**: Se DEBE poder cerrar el día de la última producción aprobada. También se DEBE
  poder volver a cerrar el último día cerrado mientras ningún producto del día siguiente esté
  aprobado y no haya una corrida en curso (RF-040). Ningún otro día se puede cerrar.
- **RF-033**: La persona DEBE poder cerrar el día subiendo un archivo, que se lee con las mismas
  reglas y la misma asignación de columnas del archivo aprobado (si faltan columnas, se vuelve a
  asignar), o como «el local no abrió»: no se pregunta nada, lo producido y lo vendido quedan en
  0 (la venta 0 es `supuesto`) y «cómo resultó» no compara.
- **RF-034**: El archivo del día DEBE revisarse con los problemas por línea de RF-013, pero no con
  los umbrales de 14 y 90 días. Solo se usan las líneas de ese día; las de otras fechas se
  informan y no se usan. Si ninguna línea es de ese día, el cierre se rechaza y se dicen las
  fechas que trae el archivo.
- **RF-035**: La app DEBE preguntar «¿produjiste lo que aprobaste?». Con «sí», lo producido es lo
  aprobado; con «no», la persona escribe lo producido de los productos que cambió. Lo producido
  de los productos de varios días, que no tienen aprobación, se escribe aparte y es opcional.
- **RF-036**: La app DEBE deducir, con la precisión de la cantidad aprobada (RN-008): lo vendido,
  del archivo (un producto sin líneas vendió 0, y se declara); lo que sobró, lo producido menos
  lo vendido; si se agotó, cuando se vendió todo lo producido y lo producido es mayor que 0; y
  un problema de datos si se vendió más de lo producido.
- **RF-037**: Antes de guardar, la persona DEBE poder corregir lo vendido y lo producido de
  cualquier producto; el valor corregido queda marcado como corregido por la persona.
- **RF-038**: La persona DEBE poder marcar el día como fuera de lo normal, con un motivo: evento
  cerca, clima extremo, cerré antes u otro. Se guarda y se muestra en «cómo resultó»; el motor
  todavía no lo usa, y se dice.
- **RF-039**: Al guardar, las ventas del día DEBEN sumarse a la historia (también las de los
  productos de varios días y las de productos nuevos), con venta 0 para cada producto sin líneas,
  para que el día cerrado quede en la historia aunque no haya tenido ventas. Si no, la fecha
  sugerida no avanzaría (RN-001). Después la app DEBE volver a aprender (RF-020) y sugerir el día
  siguiente.
- **RF-040**: Mientras ningún producto del día siguiente esté aprobado y no haya una corrida en
  curso, cerrar otra vez el mismo día DEBE reemplazar el cierre anterior y recalcular el día
  siguiente.
- **RF-041**: Un producto del archivo del día que no estaba en la lista DEBE guardarse y avisarse,
  y quedar en Productos con su duración **propuesta** hasta que la persona la confirme. No entra
  al motor antes.
- **RF-042**: Lo producido y lo agotado DEBEN guardarse y mostrarse, y la app DEBE decir que el
  motor todavía no los usa: para corregir un agotado necesita la fracción del día con stock
  (spec 003), y sin la hora no se sabe.

**Cómo resultó**

- **RF-043**: Por cada producto del día cerrado, la app DEBE mostrar lo sugerido (la cantidad
  propuesta para aprobar), lo aprobado, lo producido, lo vendido, lo que sobró, si se agotó y su
  estado (RN-009). Arriba DEBEN ir los 3 productos que más sobraron, en cantidad (a igual
  cantidad, por nombre), y los que se agotaron.
- **RF-044**: Donde la persona cambió la cantidad, la app DEBE decir quién acertó según RN-010.

**Mis datos**

- **RF-045**: La persona DEBE poder descargar su historia de ventas en CSV.
- **RF-046**: La persona DEBE poder borrar su cuenta confirmando su contraseña. Se borran la
  cuenta, la empresa y todos sus datos, y una corrida en curso de esa empresa no guarda nada.
- **RF-047**: Ninguna cuenta DEBE poder leer ni cambiar datos de otra empresa; la respuesta es
  la misma que si el dato no existiera.
- **RF-048**: El archivo original DEBE borrarse cuando la revisión da su veredicto, cuando se
  reemplaza o 24 horas después de subirse si se abandona antes. Se guardan solo las columnas
  confirmadas; las líneas con problemas, con su número de fila. De un archivo rechazado se guarda
  solo el resumen (conteos, motivos y un ejemplo por problema), sin descarga de líneas. No se
  guardan el nombre del archivo ni los encabezados de las columnas que no se asignaron, porque
  pueden traer datos de personas.

### Reglas de negocio

- **RN-001 Fecha sugerida**: es el día siguiente a la última fecha de la historia de la empresa,
  como en la spec 003. Así la demo funciona con datos de 2024. Si la última fecha es hoy (hora de
  Chile) y todavía no llega la hora de cierre de algún local, la app avisa que ese día puede
  estar incompleto. Es el único uso de los horarios en esta spec.
- **RN-002 Ciclo diario**: primero se cierra *d*, después se aprueba *d* + 1. Así la sugerencia
  usa todo lo que se sabía la noche anterior (principio II).
- **RN-003 Cantidad propuesta para aprobar**: si todas las ventas del archivo aprobado, ya
  sumadas por día, son números enteros, la empresa vende en unidades: la propuesta es la cantidad sugerida, tal como
  se muestra con 1 decimal, redondeada hacia arriba si en su escenario cuesta más que falte, y
  hacia abajo si cuesta más que sobre (`supuesto`). Si no, es la sugerida con 1 decimal. Se decide al aprobar el archivo y no cambia.
  La cantidad sugerida de la spec 002 se muestra igual, con 1 decimal (RN-007 de la spec 002).
  Una fila sin cantidad sugerida no tiene propuesta.
- **RN-004 Rubro → escenario**: panadería y pastelería y comida preparada usan «Panadería: margen
  60 %, lo que sobra se bota»; frutas y verduras, carnicería y flores usan «Frutas y verduras:
  margen 30 %, lo que sobra se bota». Ninguno se midió por rubro: van como `supuesto`.
- **RN-005 Los datos no se corrigen** (principio IV): las líneas con problemas no se usan, se
  cuentan y se pueden descargar. La app nunca cambia un dato del archivo; solo la persona corrige
  lo vendido o lo producido al cerrar el día, y queda marcado.
- **RN-006 Locales**:
  - empresa con un local y archivo con uno solo (o sin la columna): todo va a ese local;
  - empresa con un local y archivo con varios: el archivo se rechaza; se pide agregar los locales
    a la empresa o subir un archivo por local; no se suman en silencio;
  - empresa con varios locales: el archivo DEBE traer la columna de local. Las líneas cuyo local
    no coincide con ninguno de la empresa (sin distinguir mayúsculas ni espacios al borde) no se
    usan; si no coincide ninguna, el archivo se rechaza.
- **RN-007 Días sin venta**: un día sin líneas cuenta como venta 0 (spec 003, RN-005) y se declara
  como supuesto. Los días de atención se guardan, pero no cambian la sugerencia.
- **RN-008 Precisión al comparar**: lo producido, lo vendido y lo que sobró se comparan
  redondeados como la cantidad aprobada: a la unidad si la empresa vende en unidades, a 1
  decimal si no; la mitad se redondea hacia arriba.
- **RN-009 Estado de un producto en «cómo resultó»**, revisado en este orden; vale el primero
  que se cumple:
  - **revisar datos**: se vendió más de lo producido;
  - **no se produjo**: lo producido es 0 (y lo vendido también);
  - **se agotó**: se vendió todo lo producido y lo producido es mayor que 0. Cuánto faltó no se
    sabe sin la hora, y no se inventa;
  - **quedó bien**: no se agotó y sobró como máximo el 10 % de lo producido (el 10 % es
    `supuesto`);
  - **sobró**: no se agotó y sobró más que eso.
- **RN-010 Quién acertó** (solo donde hay cantidad propuesta y lo aprobado es distinto de ella):
  - si no se agotó, acertó la cantidad más cerca de lo vendido; si quedan igual de cerca, se dice
    «las dos igual»;
  - si se agotó, solo se sabe que se habría vendido al menos lo vendido. Si lo sugerido y lo
    aprobado son los dos menores o iguales a lo vendido, acertó el mayor. Si no, no se puede
    saber, y se dice. Con lo producido igual a lo aprobado, esto es: acertó el cambio si se
    aprobó más de lo sugerido, y no se sabe si se aprobó menos;
  - en «revisar datos», «no se produjo» o un día en que el local no abrió no se calcula.
- **RN-011 Cifras honestas** (principio VI): cada cifra lleva una de las 4 etiquetas:

  | Cifra | Etiqueta |
  |---|---|
  | Fechas, días, semanas, productos, locales y líneas del archivo | medido |
  | Venta media por día de un producto | medido |
  | Mejora, errores y conteos del diagnóstico | medido |
  | Semanas que faltan para 90 días | medido |
  | Cantidad sugerida (origen motor) | estimado |
  | Cantidad sugerida (origen método del dueño o historia insuficiente) y lo que haría el dueño | medido (spec 002, RN-008) |
  | Cantidad propuesta para aprobar | la misma etiqueta que la sugerida de esa fila; el redondeo es supuesto |
  | Cantidad aprobada | medido (lo decide la persona) |
  | Escenario de costos («valor típico de tu rubro») | supuesto |
  | Venta 0 en días sin líneas | supuesto |
  | Lo vendido en el cierre | medido (o «corregido por la persona»); 0 por no tener líneas: supuesto |
  | Lo producido | medido (lo declara la persona) |
  | Lo que sobró | medido |
  | Se agotó | estimado |
  | Umbral de 10 % de «quedó bien» | supuesto |
  | Quién acertó | medido si no se agotó; estimado si se agotó |
  | Venta 0 de un día cerrado como «el local no abrió» | supuesto |
  | Conteos: líneas, problemas, filas por pestaña, productos por estado, líneas y días descartados | medido |
  | Umbrales de la app: 14 y 90 días, 2 %, 10 % | supuesto (son reglas elegidas, no datos) |

  Cada respuesta de la API dice la etiqueta de cada cifra que trae
  ([contracts/api.md](contracts/api.md), «Etiquetas»).

- **RN-012 Datos personales** (principio VIII, constitución 4.0.0): la cuenta guarda solo nombre,
  correo y contraseña con hash. Los datos de ventas solo guardan las columnas confirmadas. El
  archivo original se borra según RF-048. No hay campos de texto libre fuera del nombre de la
  empresa, de los locales y de la persona. Los nombres de producto, local y categoría vienen de la
  caja y la app no puede revisar que no traigan datos de personas: es un supuesto declarado y se
  avisa al subir (la spec 005 puede detectarlo con IA).
- **RN-013 Secretos**: la clave del servidor va en un archivo de entorno que no se sube al
  repositorio; al repositorio va un ejemplo sin valores reales. La base de datos y los archivos
  subidos tampoco se suben.
- **RN-014 La demo es honesta**: en FreshRetailNet los productos y las categorías son códigos
  (por ejemplo, «280») y las cantidades vienen en la escala de los datos de origen, con
  decimales. La demo los muestra así; no se inventan nombres de panadería.
- **RN-015 Mismo rango de fechas**: los días se cuentan igual en la revisión y en el motor: de la
  primera a la última fecha de la historia de la empresa, con todos sus productos. Aunque algunos
  productos no entren al motor, el motor recibe ese rango completo; si los productos que entran no
  tienen ventas en sus extremos, cuentan como venta 0 (RN-007).

### Key Entities

- **Cuenta**: nombre, correo y contraseña con hash. Tiene una empresa.
- **Empresa**: nombre, rubro, si produce o compra, si vende en unidades y su escenario de costos.
- **Local**: nombre, días de atención y horas de apertura y cierre. Pertenece a una empresa.
- **Archivo de ventas**: tipo (historia o cierre de un día), fecha de subida, asignación de
  columnas, resumen de la revisión, veredicto y estado del archivo original (guardado o borrado).
- **Línea con problema**: archivo, número de fila, problema y las columnas confirmadas.
- **Venta**: local, producto, fecha y cantidad, una por día. Es la historia de la empresa.
- **Producto**: nombre (como viene en el archivo), categoría, duración, si está confirmado y si se
  sigue vendiendo.
- **Corrida**: estado, inicio, fin, error y lo que devolvió el motor (franja, diagnóstico,
  supuestos, avisos y series).
- **Producción del día**: fecha, corrida de la que salió, estado (pendiente, aprobada o cerrada) y
  sus filas.
- **Fila de producción**: local, producto, columnas de la spec 002, cantidad propuesta, cantidad
  aprobada, motivo del cambio, quién aprobó y cuándo, líneas descartadas.
- **Cierre del día**: producción, archivo (si hubo), respuesta a «¿produjiste lo que aprobaste?»,
  motivo de día fuera de lo normal y, por producto, lo producido, lo vendido, lo que sobró, si se
  agotó y qué corrigió la persona.

### Cobertura de las rutas 1 y 2 (principio VII)

| Historia | Entra | Qué queda fuera |
|---|---|---|
| HU-01 Registrarme | En parte | Google |
| HU-02 Iniciar sesión | En parte | Google y recuperar la contraseña |
| HU-03 Definir mi empresa | En parte | Varios rubros por empresa |
| HU-04 Saber qué archivo subir | Completa | «Al menos 8 semanas» pasa a 14 y 90 días; el dato de agotado no se pide |
| HU-05 Subir mis ventas | Completa | El avance de la subida lo muestra el frontend |
| HU-06 Confirmar mis columnas | En parte | Columna de agotado; la propuesta con IA (spec 005) |
| HU-07 Saber si mi archivo sirve | En parte | El análisis con IA y sus pasos (spec 005); aquí son reglas |
| HU-08 Saber qué líneas no se usan | En parte | Anuladas, precio cero y códigos que no son productos (spec 005) |
| HU-09 Revisar mis productos | En parte | La propuesta de duración con IA (spec 005) y la búsqueda (frontend) |
| HU-10 Ver qué aprende la app | En parte | El paso en que va (el motor no lo informa) y el correo al terminar |
| HU-11 Ver si la app me sirve | Completa | El modelo elegido por grupo se informa por tipo de demanda |
| HU-12 Ver cuánta venta perdí | No | Necesita la hora del agotado |
| HU-13 Empezar con costos típicos | Completa | Cambiar los costos es la ruta 11 |
| HU-14 Ver cuánto producir | En parte | «Poca historia» no va primero: el orden es el de la spec 002 (RN-010). La API dice la pestaña de cada fila; filtrar y buscar lo hace el frontend |
| HU-15 Entender un producto | En parte | Los días agotados (sin columnas de stock no se saben) |
| HU-16 Productos por encargo | Completa | |
| HU-17 Productos con datos raros | En parte | «Problema de datos» de la spec 002 solo detecta descuentos, que no se suben aquí; lo que se ve son las líneas descartadas y en cuántos días |
| HU-18 Cambiar una cantidad | Completa | |
| HU-19 Aprobar la producción | Completa | |
| HU-20 Llevarme la producción | En parte | PDF, imprimir y enlace para compartir |
| HU-21 Ventas que llegan solas | No | Conectar la caja o el ERP |
| HU-22 Cerrar el día | En parte | La hora del agotado |
| HU-23 Marcar lo que se agotó | No | |
| HU-24 Ver cómo resultó | Completa | «Lo que más faltó» no se sabe sin la hora: van los agotados |
| HU-25 Explicar un día raro | En parte | El motor no lo usa todavía |
| HU-26 a HU-31 | No | Aprendizaje semanal, resúmenes, aprobación automática y alertas |
| HU-34 Por qué no se lee (ruta 4) | Completa | |
| HU-35 y HU-36 Qué cambiar y volver a subir (ruta 5) | Completa | Las explicaciones con IA (spec 005) |
| HU-37 Qué mejorar (ruta 6) | En parte | «Productos con dos nombres» necesita IA (spec 005) |
| HU-38 Responder lo que la app no sabe (ruta 6) | No | Días cerrados (ruta 15) |
| HU-39 y HU-40 Poca historia (ruta 7) | En parte | 8 semanas pasa a 90 días; el aviso de que ya pronostica |
| HU-41 La app no le gana (ruta 8) | En parte | Se dice por tipo de demanda; qué ayudaría no se dice |
| HU-42 Que lo vuelva a medir (ruta 8) | En parte | Se vuelve a medir en cada cierre, no cada semana, y no avisa del cambio |
| HU-63 Descargar mis datos | En parte | Solo la historia de ventas |
| HU-64 Borrar mis datos | En parte | Toda la cuenta; borrar un archivo suelto no |
| HU-65 Cerrar sesión | Completa | |
| HU-66 Cuánto dura un producto | En parte | Solo para productos nuevos del cierre; cambiarla después no |

Las demás rutas (3, 9 a 19 y 20 salvo HU-63 a HU-65) quedan fuera completas.

### Textos de Figma que la spec 006 debe ajustar

- «Al menos 8 semanas» → desde 14 días para empezar, 90 días para el motor completo.
- El orden del ciclo: cerrar el día antes de aprobar el siguiente (RN-002).
- «Se agotó a las 16:35»: sin la hora no se sabe; solo «se agotó».
- Excel: solo `.xlsx`; un `.xls` se pide guardar como `.xlsx`.
- «Corte de luz» no está entre los motivos de día fuera de lo normal; se marca «cerré antes» u
  «otro».
- «Mañana» → la fecha («Producción del 26-06-2024»).
- Los 4 pasos de «aprender» se muestran como lo que hace la app, no como avance en vivo (RF-020).
- «Valor típico» → «valor típico de tu rubro (supuesto)».

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El recorrido completo de la demo (registrarse, crear la empresa, subir
  `tienda_demo.csv`, confirmar columnas y productos, aprender, ver la producción del 26-06-2024,
  cambiar una cantidad, escribir un número en la fila «sin sugerencia», aprobar, cerrar con
  `dia_2024-06-26.csv`, ver cómo resultó y la
  producción del 27-06-2024) pasa de punta a punta en una prueba automática.
- **SC-002**: La producción que entrega la app es igual, fila por fila, a la del motor genérico
  con la misma tabla y el mismo escenario.
- **SC-003**: Los archivos con formato chileno (día-mes-año con «-» y «/», «;» con coma decimal,
  Latin-1, BOM y Excel) generados desde los datos de la demo dan la misma historia que el CSV de
  la demo.
- **SC-004**: Ninguna cuenta puede leer ni cambiar un dato de otra empresa, en ninguna ruta.
- **SC-005**: Después de borrar una cuenta no queda ningún dato de su empresa. Mientras el
  servidor recibe peticiones, ningún archivo original queda guardado más de 25 horas: la limpieza
  corre como máximo una vez por hora. Con el servidor detenido, el comando de limpieza borra los
  vencidos al correrlo.
- **SC-006**: Con la tienda de la demo, la app termina de aprender en menos de 60 segundos desde
  que se confirman los productos.
- **SC-007**: Las 76 pruebas de antes siguen pasando.

## Assumptions

- El motor de la spec 003 no cambia; si la app necesita informar el paso de la corrida, lo hace
  sin cambiar sus resultados.
- La hora de Chile es la de America/Santiago.
- 50 MB alcanza para un año de boletas de un negocio chico; es un supuesto.
- La empresa vende en unidades si todas las cantidades del archivo aprobado son enteras; un archivo
  con decimales (kilos o la escala de FreshRetailNet) se queda con 1 decimal. Por eso la demo se
  ve con decimales.
- Aprobar y cerrar un día se hace para todos los locales juntos; por local es la ruta 10.
- Solo el dueño usa la cuenta; los encargados son la ruta 9.
- Al registrarse con un correo que ya existe, la respuesta lo dice (HU-01). Eso revela que el
  correo tiene cuenta; es lo que pide la historia y se acepta.
- La IA (spec 005) cambiará cómo se proponen las columnas, las duraciones y el texto de la
  revisión, no las reglas de esta spec.
- Fuera de esta spec: Google, recuperar la contraseña, correos y WhatsApp; equipo y encargados
  (ruta 9); costos propios (ruta 11); unidades y bandejas (ruta 12); empresa de ejemplo (ruta 3);
  días cerrados y lo planificado para mañana (ruta 15); venta perdida (HU-12); conectar la caja
  (HU-21); marcar agotados (HU-23); aprendizaje semanal y resúmenes (HU-26 a HU-31); columnas de
  stock y de lo planificado; historial de días anteriores (ruta 19); PDF, imprimir y enlace; varios
  rubros por empresa; y las pantallas (spec 006).
