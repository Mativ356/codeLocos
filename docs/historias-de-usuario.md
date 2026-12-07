# Justo · historias de usuario por ruta

> Copia del texto con que se diseñaron las pantallas en Figma (2026-12-06). Las specs citan sus historias por número (HU-01 a HU-66). Las cifras medidas vigentes están en el README y en [mejora-por-tienda.md](mejora-por-tienda.md); lo que cada spec cambia de estas historias lo dice la spec.

## Contexto

**El problema.** Las empresas que producen o compran perecibles cada día deciden cada tarde cuánto hacer de cada producto. Son panaderías, verdulerías, cocinas, pastelerías, carnicerías, florerías y tiendas de frescos. Casi siempre repiten lo que vendieron la semana pasada. Si se pasan, lo que sobra se bota. Si se quedan cortas, el producto se agota y pierden ventas sin darse cuenta, porque nadie anota lo que no se pudo vender.

**Qué es Justo.** Un SaaS web para cualquiera de esas empresas:
1. Sube el archivo de ventas que saca de su caja, sin prepararlo.
2. Una IA revisa el archivo y le dice si sirve y qué cambiar.
3. Un agente aprende cómo se vende cada producto y le dice cuánto producir mañana.
4. La persona revisa, cambia lo que quiera y aprueba.

**Cómo decide la app**
- Agrupa los productos según cómo se venden: parejo, con altibajos, de vez en cuando, o de vez en cuando y en cantidades muy distintas. Para cada grupo prueba varios modelos de pronóstico.
- Compara cada modelo con lo que hace hoy la empresa, repetir la semana pasada, usando sus últimas 4 semanas. Solo usa un modelo si le gana por al menos 2 %. Si no, sugiere lo mismo que la semana pasada y lo dice.
- Convierte el pronóstico en una cantidad según lo que le cuesta a la empresa que sobre o que falte. Para eso le basta saber dos datos: cuánto gana por producto y qué pasa con lo que sobra.
- Los productos que se venden de forma muy irregular quedan "por encargo", sin sugerencia.

**Reglas que cruzan todas las historias**
- **La persona decide.** La app sugiere; nada se produce sin que alguien lo apruebe.
- **La app no modifica los datos.** Las líneas con problemas no se usan. La app dice cuáles son y cómo corregirlas en el sistema propio.
- **No mira el futuro.** Toda comparación se mide en semanas que el modelo no vio.
- **Dice la verdad.** Si no le gana al método de la empresa, lo dice. Cada número muestra si es medido, estimado o un valor típico.
- **Datos privados.** Los datos de una empresa no se usan para otra, y la empresa puede descargarlos o borrarlos.

**Lo que ya existe.** El motor de pronóstico está probado con dos conjuntos de datos públicos reales:
- FreshRetailNet-50K: 40 tiendas de frescos. Se equivoca 27 % menos que repetir la semana pasada.
- Online Retail II: tienda en línea.

Ya genera la tabla de producción de mañana con su explicación. Falta la app web alrededor del motor.

**Alcance de esta versión: productos de un día.** Por ahora, Justo sugiere cuánto producir solo de los productos que se hacen y se venden el mismo día, como el pan, los pasteles del día o la comida preparada. Lo que no se vende ese día ya no sirve: se bota o se rebaja. Así, lo que sobró es simplemente lo producido menos lo vendido.

Los productos que duran varios días, como una torta que dura una semana, se anotan pero no se sugieren: aparecen en la lista marcados "dura varios días", sin cantidad. El dueño indica cuánto dura cada producto cuando la IA aprueba su archivo, y la IA le propone el valor (HU-09). Para sugerirlos, el modelo tendría que llevar la cuenta de lo que queda de días anteriores. Eso queda para una versión siguiente.

**Plataforma.** Web, pensada para computador; la demo se muestra en computador. El celular queda para después.

**Demo del hackathon.** La ruta 1 completa, con una empresa nueva. Cierra con la ruta 2: al día siguiente, cómo resultó lo que se produjo.

---

## Historias

Cada ruta es una necesidad contada desde el inicio. Sus historias van en el orden en que ocurren. Cada historia tiene la forma "Como…, quiero…, para…" y debajo trae sus **criterios de aceptación**.

**Usuarios**
- **Dueño**: crea la cuenta, define la empresa, sube ventas, pone costos y ve los resultados.
- **Encargado**: revisa y aprueba la producción de su local cada tarde. En una empresa chica, es el mismo dueño.
- **Vendedor**: marca en el mostrador qué producto se agotó. Es opcional.

**Rutas**

| # | Ruta | Cuándo pasa |
|---|---|---|
| 1 | Empresa nueva: de registrarse a su primera producción (demo) | Primer uso |
| 2 | Después de producir: qué pasó, qué aprendo y cuánto confío | Cada día y cada semana |
| 3 | Mirar un ejemplo antes de subir mis datos | Primer uso |
| 4 | El archivo no se puede leer | Primer uso |
| 5 | El archivo se lee, pero no sirve | Primer uso |
| 6 | El archivo sirve, con observaciones | Primer uso |
| 7 | Tengo poca historia | Primer uso |
| 8 | La app no le gana a mi método | Primer uso |
| 9 | Sumar a mi equipo | Configuración |
| 10 | Varios locales | Configuración |
| 11 | Ajustar mis costos | Configuración |
| 12 | Cómo produzco: unidades y bandejas | Configuración |
| 13 | Tarde normal | Cada día |
| 14 | Faltan las ventas de hoy | Cada día |
| 15 | Mañana es un día distinto | Cada día |
| 16 | Producto nuevo | Cuando pasa |
| 17 | Producto que dejé de vender | Cuando pasa |
| 18 | Producto que cambió | Cuando pasa |
| 19 | Revisar días anteriores | Cuando quiera |
| 20 | Mi cuenta y mis datos | Cuando quiera |
| 21 | Producto que dura varios días | Cuando pasa |

---

## Ruta 1 · Empresa nueva: de registrarse a su primera producción (demo)

### HU-01 · Registrarme
**Como** dueño de una empresa nueva, **quiero** crear una cuenta con mi correo o con Google, **para** empezar a usar la app.
- Puedo registrarme con nombre, correo y contraseña, o con Google.
- Si el correo ya existe, la app me ofrece iniciar sesión.
- Al registrarme, paso a definir mi empresa.

### HU-02 · Iniciar sesión
**Como** usuario con cuenta, **quiero** iniciar sesión, **para** volver a mi panel.
- Entro con correo y contraseña, o con Google.
- Puedo recuperar mi contraseña por correo.
- Si mi empresa no está definida, voy a definirla. Si ya está, voy a mi panel.

### HU-03 · Definir mi empresa
**Como** dueño, **quiero** contar qué vendo y cómo trabajo, **para** que la app se ajuste a mi negocio.
- Ingreso el nombre de la empresa y el rubro o los rubros.
- Indico si produzco, compro a proveedores o ambas cosas.
- Ingreso mis locales, y los días y la hora en que abre cada uno.
- Al guardar, llego al panel de mi empresa.

### HU-04 · Saber qué archivo subir
**Como** dueño, **quiero** que el panel me diga qué archivo de ventas necesita, **para** no exportar algo que no sirve.
- Mientras no haya un archivo aprobado, solo está disponible **subir ventas**. El resto del panel se ve, pero bloqueado.
- La app me recomienda cómo debe venir el archivo:
  - fecha, producto y cantidad;
  - al menos 8 semanas;
  - una columna de local, si tengo varios;
  - si puedo, cuándo se agotó cada producto.
- Puedo descargar una plantilla.

### HU-05 · Subir mis ventas
**Como** dueño, **quiero** subir el archivo de ventas de mi caja tal como sale, **para** no tener que prepararlo a mano.
- Acepta CSV y Excel.
- Acepta ventas por día o el detalle de boletas. Si son boletas, la app las suma por día y producto.
- Veo el avance mientras se sube.

### HU-06 · Confirmar mis columnas
**Como** dueño, **quiero** que la app reconozca sola qué columna es cada dato y me deje corregirla, **para** no tener que renombrar nada.
- La app propone qué columna es la fecha, el producto, la cantidad, el local, la categoría y el dato de agotado.
- Veo las primeras filas del archivo con esas columnas.
- Puedo corregir cualquiera antes de seguir.

### HU-07 · Saber si mi archivo sirve
**Como** dueño, **quiero** que la IA analice mi archivo y me diga si sirve, **para** saber si puedo seguir.
- La respuesta es una de tres: **aprobado**, **aprobado con observaciones** o **rechazado**.
- Me dice qué encontró: desde qué fecha hasta cuál, cuántas semanas, productos y locales.
- Mientras analiza, veo en qué paso va.

### HU-08 · Saber qué líneas no se usan
**Como** dueño, **quiero** saber qué líneas de mi archivo no se usarán y por qué, **para** encontrarlas en mi sistema.
- Veo cada problema con cuántas líneas tiene y un ejemplo. Por ejemplo: boletas anuladas, líneas repetidas, precio cero o códigos que no son productos.
- Puedo ver y descargar las líneas de cada problema.
- La app nunca modifica mis datos.

### HU-09 · Revisar mis productos y cuánto duran
**Como** dueño, **quiero** que la app me muestre los productos que encontró en mi archivo y me deje decir cuántos días se puede vender cada uno, **para** no tener que escribir la lista a mano.
- Aparece cuando la IA aprueba el archivo, antes de que la app empiece a aprender.
- La app lista todos los productos del archivo, con su categoría y cuánto se vende al día.
- Para cada producto, la IA propone cuántos días se puede vender, a partir del nombre y del rubro. Por ejemplo: "Marraqueta: 1 día", "Torta de mil hojas: varios días". Cada propuesta va marcada como **propuesta** hasta que la confirmo.
- Solo tengo que corregir las excepciones:
  - puedo cambiar varios productos a la vez, por categoría o seleccionándolos;
  - puedo buscar y filtrar, por ejemplo "ver solo los de varios días".
- En la misma lista puedo marcar los productos que ya no vendo, para que no aparezcan en la producción.
- Al confirmar, los productos de un día entran a la producción de mañana. Los de varios días quedan marcados "dura varios días", sin sugerencia por ahora.

### HU-10 · Ver qué aprende la app
**Como** dueño, **quiero** ver qué hace la app mientras aprende de mis ventas, **para** saber que avanza y cuánto falta.
- Con el archivo aprobado, el panel se desbloquea y el agente empieza a aprender.
- Veo los pasos:
  1. agrupar los productos según cómo se venden;
  2. probar modelos;
  3. comparar con repetir la semana pasada;
  4. calcular las cantidades.
- Si cierro la página, me avisa por correo cuando termina.

### HU-11 · Ver si la app me sirve
**Como** dueño, **quiero** ver si la app se equivoca menos que repetir lo de la semana pasada, medido con mis propias ventas, **para** decidir si la uso.
- Veo cuánto menos se equivoca, en %, en mis últimas 4 semanas.
- Veo cuántos productos tienen sugerencia, cuántos quedan con lo de la semana pasada, cuántos van por encargo y cuántos tienen poca historia.
- Puedo ver el detalle por grupo de productos: cómo se venden, qué modelo se eligió y su error.

### HU-12 · Ver cuánta venta perdí
**Como** dueño, **quiero** saber cuánta venta perdí porque se me agotaron productos, **para** dimensionar el problema.
- Solo aparece si mi archivo trae cuándo se agotó cada producto.
- Veo en qué % de los días hubo productos agotados y cuánto más se habría vendido.

### HU-13 · Empezar con costos típicos
**Como** dueño que no conoce sus costos exactos, **quiero** que la app use valores típicos de mi rubro, **para** empezar igual.
- La app usa dos datos por rubro: cuánto gano por producto y qué pasa con lo que sobra.
- Se muestran marcados como "valor típico".
- Puedo cambiarlos cuando quiera (ruta 11).

### HU-14 · Ver cuánto producir mañana
**Como** encargado, **quiero** ver cuánto producir mañana de cada producto y por qué, **para** decidir rápido.
- Cada producto muestra la cantidad sugerida, lo que se vendió la semana pasada y una razón corta.
- Primero aparecen los que necesitan atención: datos con problemas, por encargo y poca historia.
- Puedo filtrar y buscar productos.

### HU-15 · Entender un producto
**Como** encargado, **quiero** ver la historia de un producto y la explicación completa de su sugerencia, **para** confiar en el número.
- Veo sus ventas de las últimas semanas, lo que se esperaba y lo que se sugirió.
- Veo marcados los días en que se agotó.
- Veo qué costos se usaron.

### HU-16 · Ver los productos por encargo
**Como** encargado, **quiero** saber qué productos no tienen sugerencia porque se venden de forma muy irregular, **para** producir solo lo encargado.
- Esos productos aparecen marcados "por encargo", sin cantidad sugerida.
- La razón lo explica en una línea.

### HU-17 · Ver los productos con datos raros
**Como** encargado, **quiero** saber qué productos tienen datos con problemas, **para** revisarlos antes de aprobar.
- Esos productos aparecen marcados, con el problema y en cuántos días ocurrió.

### HU-18 · Cambiar una cantidad
**Como** encargado, **quiero** cambiar una cantidad sugerida y decir por qué, **para** usar lo que sé y la app no sabe.
- Puedo cambiar cualquier cantidad.
- Puedo indicar el motivo: pedido grande, evento, clima u otro.
- Queda a la vista qué cambié y cuál era la sugerencia.

### HU-19 · Aprobar la producción
**Como** encargado, **quiero** aprobar la producción de mañana, **para** dejarla lista.
- Puedo aprobar todo de una vez o producto por producto.
- Queda registrado quién la aprobó y a qué hora.
- Puedo reabrirla para editarla mientras no haya pasado el día.

### HU-20 · Llevarme la producción
**Como** encargado, **quiero** descargar, imprimir o compartir la producción aprobada, **para** que mi equipo la use.
- Puedo descargarla como planilla o PDF.
- Puedo imprimirla.
- Puedo compartir un enlace de solo lectura.

---

## Ruta 2 · Después de producir: qué pasó, qué aprendo y cuánto confío

*Continúa la ruta 1. Es el ciclo que se repite cada día y cada semana, y cierra la demo: el usuario hizo caso, produjo y vendió. Ahora ve qué pasó de verdad y la app aprende de eso.*

### HU-21 · Que las ventas del día lleguen solas
**Como** dueño, **quiero** conectar mi sistema de ventas (mi caja o mi ERP) a la app, **para** que las ventas de cada día lleguen solas y no tenga que subir archivos.
- Conecto mi sistema una vez, desde la configuración de mi empresa.
- Cada noche, después de la hora de cierre, la app trae sola las ventas del día y las revisa igual que un archivo subido.
- Al día siguiente veo cuándo llegaron las últimas ventas: "Ventas al día · recibidas a las 22:05".
- Si la conexión falla, la app me avisa y me deja subir el archivo del día a mano (HU-22).
- Mientras no conecte mi sistema, cierro el día subiendo el archivo (HU-22).
- Conectar el sistema es una opción: la app funciona igual subiendo archivos.

### HU-22 · Cerrar el día subiendo el archivo del día
**Como** encargado, **quiero** cerrar el día subiendo el archivo de ventas que saca mi caja, **para** no anotar nada a mano.
- Subo el archivo del día. La app recuerda mis columnas y solo avisa si encuentra problemas. Si mi sistema está conectado, este paso no existe: las ventas ya llegaron solas.
- La app me hace una sola pregunta: "¿produjiste lo que aprobaste?".
  - Si respondo **sí**, la app deduce todo lo demás.
  - Si respondo **no**, corrijo solo los productos donde produje otra cantidad.
- Con el archivo y lo producido, la app deduce:
  - **lo vendido**, del archivo;
  - **lo que sobró**: lo producido menos lo vendido;
  - **lo que se agotó**: los productos donde se vendió todo lo producido. Si el archivo trae la hora de cada venta, toma la última venta como la hora en que se agotó.
- Veo lo deducido y puedo corregir cualquier número antes de guardar.

### HU-23 · Marcar lo que se agotó, si mi caja no guarda la hora
**Como** vendedor, **quiero** marcar en un toque que un producto se agotó, **para** que la app sepa a qué hora pasó cuando el archivo no lo dice.
- Solo hace falta si el archivo de mi caja no trae la hora de cada venta.
- Marco el producto y la app guarda la hora.
- Con la hora, la app estima cuánto más se habría vendido. Sin ella, solo sabe que ese día se agotó.

### HU-24 · Ver cómo resultó ayer
**Como** encargado, **quiero** ver, producto por producto, lo que se sugirió, lo que aprobé, lo que vendí, lo que sobró y lo que se agotó, **para** saber si acertamos.
- Arriba van los 3 productos con más diferencia: los que más sobraron y los que más faltaron.
- Cada producto dice si quedó bien, si sobró o si faltó.
- Donde cambié la sugerencia, veo quién acertó más: la sugerencia o mi cambio.

### HU-25 · Explicar un día raro
**Como** encargado, **quiero** marcar que ayer fue un día fuera de lo normal, **para** que la app no lo aprenda como si fuera un día cualquiera.
- Puedo elegir: evento cerca, corte de luz, clima extremo, cerré antes u otro.
- La app lo tiene en cuenta al aprender y lo muestra en el historial.

### HU-26 · Que la app aprenda sola
**Como** dueño, **quiero** que la app aprenda cada semana de lo que pasó, sin que yo haga nada, **para** que sus sugerencias mejoren.
- Cada semana vuelve a aprender con todas las ventas, los agotados y los días raros.
- Me cuenta en palabras qué cambió. Por ejemplo: "Los viernes vendes más de lo que esperaba: subí la sugerencia del viernes".
- Si un producto cambió su forma de venderse, me avisa (ruta 18).

### HU-27 · Ver cómo me va cada semana
**Como** dueño, **quiero** ver cada semana cuánto sobró y cuánto faltó, comparado con antes de usar la app, **para** saber si me está sirviendo.
- Disponible desde la segunda semana de uso. Compara contra las 4 semanas anteriores a usar la app.
- Muestra **lo que sobró y lo que faltó, siempre juntos**, para que bajar uno no esconda que subió el otro.
- Con mis costos, estima cuánta plata me ahorré, marcado como **estimado**.
- Lo veo en total, por rubro y por producto.

### HU-28 · Saber si mis cambios acertaron
**Como** dueño, **quiero** saber si los cambios a las sugerencias acertaron más que la app, **para** decidir cuándo confiar en ella.
- Veo cuántas veces el cambio acertó más que la sugerencia, y cuántas menos.
- Veo en qué productos y por qué motivo cambio más seguido.

### HU-29 · Recibir el resumen sin entrar
**Como** dueño, **quiero** recibir el resumen de la semana por correo o WhatsApp, **para** no tener que entrar a buscarlo.
- Llega una vez por semana, con lo que sobró, lo que faltó y lo más importante a revisar.
- Puedo desactivarlo.

### HU-30 · Confiar más en los productos que funcionan
**Como** dueño, **quiero** dejar aprobados automáticamente los productos donde la app acierta siempre, **para** revisar cada tarde solo lo que lo necesita.
- La app me lo propone solo para productos con al menos 4 semanas acertando y sin problemas de datos.
- Lo activo yo, producto por producto, y lo puedo desactivar cuando quiera.
- Esos productos siguen en la lista, marcados "aprobado automáticamente", y los puedo cambiar antes de la hora de cierre.
- Si un producto empieza a fallar, la app deja de aprobarlo sola y me avisa.

### HU-31 · Avisar cuando un producto falla seguido
**Como** dueño, **quiero** un aviso cuando un producto sobra o falta varios días seguidos, **para** revisar qué pasa.
- El aviso dice cuántos días y cuánto.
- Me sugiere qué revisar: los costos de ese producto, un cambio en cómo se vende o un problema de datos.

---

## Ruta 3 · Mirar un ejemplo antes de subir mis datos

### HU-32 · Probar con una empresa de ejemplo
**Como** dueño que todavía no tiene su archivo, **quiero** probar la app con una empresa de ejemplo, **para** decidir si vale la pena.
- Desde el panel bloqueado puedo elegir "probar con una empresa de ejemplo".
- Recorro todo con datos reales públicos: si la app sirve, la producción de mañana y la aprobación.
- Queda claro en todo momento que son datos de ejemplo.

### HU-33 · Pasar a mis datos
**Como** dueño que probó el ejemplo, **quiero** volver a subir mis propios datos, **para** empezar de verdad.
- Desde el ejemplo puedo ir a subir ventas en un paso.
- El ejemplo no se mezcla con mis datos.

---

## Ruta 4 · El archivo no se puede leer

### HU-34 · Entender por qué no se lee
**Como** dueño, **quiero** un mensaje claro si mi archivo no se puede abrir, **para** saber qué hacer.
- Si no es CSV ni Excel, o está dañado, la app lo dice.
- Si no encuentra fecha, producto o cantidad, dice cuál falta y muestra las columnas que sí encontró.
- Me ofrece la plantilla y subir otro archivo.

---

## Ruta 5 · El archivo se lee, pero no sirve

### HU-35 · Saber qué cambiar
**Como** dueño con el archivo rechazado, **quiero** saber exactamente qué tengo que cambiar, **para** poder empezar.
- Cada problema trae un ejemplo y cómo corregirlo en mi sistema. Por ejemplo:
  - "solo 3 semanas, se necesitan 8";
  - "solo vienen montos, no cantidades";
  - "las ventas vienen sumadas por mes".
- Puedo descargar la plantilla.

### HU-36 · Volver a subir
**Como** dueño, **quiero** subir el archivo corregido y ver qué problemas quedan, **para** saber si terminé.
- La IA lo analiza otra vez.
- Los problemas corregidos desaparecen y los que siguen se mantienen.
- Si queda aprobado, sigo en HU-09.

---

## Ruta 6 · El archivo sirve, con observaciones

### HU-37 · Saber qué mejorar
**Como** dueño con el archivo aprobado con observaciones, **quiero** saber qué cambios mejorarían el resultado, **para** decidir si los hago ahora o después.
- Cada observación dice qué pasa y qué hacer. Por ejemplo:
  - "no trae cuándo se agotó cada producto";
  - "12 productos aparecen con dos nombres".
- Puedo seguir sin hacer los cambios.

### HU-38 · Responder lo que la app no sabe
**Como** dueño, **quiero** que la app me pregunte lo que no puede adivinar de mis datos, **para** que no lo interprete mal.
- Si casi todos los días sin ventas son el mismo día de la semana, me pregunta si cierro ese día.
- Si faltan días sueltos, me pregunta si estuvo cerrado o si faltan datos.
- Mis respuestas se guardan y no me las vuelve a preguntar.

---

## Ruta 7 · Tengo poca historia

### HU-39 · Saber cuánto me falta
**Como** dueño con menos de 8 semanas de ventas, **quiero** saber cuánto me falta, **para** saber cuándo la app empezará a pronosticar.
- La app me dice cuántas semanas tengo y cuántas faltan.

### HU-40 · Usar la app mientras junto historia
**Como** dueño con poca historia, **quiero** usar la app igual, **para** no esperar semanas.
- Mientras tanto, la sugerencia es lo de la semana pasada, marcada así.
- Cuando llego a 8 semanas, la app me avisa que ya pronostica.

---

## Ruta 8 · La app no le gana a mi método

### HU-41 · Que me lo digan
**Como** dueño, **quiero** que la app me diga si no le gana a repetir la semana pasada, **para** no cambiar mi forma de trabajar por nada.
- Si la mejora es menor que 2 %, la app lo dice claro.
- Me sugiere lo mismo que la semana pasada.
- Me dice qué ayudaría: más historia o el dato de cuándo se agotó cada producto.

### HU-42 · Que lo vuelva a medir
**Como** dueño, **quiero** que la app vuelva a medir cada semana, **para** saber si con más datos empieza a ganar.
- Cada semana la app vuelve a comparar y me avisa si cambia el resultado.

---

## Ruta 9 · Sumar a mi equipo

### HU-43 · Invitar a un encargado
**Como** dueño, **quiero** invitar al encargado de cada local, **para** que él apruebe la producción.
- Lo invito con su correo y elijo su local.
- Recibe un correo para crear su cuenta.

### HU-44 · Entrar como encargado
**Como** encargado, **quiero** entrar y ver solo lo que me toca, **para** no perderme.
- Veo la producción de mañana de mi local, las ventas y el cierre del día.
- No veo costos, resultados ni configuración.

### HU-45 · Quitar a alguien
**Como** dueño, **quiero** quitar el acceso a alguien que ya no trabaja conmigo, **para** cuidar mi información.
- Puedo quitarlo de la lista. Pierde el acceso de inmediato.

---

## Ruta 10 · Varios locales

### HU-46 · Una producción por local
**Como** dueño con varios locales, **quiero** una producción por local, **para** que cada uno produzca lo suyo.
- Si el archivo trae la columna de local, la app separa las ventas por local.
- Puedo cambiar de local desde el panel.

### HU-47 · Ver todos mis locales
**Como** dueño, **quiero** ver en un lugar qué locales ya aprobaron su producción, **para** saber si falta alguno.
- Veo cada local con su estado: pendiente o aprobada, y por quién.

---

## Ruta 11 · Ajustar mis costos

### HU-48 · Poner mis costos
**Como** dueño, **quiero** poner cuánto gano y qué pasa con lo que sobra, por rubro o por producto, **para** que las cantidades cuiden mi plata.
- Veo los costos actuales y si son "valor típico" o míos.
- Puedo cambiarlos por rubro o por producto.

### HU-49 · Entender el efecto
**Como** dueño, **quiero** ver en palabras qué cambia con mis costos, **para** entender por qué se sugiere más o menos.
- La app me dice si con esos costos conviene que sobre un poco o que falte un poco.
- La producción de mañana se recalcula y veo cuánto cambió.

---

## Ruta 12 · Cómo produzco: unidades y bandejas

### HU-50 · Producir sin hacer cuentas
**Como** encargado, **quiero** las cantidades en unidades enteras o en bandejas, **para** producir sin hacer cuentas.
- Por producto o por rubro, indico si se produce por unidad, por kilo o por bandeja de N.
- Indico si redondeo hacia arriba o al más cercano.
- La producción de mañana se muestra en esa unidad.

---

## Ruta 13 · Tarde normal

### HU-51 · Ver qué tengo pendiente
**Como** encargado, **quiero** ver al entrar qué tengo pendiente, **para** no olvidar nada.
- El panel me dice si faltan las ventas de hoy y si la producción de mañana está pendiente.

### HU-52 · Subir las ventas del día
**Como** encargado, **quiero** subir las ventas del día en un paso, **para** que la sugerencia de mañana las considere.
- La app recuerda mis columnas.
- Solo me avisa si encuentra problemas.

### HU-53 · Aprobar en pocos minutos
**Como** encargado, **quiero** revisar y aprobar la producción de mañana en pocos minutos, **para** seguir con mi día.
- Es igual que HU-14 a HU-20.

---

## Ruta 14 · Faltan las ventas de hoy

### HU-54 · Aviso de datos viejos
**Como** encargado, **quiero** un aviso si la sugerencia no considera las últimas ventas, **para** no aprobar con datos viejos.
- La app dice cuál es el último día de ventas que tiene.
- Me ofrece subir las ventas que faltan.
- Si las subo, la producción de mañana se recalcula.

---

## Ruta 15 · Mañana es un día distinto

### HU-55 · Día cerrado
**Como** encargado, **quiero** que la app no sugiera producción para un día en que el local está cerrado, **para** no perder tiempo.
- Si mañana el local cierra, la app lo dice y no hay nada que aprobar.

### HU-56 · Feriado, promoción o evento
**Como** dueño, **quiero** marcar un feriado, una promoción o un evento que viene, **para** que la sugerencia lo considere.
- Lo marco en un calendario.
- La producción de ese día dice que ya lo consideró, para no ajustarlo dos veces.

---

## Ruta 16 · Producto nuevo

### HU-57 · Agregar un producto
**Como** dueño, **quiero** agregar un producto que todavía no tiene ventas, **para** incluirlo en la producción.
- Ingreso el nombre, el rubro y una cantidad para los primeros días.
- La app usa esa cantidad hasta tener 8 semanas de ventas, y lo indica.

---

## Ruta 17 · Producto que dejé de vender

### HU-58 · Sacarlo de la lista
**Como** dueño, **quiero** que un producto que dejé de vender salga de la producción, **para** no verlo cada tarde.
- Si un producto lleva 4 semanas sin ventas, la app me pregunta si se discontinuó.
- Si digo que sí, sale de la lista. Puedo reactivarlo.

---

## Ruta 18 · Producto que cambió

### HU-59 · Aviso de cambio
**Como** dueño, **quiero** un aviso cuando un producto cambia su forma de venderse, **para** revisarlo.
- Por ejemplo: "pasó a por encargo" o "empezó a venderse parejo".
- Puedo ver el producto desde el aviso.

---

## Ruta 19 · Revisar días anteriores

### HU-60 · Historial de producciones
**Como** dueño, **quiero** ver las producciones de días anteriores, **para** recordar qué se decidió.
- Veo cada día con lo sugerido, lo aprobado, quién aprobó y, si se registró, lo vendido y lo que sobró.

### HU-61 · Historial de archivos
**Como** dueño, **quiero** ver los archivos de ventas que he subido, **para** saber qué datos tiene la app.
- Veo cada archivo con su fecha, los días que cubre y su resultado (aprobado, con observaciones o rechazado).

---

## Ruta 20 · Mi cuenta y mis datos

### HU-62 · Editar mi empresa
**Como** dueño, **quiero** cambiar los datos de mi empresa, **para** mantenerlos al día.
- Puedo cambiar el nombre, los rubros, los locales y los días y horas de atención.

### HU-63 · Descargar mis datos
**Como** dueño, **quiero** descargar todo lo que la app tiene de mi empresa, **para** tener mi información.
- Descargo mis ventas, las producciones y mis costos.

### HU-64 · Borrar mis datos
**Como** dueño, **quiero** borrar mis datos o mi cuenta, **para** decidir sobre mi información.
- Puedo borrar un archivo de ventas o toda la cuenta.
- La app me pide confirmar y me dice qué se borra.
- Mis datos no se usan para otras empresas.

### HU-65 · Cerrar sesión
**Como** usuario, **quiero** cerrar sesión, **para** que nadie más entre desde mi computador.
- Puedo cerrar sesión desde cualquier pantalla.

---

## Ruta 21 · Producto que dura varios días

### HU-66 · Cambiar cuánto dura un producto
**Como** dueño, **quiero** cambiar después cuántos días se puede vender un producto, **para** corregir lo que confirmé al principio.
- Lo cambio desde la lista de productos.
- Si un producto nuevo aparece en el archivo del día, la app me pregunta cuánto dura, con su propuesta, antes de incluirlo.
- Los productos que duran más de un día aparecen en la producción de mañana marcados "dura varios días", sin cantidad sugerida, igual que los productos por encargo. La app me dice por qué: "Este producto dura varios días; por ahora Justo solo sugiere productos de un día".
- La app los sigue registrando, con lo vendido y lo producido, para poder sugerirlos en una versión siguiente.
