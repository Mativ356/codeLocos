# Servilleta 004 · API web

## Qué quiero

La app web alrededor del motor. Un backend en Django con una API que recorre las rutas 1 y 2 de las historias (`figma.md`): de registrarse a aprobar la primera producción, y después cerrar el día y ver cómo resultó. La API sigue las pantallas que ya están en Figma (`Pronóstico Justo/`), para que el frontend se conecte después sin cambiarla. El motor se usa tal cual, con `produccion/generico.py` (spec 003).

## El ciclo de cada día, con las fechas de la demo

1. **Primera vez.** El archivo trae ventas hasta el 25-06-2024. La app sugiere para el **26-06** y la persona aprueba la producción del 26-06.
2. **Termina el 26-06.** La persona cierra el día con las ventas del 26-06. La app vuelve a aprender, sugiere para el **27-06** y la persona lo aprueba.

Cerrar un día y aprobar el siguiente se hacen la misma noche, en ese orden. Así la sugerencia usa todo lo que se sabía la noche anterior (principio II).

Figma muestra el orden al revés: aprobar el martes y después cerrar el lunes. Eso obligaría al motor a pronosticar dos días adelante, y el motor no lo hace. Queda anotado para ajustar el texto en la spec 006.

La app siempre muestra la fecha («Producción del 26-06»), nunca solo «mañana».

## Qué cubre

**Ruta 1 · Empresa nueva (la demo)**

- **Cuenta (HU-01, HU-02, HU-65):** registrarse, iniciar sesión y cerrar sesión con nombre, correo y contraseña. Si el correo ya existe, se ofrece iniciar sesión. Al entrar, la persona va a definir su empresa o, si ya la definió, a su panel. Una cuenta tiene una empresa.
- **Empresa (HU-03):** como en Figma:
  - el nombre;
  - un rubro (panadería y pastelería, frutas y verduras, comida preparada, carnicería o flores);
  - si produce, compra o ambas;
  - los locales con sus días y horas de atención.
- **Qué archivo subir (HU-04):** mientras no haya un archivo aprobado, solo se puede subir ventas. La app dice qué columnas necesita y cuánta historia conviene:
  - con 90 días o más, el motor completo;
  - desde 14 días, lo mismo que la semana pasada.

  Hay una plantilla CSV para descargar. `figma.md` dice «al menos 8 semanas»; según lo que medimos en la spec 003, lo correcto son 90 días.
- **Subir ventas (HU-05):** CSV o Excel `.xlsx` (primera hoja), tal como sale de la caja:
  - un `.xls` antiguo no se lee, y se pide guardarlo como `.xlsx`;
  - si trae varias líneas del mismo día, local y producto (boletas), se suman, y se dice cuántas se sumaron;
  - si la fecha trae hora, se toma solo el día. Es parte de sumar por día, no una corrección;
  - el archivo se puede reemplazar hasta que se confirman los productos; después solo se suben cierres de día.
- **Columnas (HU-06):** en esta spec se reconocen solo la fecha, el producto, la cantidad, el local y la categoría. La propuesta sale de reglas simples por el nombre de la columna, y la IA llega en la spec 005. Las columnas de stock y lo planificado (descuento, feriado, promoción) quedan para después: ninguna caja trae la «fracción del día con stock», y el pronóstico con lo planificado vacío para mañana no está medido. La persona ve las primeras filas **ya leídas**, con la fecha escrita como la entendió la app, y corrige antes de seguir.
- **Fechas chilenas:** se leen en formato día-mes-año, con «-» o «/», y también año-mes-día. Pandas, sin avisar, lee «03-04-2024» como 4 de marzo y no lee «25-06-2024»; lo comprobamos. El motor recibe las fechas ya convertidas.
- **Revisión del archivo (HU-07, HU-08):** los días se cuentan como los cuenta el motor: de la primera a la última fecha. Siempre se informa desde qué fecha hasta cuál, cuántos días y semanas, cuántos productos y cuántos locales.

  **Problemas por línea.** Cada uno viene con cuántas líneas tiene, un ejemplo y la opción de descargarlas con su número de fila en el archivo, para encontrarlas en la caja. La línea con un problema no se usa. Los problemas son:
  - fecha que no se lee;
  - fecha posterior a hoy (según el reloj);
  - producto vacío;
  - local vacío;
  - cantidad que no es un número;
  - cantidad negativa;
  - local que no coincide;
  - línea idéntica a otra en todas sus columnas: se usa la primera copia, como en el notebook (RO-009). Si eran ventas distintas, la explicación pide que el archivo traiga el número de boleta o la hora.

  **Veredicto:**
  - **rechazado**, si:
    - no se puede leer;
    - falta la fecha, el producto o la cantidad;
    - quedan menos de 14 días;
    - más de la mitad de los días no tiene ninguna venta (parece agrupado por semana o por mes, o trae fechas mal escritas);
    - o los locales no calzan (ver «Locales»);
  - **aprobado con observaciones**, si hay líneas que no se usan, si tiene menos de 90 días, o si hay días sin ninguna venta, que se toman como venta 0 (supuesto);
  - **aprobado**, en los demás casos.
- **Productos (HU-09):** la lista de productos del archivo, con su categoría y su venta media por día. Cada producto dura «1 día» o «varios días». Por ahora todos parten en «1 día», marcado **propuesta** hasta que la persona confirma; la propuesta por nombre con IA es de la spec 005. Se pueden cambiar varios a la vez y marcar los que ya no se venden. Solo los de un día confirmados entran al motor.
- **Aprender (HU-10):** el motor corre en segundo plano y el panel muestra en qué estado va: en cola, agrupando y probando modelos, midiendo, calculando cantidades, listo o falló. Si falla, se puede reintentar.

  Tiempo medido en la spec 003, con 90 días de historia: 17 s con 33 productos y 24,5 s con 82. El revisor midió que crece con la historia: 26 s con un año, en la tienda de la demo.
- **¿Me sirve? (HU-11):** con 90 días o más, el diagnóstico de la spec 003, marcado **medido**: cuánto menos se equivoca que repetir la semana pasada en las últimas 4 semanas, cuántos productos hay en cada origen y el detalle por tipo de demanda. Con menos de 90 días no hay diagnóstico: el panel dice cuántas semanas faltan, que es lo mínimo de la ruta 7.
- **Costos (HU-13):** el rubro elige uno de los 3 escenarios que ya existen:
  - panadería y pastelería y comida preparada usan panadería (margen 60 %, lo que sobra se bota);
  - frutas y verduras, carnicería y flores usan frutas (margen 30 %, lo que sobra se bota).

  La pantalla lo muestra como «valor típico de tu rubro», con la etiqueta **supuesto**: el principio VI solo permite medido, estimado, supuesto o ilustrativo, y estos valores no se midieron por rubro.
- **Producción (HU-14 a HU-17):** las filas de la spec 003, por local y en su orden. Además:
  - cada fila trae cuántas líneas de ese producto se descartaron en la revisión, para el filtro «Revisar» de HU-17. Las 9 columnas de la spec 002 no cambian;
  - los productos de **varios días** aparecen con «dura varios días», sin cantidad, con lo vendido la semana pasada sacado de la historia y sin aprobación;
  - los filtros y la búsqueda los hace el frontend.
- **Cantidad que se aprueba:** la sugerida del motor tiene 1 decimal (spec 002, RN-007).
  - Si todas las ventas del archivo son números enteros (unidades), la app propone la sugerida redondeada a la unidad en la dirección que indican los costos: hacia arriba si cuesta más que falte, hacia abajo si cuesta más que sobre. Es un supuesto y se declara.
  - Si las ventas tienen decimales (kilos, o la escala de FreshRetailNet), se queda con 1 decimal.
  - Unidades y bandejas siguen en la ruta 12.
- **Entender un producto (HU-15):** su serie (venta y pronósticos de las últimas 8 semanas y la fecha sugerida) y el escenario de costos que se usó.
- **Cambiar una cantidad (HU-18):** con un motivo (pedido grande, evento, clima u otro). Queda guardada la sugerencia original.
- **Aprobar (HU-19):** todo de una vez o producto por producto. Cada fila sin cantidad necesita que la persona escriba una, que puede ser 0. Eso incluye las «por encargo» (lo encargado) y las de «historia insuficiente» sin dato del dueño. Queda quién aprobó y a qué hora. Se puede reabrir mientras ese día no se cierre.
- **Llevarse la producción (HU-20):** descargarla como planilla CSV, solo lo aprobado (principio III).

**Ruta 2 · Después de producir (cierra la demo)**

- **Cerrar el día (HU-22):** solo se puede cerrar un día con la producción aprobada.
  - **El archivo del día:** se sube y la app recuerda las columnas. Se revisa con los mismos problemas por línea, pero no con los umbrales de 14 y 90 días, que son para la historia completa. Solo se usan las líneas de ese día; las de otras fechas se informan.
  - **Un día sin ventas:** si el local cerró, se puede cerrar el día sin archivo. Todo queda en venta 0, declarado como supuesto.
  - **La pregunta:** «¿produjiste lo que aprobaste?».
    - Si la respuesta es sí, la app deduce todo lo demás.
    - Si es no, la persona corrige solo los productos donde produjo otra cantidad.
  - **Lo que deduce la app,** comparando con la misma precisión que la cantidad aprobada:
    - lo vendido, del archivo. Un producto sin líneas ese día vendió 0, y se declara;
    - lo que sobró: lo producido menos lo vendido;
    - si se agotó: se vendió todo lo producido;
    - si se vendió más de lo producido, se avisa como problema de datos.
  - **Corregir antes de guardar:** la persona puede cambiar cualquier número.
  - **Al guardar:** las ventas del día se suman a la historia, la app vuelve a aprender y sugiere el día siguiente: la elección del modelo se rehace cada noche. Mientras el día siguiente no esté aprobado, cerrar otra vez el mismo día reemplaza el cierre anterior.
  - **Productos nuevos:** un producto que aparece en el archivo y no estaba en la lista se guarda, se avisa y queda en Productos para confirmar su duración. No entra al motor hasta que se confirme.
  - **Productos de varios días:** se guardan lo vendido y lo producido.
- **Lo que no aprende todavía:** lo producido y lo agotado se guardan y se muestran, pero el motor no los usa. Para corregir un agotado, el motor necesita la fracción del día con stock (spec 003), y sin la hora no se sabe. Se dice así, sin esconderlo.
- **Día fuera de lo normal (HU-25):** está en la pantalla de cierre de Figma. Se guarda el motivo (evento cerca, clima extremo, cerré antes u otro) y se muestra en «Cómo resultó». El motor todavía no lo usa, y se dice.
- **Cómo resultó (HU-24):** por producto, lo sugerido, lo aprobado, lo producido, lo vendido, lo que sobró y si se agotó.
  - **Quedó bien:** no se agotó y sobró como máximo el 10 % de lo producido. El 10 % es un supuesto, y se declara.
  - **Sobró:** no se agotó y sobró más de eso.
  - **Se agotó:** se vendió todo. Cuánto faltó no se sabe sin la hora, y no se inventa.
  - Arriba van los 3 que más sobraron y los que se agotaron.
  - **Sugerencia o cambio, ¿quién acertó?** (solo donde la persona cambió la cantidad):
    - si no se agotó, acertó el que quedó más cerca de lo vendido;
    - si se agotó y se aprobó más de lo sugerido, acertó el cambio, porque con lo sugerido habría faltado;
    - si se agotó y se aprobó menos de lo sugerido, no se puede saber, y se dice.

## Reglas

- **La persona decide:** no hay producción sin aprobación (principio III).
- **Los datos no se corrigen:** las líneas con problemas no se usan, se cuentan y se pueden descargar (principio IV).
- **La fecha sugerida** es el día siguiente a la última fecha de la tabla de la empresa, como en la spec 003. Así la demo funciona con datos de 2024. Si la última fecha es hoy según el reloj y todavía no llega la hora de cierre del local, la app avisa que el día puede estar incompleto. Es el único uso de los horarios en esta versión.
- **Días de atención:** se guardan, pero no cambian la sugerencia. Un día sin ventas cuenta como venta 0 (spec 003), así que un día que el local siempre cierra queda con una sugerencia cercana a 0; el revisor lo midió en la demo. No sugerir en días cerrados es la ruta 15.
- **Locales:**
  - si la empresa tiene un local y el archivo trae uno solo (o no trae la columna), todo va a ese local;
  - si la empresa tiene un local y el archivo trae varios, el archivo se rechaza. Se pide agregar los locales a la empresa o subir un archivo por local; no se suman en silencio;
  - si la empresa tiene varios locales, el archivo tiene que traer la columna de local. Las líneas cuyo local no coincide con ningún local de la empresa (sin importar mayúsculas) no se usan, y si no coincide ninguno, el archivo se rechaza.
- **Cifras honestas:** cada número lleva una de las 4 etiquetas del principio VI. La spec trae la tabla de cada cifra con su etiqueta. Por ejemplo: lo vendido es medido y que se agotó es estimado.
- **Datos privados:**
  - los datos de una empresa solo los ve su dueño, y el motor aprende solo con los datos de esa empresa;
  - la persona puede descargar su historia de ventas y borrar su cuenta, con la empresa y todos sus datos.
- **Datos personales:**
  - el archivo original, que puede traer datos de clientes, se borra cuando termina la revisión, cuando se reemplaza o 24 horas después de subirse si se abandona;
  - se guardan solo las columnas confirmadas, y las líneas con problemas guardan esas columnas más su número de fila;
  - de un archivo rechazado se guarda solo el resumen.

  La cuenta guarda nombre, correo y contraseña con hash, y eso necesita enmendar el principio VIII (ver abajo).
- **Secretos y archivos locales:** la clave de Django va en `backend/.env`, que no se sube. Al repositorio va `backend/.env.example`. La base de datos y los archivos subidos se agregan al `.gitignore`.
- **La demo es honesta:** en FreshRetailNet los productos y las categorías son códigos (por ejemplo, «280») y las cantidades vienen en la escala de los datos de origen, con decimales. La demo los muestra así; no se inventan nombres de panadería.

## Cómo se arma

- **Estructura:** `backend/` con Django y Django REST Framework, base de datos SQLite y cuatro partes: cuentas, empresas, ventas y producción. El plan justifica cada una (principio I).
- **Sesión:** con cookie de Django.
- **Motor en segundo plano:** corre en un hilo, sin Celery ni Redis (principio I).
  - Una empresa tiene una sola corrida a la vez, controlada con un UPDATE condicional.
  - Una corrida que quedó a medias, por ejemplo si se reinició el servidor, se marca como fallida y se puede reintentar.
  - En las pruebas, el motor corre sin hilo.
- **Dependencias nuevas:** `django` y `djangorestframework`, con versiones fijas. `openpyxl`, para leer Excel, ya está.
- **Contrato:** la spec trae la lista de rutas de la API y sus respuestas, pensada pantalla por pantalla: inicio, producción, resultados y datos.

## Pruebas

- **El recorrido completo por la API, con datos reales:**
  1. registrarse y crear la empresa;
  2. subir `tienda_demo.csv`, confirmar las columnas y pasar la revisión y los productos;
  3. aprender y ver la producción del 26-06-2024;
  4. cambiar una cantidad y aprobar;
  5. cerrar el día con `dia_2024-06-26.csv`;
  6. ver cómo resultó y la producción del 27-06.
- **Igual al motor:** la producción que entrega la API es igual a la de `generico.sugerir` con la misma tabla.
- **Privacidad:** una empresa no ve los datos de otra, y borrar la cuenta borra todo.
- **Archivos reales con formato chileno:** fechas día-mes-año con «-» y «/», «;» y coma decimal, Latin-1, BOM y Excel se leen igual que el CSV de la demo. Las pruebas generan esos archivos a partir de los datos reales, porque `.gitignore` no deja subir CSV.
- **Archivos que fallan:** uno dañado, uno sin las columnas obligatorias, uno con menos de 14 días, uno agrupado por mes, uno con fechas futuras y uno con líneas con problemas dan el veredicto y el detalle correctos.
- **Cierre:** las reglas de lo que sobró, se agotó y quién acertó, con números a mano; un cierre sin ventas; y volver a cerrar el mismo día.
- **Las pruebas de antes:** las 76 siguen pasando.

## Fuera de esta spec

- **IA (spec 005):** la propuesta de columnas, el texto de la revisión, detectar códigos que no son productos y proponer la duración por el nombre del producto.
- **Conectar el frontend de Figma:** propongo reservar la spec 006 para eso. La spec trae la lista de textos de Figma que hay que ajustar, como «8 semanas», el orden del cierre, «se agotó a las 16:35», `.xls` y «corte de luz».
- **Más adelante:**
  - Google, recuperar la contraseña, correos y WhatsApp;
  - equipo y encargados (ruta 9), costos propios (ruta 11), unidades y bandejas (ruta 12), empresa de ejemplo (ruta 3), días cerrados y lo planificado para mañana (ruta 15);
  - venta perdida por agotados (HU-12), conectar la caja o el ERP (HU-21) y el vendedor que marca lo agotado (HU-23);
  - aprendizaje semanal y resúmenes (HU-26 a HU-31);
  - columnas de stock y de lo planificado, y el historial de días anteriores (ruta 19);
  - PDF, imprimir y enlace para compartir;
  - varios rubros por empresa.
- **La spec trae una tabla por ruta** que dice qué entra completo, qué entra en parte y qué queda fuera (principio VII).

## Decisiones que necesito que apruebes

1. **Enmienda del principio VIII, MAYOR (4.0.0).** Permitir los datos de la cuenta cambia lo que el principio prohíbe, y eso es redefinirlo. Es el mismo caso de la 3.0.0, que relajó el principio II y fue MAYOR. El texto diría:
   - los datos de ventas no llevan datos de personas;
   - la cuenta guarda solo lo mínimo para entrar (nombre, correo y contraseña con hash) y se puede borrar;
   - el archivo original, que puede traer datos de clientes, se procesa y se borra sin guardarlos.
2. **El ciclo diario:** cerrar el día y después aprobar el siguiente, al revés del orden de Figma.
3. **Cantidades en unidades:** si las ventas son enteras, la sugerida se redondea a la unidad en la dirección de los costos.
4. **Rubro → escenario de costos:** carnicería y flores van con frutas (margen 30 %, se bota); es un supuesto que no medimos.
5. **Qué queda fuera:** la lista de arriba. Lo que entra alcanza para la demo completa: la ruta 1 y el cierre de la ruta 2.
6. **Reservar la spec 006** para conectar el frontend.
