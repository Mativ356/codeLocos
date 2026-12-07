# Contrato: API web

Todas las rutas empiezan con `/api/`, reciben y devuelven JSON en UTF-8 (salvo las subidas, que
son `multipart/form-data`, y las descargas CSV). Las fechas van como `AAAA-MM-DD`, las horas como
`HH:MM` y las marcas de tiempo en ISO 8601 con zona de Chile.

## Reglas comunes

- **Sesión**: cookie de sesión de Django. Toda ruta que cambia algo necesita la cabecera
  `X-CSRFToken` con el valor de la cookie `csrftoken`, que deja `GET /api/csrf`.
- **Sin sesión**: `403 {"error": "sin_sesion"}`.
- **Dato de otra empresa o inexistente**: `404 {"error": "no_existe"}`, igual en los dos casos
  (RF-047).
- **Errores de validación**: `400 {"error": "datos_invalidos", "campos": {"campo": ["mensaje"]}}`.
- **Sin empresa**: toda ruta que necesita la empresa, incluida `GET /api/empresa`, da `409
  {"error": "sin_empresa"}` mientras la cuenta no la defina.
- **Paso que todavía no corresponde** (por ejemplo, aprobar sin producción): `409 {"error":
  "<codigo>", "mensaje": "<texto para la persona>"}`.
- **Etiquetas**: toda cifra publicada lleva su etiqueta (RN-011, principio VI). Cada respuesta
  con cifras trae un campo `etiquetas` que da la etiqueta de cada campo numérico, con la ruta del
  campo como clave (por ejemplo, `"resumen.dias": "medido"`). La tabla «Etiquetas» al final de
  este contrato dice cuáles son. Una cifra que no está en esa tabla no se publica.
- **Textos**: los mensajes para la persona vienen listos en español; el frontend no los arma.

Las pantallas de Figma (`Pronóstico Justo/src/App.tsx`) están entre paréntesis.

---

## Cuenta (pantalla de inicio de sesión)

### `GET /api/csrf` → `200 {}`

### `POST /api/cuenta/registro`

```json
{"nombre": "Catalina Muñoz", "correo": "catalina@ejemplo.cl", "contrasena": "..."}
```

- `201 {"usuario": {"nombre", "correo"}, "siguiente": "empresa"}`; la sesión queda iniciada.
- `409 {"error": "correo_existe", "mensaje": "Ya hay una cuenta con este correo.", "siguiente": "iniciar_sesion"}` (RF-001).
- `400` con los mensajes de la contraseña (RF-002).

### `POST /api/cuenta/sesion` `{"correo", "contrasena"}`

- `200 {"usuario", "siguiente": "empresa" | "panel"}` (RF-003).
- `400 {"error": "credenciales", "mensaje": "El correo o la contraseña no coinciden."}`.

### `DELETE /api/cuenta/sesion` → `204` (HU-65)

### `GET /api/cuenta` → `200 {"nombre", "correo"}`

### `POST /api/cuenta/borrar` `{"contrasena"}`

- `204`: se borran la cuenta, la empresa y todo lo suyo, y se cierran sus sesiones en todos los
  dispositivos (RF-046). Los originales que queden en disco se borran al confirmar el borrado.
  Una corrida en curso termina sin guardar nada.
- `400 {"error": "credenciales", "mensaje": "La contraseña no coincide: no se borró nada."}`;
  `400` sin `contrasena`.

---

## Empresa (pantalla «Configura tu empresa», 2 pasos)

### `GET /api/opciones`

Las listas cerradas que muestra el frontend:

```json
{"rubros": [{"codigo": "panaderia_pasteleria", "nombre": "Panadería y pastelería"}, ...],
 "modos": [...], "motivos_cambio": [...], "motivos_dia_raro": [...]}
```

### `GET /api/empresa`

- `200`:
  ```json
  {"nombre": "Panadería La Espiga", "rubro": "panaderia_pasteleria", "modo": "produce",
   "locales": [{"id": 1, "nombre": "Providencia", "dias": [0,1,2,3,4,5], "abre": "07:00", "cierra": "20:00"}],
   "costos": {"escenario": "Panadería: margen 60 %, lo que sobra se bota",
              "texto": "valor típico de tu rubro", "etiqueta": "supuesto"},
   "vende_en_unidades": null, "editable": true}
  ```
- `409 {"error": "sin_empresa"}` si la cuenta todavía no la tiene.

### `PUT /api/empresa`

Crea o actualiza la empresa con sus locales (RF-004, RF-005).

- **Cuerpo**: el mismo de `GET /api/empresa`, sin `costos`, `vende_en_unidades` ni `editable`.
  Un local con `id` se actualiza; uno sin `id` se crea; uno que no viene se borra.
- **Locales cambiados con un archivo aprobado**: el archivo se descarta con sus ventas, la
  respuesta lo dice (`"archivo_descartado": true`) y el panel vuelve a `subir_ventas` (RF-005).
- **Respuestas**:
  - `200`: la empresa guardada;
  - `409 {"error": "empresa_bloqueada"}`: ya hay productos confirmados (RF-005).

---

## Panel (inicio y panel bloqueado)

### `GET /api/panel`

Dice en qué paso está la empresa y qué se puede hacer (RF-006).

```json
{"paso": "subir_ventas", "fecha": null,
 "disponible": {"subir_ventas": true, "produccion": false, "resultados": false, "datos": false},
 "archivo": null, "corrida": null, "produccion": null, "ultimo_cierre": null,
 "requisitos": {"columnas": ["fecha", "producto", "cantidad"],
                "columnas_opcionales": ["local", "categoria"],
                "local_obligatorio": false,
                "dias_minimos": 14, "dias_motor": 90,
                "texto": "Con 90 días o más se usa el motor completo; desde 14 días, lo mismo que la semana pasada."},
 "avisos": []}
```

- **`paso`**: `subir_ventas`, `confirmar_columnas`, `revisar_productos`, `aprendiendo`,
  `aprobar` (con su fecha), `cerrar_dia` (con su fecha) o `fallo`. La fecha va en `fecha`
  (`AAAA-MM-DD`); en los otros pasos es `null`.
- **`corrida`**: la última, como en `GET /api/corrida`; **`produccion`**: la última,
  `{"id", "fecha", "estado"}`. Las dos son `null` mientras no hay productos confirmados.
- **`avisos`**: incluye el de día incompleto (RN-001).
- **`requisitos`**: lo que la app pide del archivo (RF-007).

### `GET /api/ventas/plantilla.csv`

Plantilla con `fecha;local;producto;categoria;cantidad` y 3 filas de ejemplo marcadas como
ilustrativas (RF-007).

---

## Archivo de historia (pantallas «Subir ventas», «Confirma tus columnas» y «Revisar archivo»)

### `POST /api/ventas/archivos` (multipart: `archivo`)

- **`201`**:
  ```json
  {"id": 7, "columnas": ["fecha_venta", "descripcion", "unidades", "sucursal"],
   "columnas_propuestas": {"fecha": "fecha_venta", "producto": "descripcion", "cantidad": "unidades",
                 "local": "sucursal", "categoria": null},
   "origen_propuesta": "ia",
   "columnas_excluidas": [{"columna": "rut_cliente", "motivo": "rut"}],
   "ia": {"usada": true, "aviso": "Para proponer las columnas se mandaron los encabezados y hasta 5 valores por columna a Model Studio (Alibaba Cloud). Las columnas que parecen datos de personas no se mandaron."},
   "aviso_datos_personales": "El producto, el local y la categoría no deben traer nombres ni datos de clientes."}
  ```
- **Spec 005**: `origen_propuesta` es `ia` o `reglas`. `columnas_excluidas` son las que parecen
  RUT, correo o teléfono (`motivo`: `rut`, `correo` o `telefono`): no se mandan a la IA ni se
  proponen, con o sin IA; la persona igual puede asignarlas. `ia.usada` dice si se mandó algo a la
  IA (aunque al final propongan las reglas) y `ia.aviso` qué y a quién; sin IA,
  `{"usada": false, "aviso": null}`. Una columna que se llama como un dato es ese dato, y si están
  los 5 nombres no se pregunta a la IA.
- **`400 {"error": "no_se_lee" | "formato_xls" | "muy_grande", "mensaje", "que_hacer": [...]}`**:
  RF-008. No se guarda nada.
- **`409 {"error": "productos_confirmados"}`**: ya no se puede reemplazar la historia (RF-016).
- **Si había otro archivo sin confirmar**, queda reemplazado.

### `POST /api/ventas/archivos/{id}/vista` `{"asignacion": {...}}`

- `200 {"filas": [{"fila": 2, "fecha_original": "03/04/2024", "fecha": "2024-04-03", "producto": "Hallulla", "cantidad": 132.0, "local": "Providencia", "categoria": null, "problema": null}, ...], "etiquetas": {"filas[].cantidad": "medido"}}`
- Trae las primeras 10 filas leídas con esa asignación (RF-009). `problema` dice si esa línea
  no se usaría.

### `POST /api/ventas/archivos/{id}/revision` `{"asignacion": {...}}`

Revisa, da el veredicto y borra el original (RF-013 a RF-015 y RF-048).

```json
{"id": 7, "veredicto": "aprobado_con_observaciones",
 "motivos": [{"codigo": "menos_de_90_dias", "texto": "El archivo tiene 60 días: se sugerirá lo mismo que la semana pasada hasta llegar a 90 días (faltan 5 semanas)."}],
 "resumen": {"desde": "2024-03-28", "hasta": "2024-06-25", "dias": 90, "semanas": 12,
             "productos": 33, "locales": 1, "dias_sin_venta": 0,
             "lineas": 2970, "lineas_usadas": 2970, "lineas_sumadas": 0,
             "etiqueta": "medido"},
 "problemas": [{"codigo": "cantidad_negativa", "titulo": "Cantidad negativa", "lineas": 2,
                "ejemplo": {"fila": 184, "valores": {"fecha": "03-04-2024", "producto": "Hallulla", "cantidad": "-3"}},
                "explicacion": "Estas líneas no se usan. Revísalas en tu caja (por ejemplo, devoluciones).",
                "descarga": "/api/ventas/archivos/7/problemas/cantidad_negativa.csv"}],
 "observaciones": [{"codigo": "dias_sin_venta", "texto": "...", "etiqueta": "supuesto"}],
 "explicacion": {"texto": "Tu archivo sirve con observaciones: no usaremos 2 líneas con cantidad negativa...",
                 "origen": "ia",
                 "aviso": "Texto escrito por IA a partir de la revisión; las cifras son las de la revisión."},
 "siguiente": "revisar_productos"}
```

- **`explicacion`** (spec 005), con cualquier veredicto: `origen` `ia` o `reglas`; `aviso` es
  `null` con `reglas`. El texto de la IA solo llega si cada número que nombra está en la revisión
  y nombra el conteo de cada problema; si no, son los textos de la revisión juntos. Es texto, sin
  etiqueta: las cifras que nombra son las de arriba. Los archivos revisados antes de la 005 no la
  traen.

- **`veredicto`**: `aprobado`, `aprobado_con_observaciones` o `rechazado`. Con `rechazado`,
  `siguiente` es `subir_ventas` y los problemas no traen `descarga` (RF-048).
- **`409 {"error": "original_vencido"}`**: el original ya se borró (más de 24 horas); hay que
  subirlo de nuevo.
- **`409 {"error": "ya_revisado"}`**: el archivo ya tiene veredicto (también en `/vista`); para
  cambiar algo se sube de nuevo.

### `GET /api/ventas/archivos/{id}`

La misma respuesta de la revisión, guardada. Si todavía no se revisa: `{"id", "estado":
"subido", "columnas", "columnas_propuestas", "origen_propuesta", "columnas_excluidas",
"original_disponible"}`. `origen_propuesta` es `null` en los archivos subidos antes de la 005.

### `GET /api/ventas/archivos/{id}/problemas/{codigo}.csv`

Las líneas de ese problema: `fila` más las columnas asignadas, como venían (RF-013).

---

## Productos (pantalla «¿Cuánto dura cada producto?»)

### `GET /api/productos`

```json
{"productos": [{"id": 3, "nombre": "280", "categoria": "12",
                "venta_media": {"valor": 4.2, "etiqueta": "medido"},
                "duracion": "un_dia", "duracion_propuesta": true, "duracion_origen": "regla",
                "se_vende": true, "nuevo": false}],
 "conteo": {"todos": 33, "varios_dias": 0, "no_se_venden": 0, "propuestas": 33},
 "confirmados": false}
```

- `nuevo` marca los que llegaron en un cierre y esperan confirmación (RF-041): los que están en
  propuesta cuando la empresa ya confirmó otros.
- `venta_media` va con 1 decimal (la mitad hacia arriba); sin ninguna venta mayor que 0, es 0.
- `confirmados` es verdadero si hay productos y ninguno queda en propuesta.
- `duracion_origen` (spec 005): `ia` si la propuso la IA al aprobarse la historia, `regla` si quedó
  en «1 día» por la regla (sin IA, nombres sin letras como «280», productos de un cierre) y
  `persona` si la cambió la persona con `PATCH`.
- `etiquetas`: `productos[].venta_media` y `conteo.*`, `medido`.

### `PATCH /api/productos`

```json
{"ids": [3, 4]} | {"categoria": "12"}, "duracion": "varios_dias", "se_vende": false
```

- Cambia varios a la vez (RF-018), solo productos con la duración en propuesta. Va `ids` o
  `categoria` (uno de los dos) y `duracion`, `se_vende` o los dos.
- Por `categoria` se cambian las propuestas de esa categoría; los confirmados no se tocan.
- Devuelve lo mismo que `GET`.
- `409 {"error": "producto_confirmado", "mensaje", "productos": [{"id", "nombre"}]}`: con `ids`,
  si alguno ya está confirmado; con `categoria`, si ninguno de esa categoría está en propuesta.
  No cambia nada.
- `404 no_existe` si algún `id` no es de la empresa (RF-047); `400 datos_invalidos` si la
  categoría no tiene productos.

### `POST /api/productos/confirmar`

- Confirma todas las propuestas.
- Si la empresa todavía no tiene producción, lanza la corrida (RF-020): `202 {"corrida": {...}}`.
- `200 {"corrida": {...}}` si no hacía falta aprender (ya hay producción: los confirmados entran
  la próxima vez que aprenda, RF-019) o si ya había una corrida activa (se devuelve esa).
- `409 {"error": "sin_productos_motor"}`: ningún producto entraría al motor (todos de varios días
  o que ya no se venden); no se confirma nada (RF-018).

---

## Aprender (pantalla «Justo aprendió de tus ventas»)

### `GET /api/corrida`

```json
{"id": 12, "estado": "aprendiendo", "motivo": "productos_confirmados",
 "creada": "...", "iniciada": "...", "terminada": null, "error": null,
 "pasos": ["Agrupa los productos según cómo se venden", "Prueba modelos",
           "Los compara con repetir la semana pasada en las últimas 4 semanas", "Calcula las cantidades"]}
```

- `estado`: `en_cola`, `aprendiendo`, `listo` o `fallo` (RF-020). Los pasos son una descripción,
  sin avance (RF-020).
- Una activa de otro proceso del servidor, o con más de 10 minutos, pasa a `fallo` al consultarla,
  con su `error` (D10).
- `409 {"error": "sin_corrida"}`: todavía no hay ninguna.

### `POST /api/corrida/reintentar`

- `202 {"corrida"}`, solo si la última corrida falló (RF-021).
- `409 {"error": "corrida_activa"}`, `409 {"error": "nada_que_reintentar"}` (la última terminó
  bien) o `409 {"error": "sin_corrida"}`.

---

## ¿Me sirve? (franja «La sugerencia está lista», «Ver cómo decide»)

### `GET /api/diagnostico`

- **Con 90 días o más** (RF-022):
  ```json
  {"franja": "motor", "dias_historia": 90, "semanas_faltantes": 0,
   "diagnostico": {"mejora": 0.201, "wape_agente": 0.491, "wape_dueno": 0.614,
                   "calibracion": ["2024-05-01", "2024-05-28"], "evaluacion": ["2024-05-29", "2024-06-25"],
                   "por_tipo": [{"tipo": "pareja", "series": 20, "modelo": "...", "wape_agente": 0.2, "wape_dueno": 0.3}],
                   "etiqueta": "medido"},
   "conteo": {"motor": 32, "método del dueño": 0, "historia insuficiente": 0, "sin sugerencia": 1},
   "costos": {"escenario": "...", "texto": "valor típico de tu rubro", "etiqueta": "supuesto"},
   "supuestos": ["..."], "avisos": ["..."]}
  ```

  Las cifras de la tienda de la demo (mejora, WAPE y fechas) están medidas; las de `por_tipo` son
  ilustrativas.
- **Con 14 a 89 días**: `"franja": "metodo del dueno"`, `"diagnostico": null` y
  `"semanas_faltantes"` con su valor.
- Siempre trae también `manana` (la fecha sugerida), `corrida` (su `id`) y `etiquetas`. Las cifras
  son las del motor, sin cambiarlas, desde la última corrida `listo`; `costos.escenario` es el
  escenario con que corrió.
- **`409 {"error": "sin_diagnostico"}`**: todavía no hay una corrida lista.

---

## Producción (pantalla «Producción para mañana»)

### `GET /api/produccion`

La última producción de la empresa.

```json
{"fecha": "2024-06-26", "estado": "pendiente", "aviso_dia_incompleto": false,
 "vende_en_unidades": false,
 "locales": [{"local": {"id": 1, "nombre": "768"},
   "filas": [{"id": 51, "tipo": "un_dia", "producto": {"id": 3, "nombre": "280"}, "categoria": "12",
              "columnas": {"Producto": "280", "Categoría": "12", "Por encargo": null, "Problema de datos": null,
                           "Origen de la sugerencia": "motor", "Cantidad sugerida (estimado)": 4.3,
                           "Lo que haría el dueño (medido)": 4.0, "Explicación": "...", "Decisión": null},
              "propuesta": {"valor": 4.3, "etiqueta": "estimado"},
              "aprobada": null, "motivo": null, "aprobada_por": null, "aprobada_en": null,
              "necesita_numero": false, "cambiada": false,
              "lineas_descartadas": 0, "dias_descartados": 0,
              "pestana": null}]}],
 "pestanas": {"todos": 33, "revisar": 0, "por_encargo": 1, "varios_dias": 0},
 "supuestos": ["..."], "etiquetas": {"sugerida": "estimado", "dueno": "medido", "costos": "supuesto"}}
```

- **`pestana`** de cada fila (RF-025):
  - `revisar`: tiene «Problema de datos» o líneas descartadas;
  - `por_encargo`;
  - `varios_dias`;
  - `null`: ninguna de las anteriores; solo aparece en «Todos».

  `pestanas.todos` cuenta todas las filas.
- **Filas `varios_dias`**: traen `"columnas": null`, `"texto": "Dura varios días; por ahora Justo
  solo sugiere productos de un día."` y `"vendido_semana_pasada": {"valor", "etiqueta":
  "medido"}` (RF-026).
- **`409 {"error": "sin_produccion"}`**: todavía no hay una corrida lista.
- **Campos de cada fila de un día** (decididos al implementar la Historia E):
  - `etiqueta_sugerida`: `estimado` si el origen es el motor, `medido` en los demás (spec 002,
    RN-008); `propuesta.etiqueta` es la misma, y `redondeo` dice `"a la unidad"` cuando la
    empresa vende en unidades (el redondeo es `supuesto`, RN-003).
  - `cantidad`: lo que escribió la persona y todavía no aprueba (un cambio, o un número en una
    fila sin propuesta); `null` si no escribió nada. Al aprobar, pasa a `aprobada`.
  - `aprobada`: `{"valor", "etiqueta": "medido"}` solo si la fila está aprobada; `aprobada_por`
    es el nombre de quien aprobó.
  - `cambiada`: la cantidad elegida es distinta de la propuesta.
- **La respuesta trae también** `id`, `avisos` (el de día incompleto y los del motor),
  `faltan_numeros` (los `id` de las filas que necesitan un número), `costos` y
  `texto_etiquetas`.

### `GET /api/productos/{id}/serie?local={local_id}`

Detalle de un producto en un local (RF-027). Con un solo local, `local` se puede omitir.

```json
{"producto": "280", "local": "768", "fechas": [...], "venta": [...], "agente": [...], "dueno": [...],
 "etiquetas": {"venta": "medido", "agente": "estimado", "dueno": "estimado"},
 "costos": {"escenario": "...", "etiqueta": "supuesto"}, "con_pronosticos": true}
```

Sin motor completo o con varios días: `"con_pronosticos": false`, solo las fechas y la venta de las
últimas 8 semanas, hasta la última fecha de la historia. Un día sin línea dentro de la historia
es 0 y se declara en `supuestos`; antes de la historia, `null`. Con varios locales, `local` es
obligatorio (`400`). `404 no_existe` si el producto nunca se vendió en ese local.

### `PATCH /api/produccion/filas/{id}`

Cambia la cantidad de una fila (RF-028).

- **Cuerpo**: `{"cantidad": 6, "motivo": "evento"}`. Guarda la cantidad sin aprobar;
  `"cantidad": null` borra lo escrito. Volver a la propuesta no es un cambio y no pide motivo.
- **`200`**: la fila, con las mismas claves de `GET /api/produccion` y sus `etiquetas` (sin el
  prefijo `locales[].filas[].`).
- **`400`**:
  - la cantidad es negativa;
  - tiene decimales en una empresa que vende en unidades, o más de 1 decimal en una que no;
  - falta el motivo cuando cambia una propuesta.
- **`409 {"error": "fila_aprobada"}`**: la fila ya está aprobada; hay que reabrir el día.
- **`409 {"error": "fila_varios_dias"}`**: los productos de varios días no llevan cantidad ni
  aprobación (RF-026). **`409 {"error": "dia_cerrado"}`**: el día ya se cerró.

### `POST /api/produccion/filas/{id}/aprobar`

Aprueba un producto (RF-029).

- **Cuerpo**: `{"cantidad": 6, "motivo": "evento"}` es opcional. Sin cantidad se aprueba lo que
  la persona escribió antes o, si no escribió nada, la propuesta.
- Si era la última fila pendiente, la producción pasa a `aprobada` (RF-030).
- **`200`**: la fila, con las mismas claves de `GET /api/produccion` y sus `etiquetas` (sin el
  prefijo `locales[].filas[].`).
- **`409 {"error": "necesita_numero"}`**: la fila no tiene propuesta y no se mandó una cantidad.

### `POST /api/produccion/aprobar`

Aprueba todo el día (RF-029, RF-030).

- **`200`**: la producción, con estado `aprobada`.
- **`409 {"error": "faltan_numeros", "filas": [51, 77]}`**: no se aprueba nada.
- Con la producción ya aprobada responde `200` sin cambiar nada; `409 dia_cerrado` si se cerró.

### `POST /api/produccion/reabrir`

- **`200`**: la producción vuelve a `pendiente` y sus filas quedan sin aprobar. Lo que la persona
  escribió (cambios con su motivo y números en filas sin propuesta) se conserva.
- **`409 {"error": "dia_cerrado"}`**.

### `GET /api/produccion/planilla.csv`

Solo las filas aprobadas, en el formato de D15 (RF-031), con el nombre
`produccion_<AAAA-MM-DD>.csv`. «Motivo del cambio» va con su nombre («Evento») y «Aprobada a las»
como `AAAA-MM-DD HH:MM`, hora de Chile.

---

## Cerrar el día (pantalla «Cierre del día», 2 pasos)

El día que se cierra lo decide el servidor (RF-032): `GET /api/panel` lo da en `paso:
"cerrar_dia"`. Es el de la última producción aprobada o, para volver a cerrar (RF-040), el último
día cerrado; `ultimo_cierre` del panel trae `{"id", "fecha", "no_abrio",
"se_puede_volver_a_cerrar"}`. Todas las rutas del cierre responden `409 corrida_activa` mientras
hay una corrida en curso, `409 nada_que_cerrar` si no hay día que cerrar («primero aprueba…») y
`409 siguiente_aprobado` si el día siguiente ya tiene un producto aprobado.

### `POST /api/cierre/archivo` (multipart: `archivo`)

- **`201`**:
  ```json
  {"id": 9, "fecha": "2024-06-26", "asignacion": {...}, "faltan_columnas": false,
   "lineas_del_dia": 33, "otras_fechas": {"lineas": 0, "fechas": []},
   "problemas": [...], "productos_nuevos": ["901"]}
  ```
- Usa la asignación del archivo aprobado si el archivo del día trae esas columnas; entonces revisa
  al tiro y borra el original. También trae `resumen` y `etiquetas`.
- **`faltan_columnas: true`**: responde `{"id", "fecha", "faltan_columnas", "mensaje", "columnas",
  "asignacion"}` (una asignación propuesta por nombre, sin IA y sin las columnas que parecen datos
  de personas) y guarda el original; hay que mandar
  `{"asignacion": {...}}` a `POST /api/cierre/archivo/{id}/asignacion`, que responde lo mismo que
  este `201` (RF-033).
- **`409 {"error": "sin_lineas_del_dia", "fechas": ["2024-06-27"]}`**: RF-034. No se guarda nada.
- **`409 {"error": "archivo_rechazado", "mensaje", ...}`**: los locales no calzan, faltan columnas
  obligatorias o ninguna línea del día se puede usar.
- `problemas` no incluye las líneas de otra fecha: van en `otras_fechas`.
- Un archivo del cierre subido antes y que ningún cierre usa queda `reemplazado`.

### `POST /api/cierre/deducir`

Lo que deduce la app, sin guardar (RF-035 a RF-037).

- **Cuerpo**:
  ```json
  {"archivo": 9, "no_abrio": false, "produjo_lo_aprobado": true,
   "correcciones": [{"local": 1, "producto": 3, "producido": 5, "vendido": 4}]}
  ```
  - `correcciones` trae, por local y producto, solo lo que la persona escribió o corrigió; cada
    una puede traer `producido`, `vendido` o los dos. Un producto nuevo del archivo, que todavía
    no tiene `id`, va por su nombre (`"producto": "901"`).
  - Lo producido de los productos de varios días va en `correcciones` y es opcional; sin él, esa
    fila no tiene `estado`.
  - Con `"no_abrio": true` no se pide nada más: `archivo`, `produjo_lo_aprobado` y
    `correcciones` se ignoran.
  - `400` si falta el archivo o la respuesta, o si una corrección no es de un local y producto
    de ese día; `404 no_existe` si el archivo no existe o es de otra empresa (RF-047);
    `409 archivo_no_sirve` si el archivo no es el del día que se cierra.
- **`200`**:
  ```json
  {"fecha": "2024-06-26",
   "productos": [{"producto": {"id": 3, "nombre": "280"}, "local": {"id": 1, "nombre": "768"}, "tipo": "un_dia",
                  "sugerida": 4.3, "aprobada": 5.0, "producido": 5.0, "vendido": 4.1,
                  "producido_corregido": false, "nuevo": false, "categoria": "12",
                  "vendido": {"valor": 4.1, "etiqueta": "medido"},
                  "vendido_origen": "archivo", "sobro": 0.9, "estado": "sobro", "acerto": "sugerencia"}],
   "otra_vez": false, "no_abrio": false, "productos_nuevos": [],
   "etiquetas": {"vendido": "medido", "producido": "medido", "sobro": "medido", "se_agoto": "estimado",
                 "umbral_quedo_bien": "supuesto"},
   "avisos": ["1 producto no tuvo líneas en el archivo: se tomó como venta 0 (supuesto)."]}
  ```

### `POST /api/cierre`

Guarda el cierre (RF-039 a RF-041).

- **Cuerpo**: el mismo de `deducir`, más `"dia_raro": "clima_extremo" | null`.
- **`201`**: `{"cierre": {"id", "fecha", "no_abrio", "produjo_lo_aprobado", "dia_raro", "guardado"},
  "corrida": {...}, "productos_nuevos": [...], "avisos": [...]}`. Se guarda y se lanza la corrida
  del día siguiente.
- Con «no abrió», las ventas del día quedan en 0 con origen `no_abrio`; un producto sin líneas,
  en 0 con origen `cero_cierre`.
- **`409`**:
  - `{"error": "corrida_activa"}`;
  - `{"error": "siguiente_aprobado"}`: ya hay un producto del día siguiente aprobado (RF-040).

---

## Cómo resultó (pantalla «Así resultó el día» y «Resultados»)

### `GET /api/resultados`

El último día cerrado (RF-042 a RF-044, RN-009, RN-010). Solo lee lo que guardó el cierre: no
vuelve a calcular nada.

```json
{"fecha": "2024-06-26", "no_abrio": false, "produjo_lo_aprobado": true, "dia_raro": null,
 "resumen": {"quedaron_bien": 1, "sobraron": 20, "se_agotaron": 7, "no_se_produjo": 1,
             "revisar_datos": 4, "sin_estado": 0, "total_sobro": 7.9},
 "destacados": {"mas_sobraron": [...hasta 3 filas...], "se_agotaron": [...]},
 "productos": [{...la fila de deducir..., "cambiada": true, "motivo": "evento", "acerto": "cambio"}],
 "aviso_motor": "Lo producido y lo agotado se guardan, pero el motor todavía no los usa: sin la hora del agotado no se sabe cuánto faltó.",
 "etiquetas": {...}}
```

- **`productos`**: las filas de `deducir`, en el mismo orden (las de la producción en su orden y,
  después, las que solo venían en el archivo), con dos campos más:
  - `cambiada`: la persona aprobó otra cantidad que la propuesta, comparadas como en RN-008;
  - `motivo`: el del cambio (RF-028), solo si `cambiada`.

  `acerto` viene donde hubo cambio y el estado es «se agotó», «quedó bien» o «sobró» (RN-010).
  `nuevo` es un producto que no estaba en la producción y sigue en propuesta, como en
  `GET /api/productos`.
- **`resumen`**: cuántas filas hay en cada estado (RN-009). `sin_estado` cuenta las filas sin lo
  producido (varios días sin escribirlo, o un producto nuevo). `total_sobro` suma los `sobro` ya
  redondeados; «revisar datos» no suma. Si el local no abrió, todas las cuentas son 0 y
  `no_abrio` es `true`.
- **`destacados`** (RF-043), con la misma fila que `productos`:
  - `mas_sobraron`: las 3 filas que más sobraron, en cantidad, y a igual cantidad por nombre del
    producto como texto («116» antes que «44») y después por local; una fila que sobró 0 no entra;
  - `se_agotaron`: todas las agotadas, por nombre.
- **`409 {"error": "sin_cierre"}`**: todavía no hay un día cerrado.

---

## Mis datos (pantalla «Datos de venta»)

### `GET /api/ventas/historia.csv`

La historia de ventas de la empresa en el formato de D15: `fecha;local;producto;categoria;cantidad;origen` (RF-045),
con el nombre `historia_ventas.csv`.

- Una línea por venta guardada (ya sumada por día), con las de los cierres; ordenadas por fecha,
  local y producto.
- `fecha` en `AAAA-MM-DD`. `cantidad` con todos sus decimales y coma decimal, sin redondear
  («1,3599999999999999»): el archivo se puede volver a subir como historia y da las mismas
  ventas. `origen`: `archivo`, `cierre`, `cero_cierre` o `no_abrio` (data-model, Venta).

### `GET /api/ventas/archivos`

Los archivos subidos con su fecha, tipo, veredicto y resumen.

---

## Etiquetas

Las etiquetas de cada cifra, por ruta (RN-011). Las fechas y los textos no llevan etiqueta, ni
los números que no son cifras: los `id`, `orden`, `fila` (el número de fila del archivo) y los
días de la semana de un local.

| Ruta | Campos | Etiqueta |
|---|---|---|
| `GET /api/panel` | `requisitos.dias_minimos`, `requisitos.dias_motor` | supuesto |
| `POST .../revision`, `GET /api/ventas/archivos/{id}` | `resumen.*` (días, semanas, productos, locales, días sin venta, líneas), `problemas[].lineas` | medido |
| | días sin venta tomados como venta 0 (`observaciones`) | supuesto |
| `GET /api/productos` | `venta_media`, `conteo.*` | medido |
| `GET /api/diagnostico` | `dias_historia`, `semanas_faltantes`, `diagnostico.*` (mejora, WAPE, `por_tipo`), `conteo.*` | medido |
| | `costos` | supuesto |
| `POST /api/ventas/archivos/{id}/vista` | `filas[].cantidad` | medido |
| `GET /api/produccion`, `PATCH`/aprobar una fila | `columnas["Cantidad sugerida (estimado)"]` | estimado (origen motor) o medido (los demás, spec 002 RN-008): la de `etiqueta_sugerida` de su fila |
| | `columnas["Lo que haría el dueño (medido)"]`, `vendido_semana_pasada`, `lineas_descartadas`, `dias_descartados`, `pestanas.*` | medido |
| | `propuesta` | la de la sugerida de esa fila; el redondeo, supuesto |
| | `aprobada` | medido (lo decide la persona) |
| `GET /api/productos/{id}/serie` | `venta` | medido |
| | `agente`, `dueno` | estimado |
| `POST /api/cierre/archivo` | `lineas_del_dia`, `otras_fechas.lineas`, `problemas[].lineas` | medido |
| `POST /api/cierre/deducir`, `GET /api/resultados` | `vendido` | medido; con origen `sin_lineas`, supuesto |
| | `producido`, `sobro`, `aprobada`, `resumen.*` | medido |
| | `destacados.*` | las mismas de `productos[]` |
| | `sugerida` | como en la producción |
| | `estado = se_agoto` | estimado |
| | `acerto` | medido si no se agotó; estimado si se agotó |
| | el 10 % de «quedó bien» | supuesto |

`etiquetas` de cada respuesta repite esta tabla con los campos que esa respuesta trae.
