# Servilleta 005 · IA en la revisión del archivo

## Qué quiero

Que la IA haga las tres cosas que la spec 004 dejó con reglas simples:

1. **Proponer las columnas (HU-06):** qué columna es la fecha, el producto, la cantidad, el local y la categoría, aunque los encabezados no se llamen así («Fecha Emisión», «Descripción Artículo», «Cant.», «Sucursal», «Familia»).
2. **Proponer cuánto dura cada producto (HU-09):** «1 día» o «varios días», por el nombre del producto y el rubro («Marraqueta: 1 día», «Torta de mil hojas: varios días»). Hoy todos parten en «1 día».
3. **Explicar la revisión en palabras (HU-07, HU-35 a HU-37):** qué encontró, qué no se usa y qué cambiar en el sistema de la caja, a partir de la revisión que la app ya hace con reglas.

La IA **propone y explica; no decide** (principio III). El veredicto, las líneas que no se usan y todas las cifras siguen saliendo de las reglas de la spec 004. Sin IA, o si falla, la app funciona igual que hoy.

## Proveedores (probados el 2026-12-07)

| | Para qué | Medido en la prueba |
|---|---|---|
| `qwen4-35b-a3b` (Model Studio, Alibaba) | principal: columnas en JSON y la explicación | 2,3 s, 48 fichas de salida, 5 de 5 columnas |
| `glm-5.4` (Model Studio) | respaldo si el principal falla o se queda sin cuota | 5,4 s, 218 fichas (solo responde razonando), 5 de 5 |
| Jev (Typesafe) | preguntas de sí o no con su confianza | 0,2 s; 0,98, 0,97 y 0,02 en tres preguntas |

Todo se configura en `backend/.env` (`IA_*`, `DASHSCOPE_API_KEY`, `TYPESAFE_API_KEY`). Sin clave, no hay IA.

## Qué cubre

- **Columnas:** al subir el archivo, la IA recibe los encabezados y unos pocos valores de ejemplo por columna, y devuelve la asignación. La persona la ve en la vista previa y la corrige igual que hoy. Si la IA no responde a tiempo, se usa la propuesta por reglas. La respuesta dice de dónde salió la propuesta (`ia` o `reglas`).
- **Duración:** al aprobar el archivo, la IA propone la duración de cada producto. Va marcada **propuesta** hasta que la persona confirma, como hoy. Un producto sin propuesta queda en «1 día», como hoy.
- **Explicación:** al dar el veredicto, la IA escribe un texto corto para la persona: qué encontró, qué no se usa y qué hacer. **Cada número del texto tiene que estar en la revisión**; si el texto trae un número que la revisión no tiene, se descarta y se muestra el texto por reglas (principio VI). El texto va marcado como escrito por IA.
- **Qué se manda a la IA y qué no (principio VIII):**
  - se mandan los encabezados, hasta 5 valores de ejemplo por columna y los nombres de productos y del rubro;
  - antes de mandar, una regla local descarta las columnas cuyos valores parecen RUT, correo o teléfono: esas no salen de la app, y se avisa que parecen datos de personas;
  - nunca se manda el archivo completo, ni el nombre de la empresa, ni datos de la cuenta;
  - la app dice qué se manda y a quién.
- **Medir antes de usar (principio I):** tres conjuntos de prueba escritos por nosotros, marcados como **ilustrativos** (no son datos de clientes):
  - unos 15 encabezados de cajas y planillas chilenas, con su asignación correcta;
  - unos 60 productos de panadería, frutas y verduras, comida preparada, carnicería y flores, con su duración;
  - las revisiones de la demo y de los archivos con problemas de la spec 004.

  Se compara la IA contra las reglas de hoy. Si la IA no mejora una de las tres cosas, esa parte no se usa y queda anotado.
- **Pruebas sin red:** las pruebas usan un proveedor falso. La medición con los modelos reales es un comando aparte (`manage.py medir_ia`) y sus resultados se anotan en las tareas.

## Reglas

- La IA nunca cambia un dato del archivo ni una cifra (principio IV).
- Una propuesta de la IA nunca se aplica sola: la persona confirma columnas y duraciones (principio III).
- Cada llamada tiene un tiempo máximo (unos 15 s en la pantalla); si se pasa, va el respaldo y después las reglas.
- El razonamiento se apaga en el principal (`IA_EXTRAS`); al respaldo, que solo responde razonando, no se le manda esa opción.

## Fuera de esta spec

- **«Productos con dos nombres» (HU-37)** y **«códigos que no son productos» (HU-08)**: necesitan comparar nombres entre sí y columnas que hoy no se leen (anuladas, precio).
- **La columna de agotado (HU-06):** sigue fuera, como en la 004.
- **Explicar un día raro (HU-25)** y los textos de la ruta 2.
- **Chat o preguntas libres a la IA.**

## Decisiones que necesito que apruebes

1. **Alcance:** las tres partes de arriba (columnas, duración, explicación), y nada más.
2. **Proveedores:**
   - `qwen4-35b-a3b` principal y `glm-5.4` de respaldo para todo;
   - Jev entra solo si en la medición mejora la duración: su confianza permite proponer solo cuando está seguro. Si no mejora, queda fuera y la app usa un solo proveedor (principio I).
3. **Privacidad:** mandar los encabezados, 5 valores de ejemplo por columna y los nombres de los productos, sin las columnas que parecen datos de personas. El principio VIII dice que los datos de una empresa no se usan para otra: el proveedor los procesa para esa empresa y no entrena con ellos (Typesafe lo dice; Alibaba, revisarlo en su política). ¿Basta declararlo en la app y en el README, o lo llevamos a la constitución?
4. **Llamadas en el momento, no en segundo plano:** subir el archivo y aprobarlo tardan unos segundos más (2 a 5 s medidos). Con muchos productos, la duración se pide por tandas.
5. **El tiempo:** son las 12:30 y la entrega es a las 18:00. La spec 005 con estas tres partes cabe en unas 2,5 a 3 horas con el método completo, y deja unas 2 horas para la spec 006 (conectar el frontend) y la entrega. Si prefieres asegurar el frontend primero, la 005 se puede achicar a solo la explicación, o hacerse después de la 006.
