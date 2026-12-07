---

description: "Tareas de la API web"
---

# Tasks: API web

**Input**: `specs/004-api-web/` (plan.md, spec.md, research.md, data-model.md, contracts/api.md,
quickstart.md)

**Prerequisites**:
- La spec 003 implementada.
- `salida/ejemplo/tienda_demo.csv` y `salida/ejemplo/dia_2024-06-26.csv`, que se generan con
  `python preparar_ejemplo.py`.

**Tests**: sí, porque la spec los pide:
- el recorrido de la demo (SC-001);
- la igualdad con el motor (SC-002);
- los archivos chilenos (SC-003);
- la privacidad (SC-004, SC-005);
- el tiempo de aprender (SC-006);
- que las 76 de antes sigan pasando (SC-007).

Las pruebas usan datos reales; los archivos con formato chileno se generan en la prueba (D16).

**Organization**: una fase por historia de la spec, en orden de prioridad:

| Historia | Prioridad | Qué cubre |
|---|---|---|
| A | P1 | Cuenta y empresa |
| B | P1 | Subir ventas y revisarlas |
| C | P1 | Productos y aprender |
| D | P1 | ¿Me sirve? |
| E | P1 | Producción y aprobación |
| F | P1 | Cerrar el día |
| G | P2 | Cómo resultó |
| H | P2 | Mis datos |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: la tarea va en otro archivo y no depende de una tarea pendiente de su fase, así que se
  puede hacer en paralelo.
- **[Story]**: A a H.

## Reglas para quien implemente (valen para todas las tareas)

- **No se modifica**: `produccion/` y `notebook/` no cambian. El motor se importa; nunca se copia
  ni se reescribe.
- **Dependencias**: solo se agregan las dos de D2, con versión fija.
- **Módulos puros**: `ventas/lectura.py`, `ventas/columnas.py`, `ventas/revision.py` y
  `jornadas/reglas.py` no importan Django.
- **Fechas**: nunca se usa `pd.to_datetime` sin un formato explícito (D5).
- **Privacidad**:
  - cada vista obtiene la empresa desde `request.user` y filtra todo por ella;
  - ningún `id` de la URL se busca sin ese filtro (RF-047).
- **Mensajes y etiquetas**:
  - cada mensaje para la persona va en español, listo para mostrar;
  - cada cifra lleva su etiqueta (RN-011).
- **Redondeo**: se redondea con `Decimal` y `ROUND_HALF_UP`, nunca con `round` (D12).
- **Pruebas con el motor**: dentro de un `TestCase`, `on_commit` no corre solo; se usa
  `captureOnCommitCallbacks(execute=True)`. La prueba con el hilo real usa `TransactionTestCase`
  (D10).
- **Cantidades**: se guardan como número de punto flotante, sin redondear (RF-011). Al escribirlas
  en un CSV se convierten a `float` para que `exportar.celda` les ponga coma decimal.
- **Si una prueba de igualdad falla** (T036 o T043), se detiene todo hasta encontrar la diferencia. No se
  ajustan tolerancias.

---

## Phase 1: Setup

**Purpose**: el esqueleto del backend, sin romper lo que existe.

- [x] T001 Correr `python -m unittest` en la raíz y anotar aquí cuántas pruebas pasan (se esperan
  76).
  - **Resultado (2026-12-07)**: 76 pruebas, todas OK, en 747 s.
- [x] T002 Agregar `django==6.1.4` y `djangorestframework==3.18.3` a `requirements.txt` e
  instalarlas en `.venv` (D2).
- [x] T003 Agregar a `.gitignore`: `backend/db.sqlite3`, `backend/db.sqlite3-*` y `backend/media/`
  (`.env` ya está, en cualquier carpeta) (RN-013).
- [x] T004 Crear `backend/manage.py` y el proyecto `backend/justo/`:
  - `manage.py`:
    - agrega la raíz del repositorio a `sys.path`, para importar `produccion`;
    - `backend/` no lleva `__init__.py`.
  - `settings.py`:
    - lee `backend/.env` con un lector de unas líneas (`CLAVE=valor`, sin dependencias):
      `DJANGO_SECRET_KEY` es obligatoria; si falta, se detiene con un mensaje claro;
      `DJANGO_DEBUG` toma `1` o `0`;
    - `TIME_ZONE = "America/Santiago"`, `USE_TZ = True`, `LANGUAGE_CODE = "es-cl"`;
    - SQLite en `backend/db.sqlite3` con `OPTIONS = {"init_command": "PRAGMA
      journal_mode=WAL;", "transaction_mode": "IMMEDIATE"}` (D11);
    - `MEDIA_ROOT = backend/media`;
    - `AUTH_USER_MODEL = "cuentas.Usuario"`, que entra con el modelo en T006 (antes de la primera
      migración, D4), porque `check` falla si apunta a un modelo que no existe;
    - los 3 validadores de contraseña de RF-002;
    - DRF: `SessionAuthentication` y `IsAuthenticated` por defecto, solo JSON;
    - `JUSTO_MOTOR_EN_HILO = True`.
  - `urls.py`: incluye las rutas de cada app bajo `/api/`.
  - `backend/.env.example`: claves sin valores reales.
- [x] T005 Crear las apps vacías `cuentas`, `empresas`, `ventas` y `jornadas` en `backend/`, cada
  una con `tests/__init__.py`, y registrarlas. Comprobar:
  - `python manage.py check` no da errores;
  - `python -m unittest` en la raíz sigue en 76.
  - **Resultado**: `check` sin errores; la búsqueda de la raíz encuentra 76 pruebas, todas de
    `tests/`.

---

## Phase 2: Foundational — modelos, convenciones de la API y la empresa de la sesión

**Purpose**: lo que todas las historias necesitan. El usuario propio va antes de la primera
migración (D4).

- [x] T006 `cuentas/models.py`:
  - `Usuario(AbstractBaseUser, PermissionsMixin)` con `correo` único (en minúsculas y sin espacios
    al borde), `nombre` y `creado`;
  - su `UsuarioManager` con `create_user` y `create_superuser`;
  - `USERNAME_FIELD = "correo"` (data-model).
- [x] T007 `empresas/models.py`:
  - `Empresa` con rubro, modo y `vende_en_unidades`, y la propiedad `escenario` según RN-004;
  - `Local` con `dias` (JSON), `abre` y `cierra`;
  - las validaciones de data-model.
- [x] T008 [P] `ventas/models.py`: `ArchivoVentas`, `LineaProblema`, `Producto` y `Venta`, con sus
  campos y restricciones (data-model): `Venta` única por local, producto y fecha; `Producto` único
  por empresa y nombre.
- [x] T009 [P] `jornadas/models.py` (las FK a `ventas` y `empresas` van como texto, por ejemplo
  `"ventas.Producto"`, para no depender del orden):
  - `Corrida`, con la `UniqueConstraint` condicional de una corrida activa por empresa y el campo
    `proceso` (D10);
  - `Produccion` (única por empresa y fecha), `FilaProduccion`, `Cierre` y `FilaCierre`;
  - todos con borrado en cascada desde la empresa.
- [x] T010 Crear las migraciones iniciales (`makemigrations`) y comprobar que `migrate` corre en
  una base vacía.
- [x] T011 `justo/api.py` (convenciones del contrato), usado por todas las vistas:
  - la vista `GET /api/csrf`;
  - un manejador de excepciones de DRF que da `{"error", "mensaje"}` o `{"error":
    "datos_invalidos", "campos"}`, y `403 {"error": "sin_sesion"}`;
  - `empresa_de(request)`, que da la empresa de la sesión o un `409 {"error": "sin_empresa"}`;
  - `buscar(modelo, empresa, id)`, que da `404 {"error": "no_existe"}` si el objeto no es de esa
    empresa (RF-047);
  - `cifra(valor, etiqueta)`.
  - **Además**: un CSRF que falla da `403 {"error": "csrf"}` con su mensaje, y una ruta que no
    existe da el `404 no_existe` del contrato en JSON.
- [x] T012 [P] Pruebas de `justo/api.py` en `backend/cuentas/tests/test_api.py`, llamando a
  las funciones directamente (todavía no hay rutas privadas):
  - `buscar` con un objeto de otra empresa da el mismo 404 que con un `id` que no existe;
  - `empresa_de` sin empresa da `409 sin_empresa`;
  - el manejador de excepciones da la forma del contrato.

**Checkpoint**: `migrate` corre; `python manage.py test` pasa; las 76 de la raíz siguen.

- **Resultado (2026-12-07)**: `migrate` corre en una base vacía y la deja en WAL; 17 pruebas OK
  en 9 s. Comprobado a mano: un local repetido con otras mayúsculas y espacios, un local que
  cierra antes de abrir y una segunda corrida activa chocan con la base; borrar la cuenta borra
  todo en cascada. `FilaCierre` lleva además `tipo` (data-model).

---

## Phase 3: Historia A — Crear mi cuenta y mi empresa (P1) 🎯 inicio de la demo

**Goal**: registrarse, entrar, salir y definir la empresa con sus locales (RF-001 a RF-007).

**Independent Test**: registrarse, crear la empresa, cerrar sesión, volver a entrar y llegar al
panel.

- [x] T013 [A] `cuentas/views.py`, `cuentas/serializers.py` y `cuentas/urls.py`:
  - **Registro** (RF-001, RF-002): normaliza el correo, valida la contraseña con los validadores
    de Django e inicia la sesión. Si el correo existe, da `409 correo_existe`.
  - **Sesión**:
    - `POST /api/cuenta/sesion` responde con `siguiente` (RF-003);
    - `DELETE /api/cuenta/sesion`.
  - **`GET /api/cuenta`**.
- [x] T014 [A] `empresas/views.py`, `serializers.py` y `urls.py`:
  - **`GET /api/opciones`**: las listas de rubros, modos y motivos.
  - **`GET /api/empresa` y `PUT /api/empresa`**, que crea o actualiza la empresa con sus locales
    (RF-004). Los locales con `id` se actualizan, los sin `id` se crean y los que no vienen se
    borran. Si cambian los locales y hay un archivo aprobado, ese archivo se descarta con sus
    ventas, sus líneas y sus productos, y la respuesta trae `archivo_descartado` (RF-005).
    - al menos un local;
    - nombres de local únicos sin distinguir mayúsculas;
    - al menos un día de atención;
    - `abre` < `cierra`;
    - `409 empresa_bloqueada` si hay productos confirmados (RF-005);
    - sin empresa, `GET` da `409 sin_empresa`;
    - devuelve `costos` con el escenario del rubro, «valor típico de tu rubro» y `supuesto`
      (RF-023).
- [x] T015 [A] `empresas/panel.py`:
  - `GET /api/panel` con `paso`, `disponible` y `requisitos` (RF-006, RF-007), según el estado
    de la empresa, sus archivos, su corrida y su última producción;
  - el aviso de día incompleto de RN-001 (si la última fecha es hoy en hora de Chile y todavía no
    llega la hora de cierre de algún local), calculado al leer, sin guardarlo;
  - la etiqueta `supuesto` de `dias_minimos` y `dias_motor`.

  En esta fase solo existe el paso `subir_ventas`; los demás se agregan en sus historias.
- [x] T016 [P] [A] Pruebas en `backend/cuentas/tests/test_cuenta.py`:
  - registro, con el correo en mayúsculas y con espacios;
  - correo repetido;
  - contraseñas que no cumplen (corta, solo números, común);
  - iniciar y cerrar sesión, y `siguiente` en los dos casos;
  - después de cerrar sesión, nada privado responde.
- [x] T017 [P] [A] Pruebas en `backend/empresas/tests/test_empresa.py`:
  - crear y editar la empresa;
  - locales repetidos;
  - horas al revés;
  - `escenario` de cada uno de los 5 rubros (RN-004);
  - `409 empresa_bloqueada` con productos confirmados, y descartar el archivo aprobado al cambiar
    los locales;
  - el panel de una empresa recién creada (`subir_ventas`);
  - el aviso de día incompleto, con un reloj fijo.

**Checkpoint**: la Historia A funciona sola.

- **Resultado (2026-12-07)**: 44 pruebas OK en 0,3 s.
- **Decisiones al implementar**:
  - El registro y el inicio de sesión también piden CSRF (`SesionConCsrf` en `justo/api.py`).
    DRF solo lo pide con sesión, y sin esto otra página podría iniciar sesión con una cuenta
    ajena.
  - El aviso de día incompleto mira solo los locales que atienden ese día de la semana: un local
    que no abre ese día no puede dejarlo incompleto.
  - Cambiar solo días u horas de un local no descarta el archivo aprobado; sí lo descartan
    agregar, borrar o renombrar un local (RF-005). La lógica vive en `ventas/historia.py`, que
    también usará el reemplazo de la Historia B.
  - En `manage.py test` las contraseñas usan un hash rápido; fuera de las pruebas, PBKDF2.

---

## Phase 4: Historia B — Subir mis ventas y saber si sirven (P1)

**Goal**: leer el archivo tal como sale de la caja, proponer columnas, revisarlo y dar el
veredicto (RF-008 a RF-016, RF-048, RN-005, RN-006).

**Independent Test**: subir `tienda_demo.csv`, confirmar la propuesta y recibir «aprobado» con 90
días, 33 productos y 1 local.

- [x] T018 [P] [B] `ventas/lectura.py` (puro, D5):
  - `leer(contenido: bytes, nombre: str)` devuelve una tabla de texto con su número de fila y el
    separador usado, o un error con `codigo`, `mensaje` y `que_hacer`:
    - `no_se_lee`;
    - `formato_xls`;
    - `muy_grande` (más de 50 MB).
  - CSV: UTF-8 con o sin BOM, y si falla, Latin-1. El separador es el que más aparece entre «;» y
    «,» en la primera línea.
  - `.xlsx`: la primera hoja, con `openpyxl`.
  - `leer_fecha(valor)`: acepta `dd-mm-aaaa`, `dd/mm/aaaa`, `aaaa-mm-dd`, con o sin hora, y fechas
    de Excel. Si no la entiende, devuelve `None`.
  - `leer_cantidad(valor, separador)` sigue RF-011.
- [x] T019 [P] [B] `ventas/columnas.py` (puro, D6): `proponer(columnas)`, con las raíces de D6, una
  columna por dato y sin proponer `monto`, `total` ni `precio` como cantidad.
- [x] T020 [B] `ventas/revision.py` (puro, D7). `revisar(tabla, asignacion, locales_empresa, hoy,
  modo)` devuelve las ventas sumadas, las líneas con problemas, el resumen, los motivos, las
  observaciones y el veredicto:
  - **Modo `historia`**: aplica RF-012 a RF-015 y RN-006, en el orden de D7.
  - **Modo `cierre`**: recibe además la fecha del día; usa solo sus líneas, informa las demás como
    `otra_fecha` y no aplica los umbrales de días (RF-034).
  - **Días**: se cuentan de la primera a la última fecha usada (RF-014).
  - **Ventas agrupadas**: «más de la mitad sin venta» se calcula sobre los días de la empresa
    entera.
  - **Mensajes**: cada motivo y cada problema traen su texto. El de «menos de 90 días» dice
    cuántas semanas faltan, redondeado hacia arriba como en la spec 003.
- [x] T021 [P] [B] Pruebas de `lectura` y `columnas` en `backend/ventas/tests/test_lectura.py`.
  - **Las 8 variantes del mismo archivo**, generadas desde `tienda_demo.csv`, dan la misma tabla
    leída (SC-003):
    - CSV «,» UTF-8;
    - «;» con coma decimal en Latin-1;
    - con BOM;
    - fechas `dd-mm-aaaa`;
    - fechas `dd/mm/aaaa`;
    - fechas con hora;
    - `.xlsx` con fechas de Excel;
    - `.xlsx` con fechas como texto.
  - **Fechas**: «03-04-2024» es 3 de abril; «25-06-24» y «31-02-2024» no se leen.
  - **Cantidades**: «1.500,5» es 1500,5 con «;».
  - **Archivos que no se leen**: un `.xls`, un archivo dañado y uno de más de 50 MB (simulado con
    el tamaño, sin crear 50 MB).
  - **Propuesta de columnas**: para los encabezados de la demo y para `fecha_venta`,
    `descripcion`, `unidades` y `sucursal`.
- [x] T022 [P] [B] Pruebas de `revision` en `backend/ventas/tests/test_revision.py`, con tablas
  pequeñas armadas a mano:
  - **Cada problema de RF-013**, con su conteo, su ejemplo y su número de fila.
  - **Repetidas**: dos líneas iguales con una columna sin asignar distinta no cuentan como
    repetidas.
  - **Suma de boletas**.
  - **Los veredictos**:
    - 10 días;
    - 60 días (faltan 5 semanas);
    - agrupado por mes;
    - sin columna de cantidad;
    - los 3 casos de locales de RN-006;
    - sin problemas.
  - **Modo cierre**: con una línea de otra fecha, y sin ninguna línea del día.
- [x] T023 [B] Vistas de `ventas` para el archivo de historia (contracts/api.md, «Archivo de
  historia»):
  - **`POST /api/ventas/archivos`**:
    - guarda el original con un nombre aleatorio, y solo la extensión del nombre (D8, RF-048);
    - marca `reemplazado` el anterior sin confirmar y borra sus ventas, sus líneas y su original
      (RF-016);
    - da `409 productos_confirmados` si ya no se puede reemplazar.
  - **`POST /api/ventas/archivos/{id}/vista`**: las 10 primeras filas leídas con esa asignación.
  - **`POST /api/ventas/archivos/{id}/revision`** (`409 original_vencido` si el original ya no
    está):
    - aprobado: guarda `Venta`, `LineaProblema` y `Producto`, con `primera_fecha` y la categoría
      de la primera línea, y fija `empresa.vende_en_unidades` (D12);
    - rechazado: guarda solo el resumen (RF-048);
    - borra el original en los dos casos y deja en `columnas` solo los encabezados asignados.
  - **`GET /api/ventas/archivos/{id}`** y **`GET /api/ventas/archivos`**.
  - **`GET .../problemas/{codigo}.csv`**: con la codificación de D15, `fila` más las columnas
    asignadas; da 404 si el archivo fue rechazado.
  - **`GET /api/ventas/plantilla.csv`**.
- [x] T024 [B] Borrado de originales abandonados (D8):
  - la función `borrar_originales_vencidos(empresa=None)` borra los originales de más de 24
    horas;
  - borra los de todas las empresas;
  - un middleware en `ventas/middleware.py` la llama como máximo una vez por hora, guardando en
    memoria la hora de la última limpieza (SC-005);
  - el comando `python manage.py borrar_originales` la corre para todas las empresas.
- [x] T025 [B] Agregar al panel los pasos `confirmar_columnas` y `revisar_productos` (T015).
- [x] T026 [B] Etiquetas de la revisión: `resumen.*` y `problemas[].lineas` como `medido`, y las
  observaciones de días sin venta como `supuesto` (contrato, «Etiquetas»).
- [x] T027 [P] [B] Pruebas de las vistas en `backend/ventas/tests/test_archivos.py`:
  - **La demo de punta a punta**: subir `tienda_demo.csv`, ver la vista y revisar. El resultado es
    «aprobado», del 2024-03-28 al 2024-06-25, 90 días, 33 productos y 1 local; quedan 2.970
    ventas y el original ya no está en disco.
  - **Rechazado**: no deja ventas ni descarga de líneas.
  - **Reemplazo**: subir otro archivo reemplaza al anterior.
  - **Original vencido**: uno de más de 24 horas se borra, con el reloj simulado.
  - **Problemas**: la descarga trae el número de fila y solo las columnas asignadas.
  - **Datos guardados**: no queda el nombre del archivo ni los encabezados no asignados.
  - **Plantilla**: `plantilla.csv` trae las 5 columnas.
  - **Limpieza**: el middleware no limpia dos veces en la misma hora.
  - **Datos de personas**: el aviso viene en la respuesta de la subida.

**Checkpoint**: las Historias A y B funcionan; la demo llega a «aprobado».

- **Resultado (2026-12-07)**: 115 pruebas OK en 5 s. La demo: «aprobado», del 2024-03-28 al
  2024-06-25, 90 días, 12 semanas, 33 productos, 1 local, 2.970 ventas; el original se borra.
  Probado también con el servidor real y `curl` (cookies y CSRF de verdad): registro, empresa,
  subida, revisión y panel en `revisar_productos`.
- **Decisiones al implementar**:
  - Con «;», el punto solo vale como separador de miles en grupos de 3 dígitos («1.500,5»);
    «12.5» es «cantidad que no es un número» en vez de leerse como 125 (principio IV).
  - Excel guarda 15 dígitos significativos: el CSV de la demo trae `1.3599999999999999` y el
    `.xlsx` lo devuelve como `1.36`. En las dos variantes de Excel de SC-003 la cantidad se
    compara con esa precisión; el resto, y los 6 CSV, son exactos.
  - «Días sin venta» son los días del rango sin ninguna línea usada (los que se toman como 0,
    `supuesto`).
  - En el cierre, «líneas del día» cuenta todas las líneas con esa fecha, también las que tienen
    otro problema; «otra fecha» se revisa antes que «fecha posterior a hoy».
  - Nuevo `409 ya_revisado` (contrato) para revisar o ver un archivo que ya tiene veredicto.
  - Las filas de la plantilla dicen «(ejemplo)» en el producto.
  - Las pruebas usan una carpeta `media` temporal (`justo/pruebas.py`) y, si falta
    `salida/ejemplo/`, fallan con el mensaje de cómo generarla.
  - **Para T054**: `exportar.celda` escribe los `float` con 1 decimal; la historia descargada
    necesita todos los decimales (RF-011), así que no puede usar `celda` para la cantidad.

---

## Phase 5: Historia C — Confirmar mis productos y que la app aprenda (P1)

**Goal**: lista de productos, duraciones, confirmar y correr el motor en segundo plano (RF-017 a
RF-021).

**Independent Test**: confirmar los productos de la demo y ver la corrida llegar a «listo».

- [x] T028 [C] `jornadas/motor.py`, armar la tabla:
  - `tabla_para_motor(empresa)` arma el `DataFrame` (`fecha`, `local`, `producto`, `categoria` y
    `cantidad`) con los productos que entran (RF-019).
  - Asegura el rango completo con filas en 0 en los extremos (RN-015, D9) y devuelve cuántas
    agregó.
  - Productos, locales y categorías van como texto.
- [x] T029 [P] [C] `jornadas/reglas.py` (puro, D12, D13):
  - **`propuesta(sugerida, unidades, razon_critica)`**: aplica RN-003 desde el valor con 1
    decimal, con `ceil`, `floor` o la mitad hacia arriba;
  - **`redondear(x, unidades)`**: RN-008.
- [x] T030 [P] [C] Pruebas de `reglas.propuesta` en `backend/jornadas/tests/test_reglas.py`:
  - 12,3 con panadería da 13 y con frutas da 12;
  - 12,04 se muestra 12,0 y da 12 con los dos escenarios;
  - sin unidades, queda con 1 decimal;
  - una fila sin sugerida no tiene propuesta.
- [x] T031 [C] `jornadas/motor.py`, lanzar y correr:
  - **`lanzar(empresa, motivo)`**:
    - antes, marca `fallo` las activas de otro proceso o con más de 10 minutos (D10);
    - crea la `Corrida` en `en_cola` con el `proceso` actual y, si choca con la restricción,
      devuelve la activa (RF-021);
    - con `transaction.on_commit`, inicia un `threading.Thread(daemon=True)`, o corre en el mismo
      hilo si `JUSTO_MOTOR_EN_HILO` es falso (D10).
  - **`correr(corrida_id)`**:
    - pasa a `aprendiendo`;
    - llama a `generico.sugerir(tabla, empresa.escenario)`;
    - guarda el resultado en JSON (fechas como texto, sin tipos de numpy), con las combinaciones
      en 0 corregidas en el número y en el texto del supuesto (D9);
    - crea o reemplaza la `Produccion` de `resultado.manana` y sus filas con `armar_filas` (T032,
      D14), si ninguna fila está aprobada;
    - pasa a `listo`.
  - **Si falla**: pasa a `fallo`, con un mensaje para la persona, y el detalle va al log.
  - **Si la empresa ya no existe** al guardar, no guarda nada (RF-046).
- [x] T032 [C] `armar_filas(produccion, resultado)`, en `jornadas/motor.py`:
  - **Filas de un día**:
    - copian las 9 columnas del motor;
    - guardan el `orden`;
    - tienen la `propuesta` de RN-003, con `reglas.propuesta` (T029);
    - cuentan `lineas_descartadas` y `dias_descartados` del producto (RF-025).
  - **Filas de varios días** (RF-026): `vendido_semana_pasada` es la venta del mismo local y
    producto en la fecha − 7.
- [x] T033 [C] Vistas de productos:
  - **`GET /api/productos`**:
    - venta media `medido` (RF-017);
    - la marca `nuevo` para los que llegaron en un cierre.
  - **`PATCH /api/productos`**: varios a la vez, por `ids` o por `categoria` (RF-018); solo
    productos en propuesta, si no `409 producto_confirmado` sin cambiar nada.
  - **`POST /api/productos/confirmar`**: confirma las propuestas y, si la empresa no tiene
    producción, lanza la corrida (RF-020); `409 sin_productos_motor` si ninguno entraría al
    motor.
  - **Panel**: agregar el paso `aprendiendo`.
- [x] T034 [C] Vistas de la corrida:
  - **`GET /api/corrida`**:
    - devuelve la descripción de los pasos (RF-020);
    - marca `fallo` una corrida activa de otro proceso o de más de 10 minutos.
  - **`POST /api/corrida/reintentar`** (RF-021).
  - **Panel**: agregar los pasos `fallo` y `aprobar`.
- [x] T035 [P] [C] Pruebas en `backend/jornadas/tests/test_motor.py`:
  - **Rango completo**: con un producto de varios días que es el único que vende el último día, la
    fecha sugerida no cambia (RN-015).
  - **Una sola corrida activa**: dos `lanzar` seguidos dejan una sola.
  - **Corrida vencida**: una de más de 10 minutos, y una de otro proceso, pasan a `fallo`, también
    al lanzar otra.
  - **Reintentar** después de un fallo simulado.
  - **Cuenta borrada a mitad de corrida**: no se guarda nada.
  - **Productos que no entran**: los de varios días y los que ya no se venden quedan fuera de la
    tabla; si no entra ninguno, confirmar da 409.
  - **Productos** (`test_productos.py`):
    - la venta media con `primera_fecha` (RF-017);
    - `PATCH` por `ids` y por `categoria`;
    - `409 producto_confirmado`.
- [x] T036 [C] Prueba de igualdad (SC-002) en `backend/jornadas/tests/test_igualdad.py`, con
  `tienda_demo.csv` subida y confirmada. La producción guardada es igual, fila por fila, a
  `generico.sugerir(tabla_para_motor(empresa), "panaderia").filas`:
  - las 9 columnas;
  - el orden;
  - el local.

  Además, compara con `generico.sugerir` sobre `tienda_demo.csv` leído directo como texto, para
  que un error de `tabla_para_motor` no pase en los dos lados. **Si falla, se detiene todo.**

**Checkpoint**: la demo llega a una corrida `listo` con su producción, igual al motor.

- **Resultado (2026-12-07)**: 165 pruebas OK en 36 s (50 nuevas). **T036 pasa**: las 33 filas
  guardadas son iguales, columna por columna, a `generico.sugerir` con `tabla_para_motor` y con
  `tienda_demo.csv` leído directo, con el mismo orden y el mismo local. Con el servidor real y el
  hilo de verdad (`curl`): confirmar → `en_cola` → `listo` en 12 s (SC-006 pide menos de 60) y el
  panel en `aprobar` para el 2024-06-26 con 33 filas.
- **Hallazgo al comparar las tablas** (`medido`): el CSV de la demo trae 15 cantidades con 17
  dígitos («1.3599999999999999»). `pd.to_numeric`, que usa el motor al leer el CSV directo, se
  aleja en el último dígito en esas 15 (da 1.36); `float`, que usa la app, da el número exacto
  del texto. La producción sale igual con las dos lecturas. La comparación de tablas lee el texto
  con `float`, exacta, sin tolerancia; una prueba deja medida la diferencia.
- **Decisiones al implementar**:
  - Filas agregadas en los extremos (D9): el motor no las cuenta como combinaciones sin fila, así
    que se **suman** a su número (`ceros_asumidos` = el del motor + las agregadas) y el supuesto
    se rehace con ese número. El resultado guarda `filas_agregadas`.
  - La fila en 0 de un extremo va al primer local y producto en orden alfabético.
  - La columna `categoria` va al motor solo si algún producto tiene categoría; una vacía va sin
    dato y el motor la muestra como «sin categoría».
  - Si el motor no entrega filas (menos de 14 días), la corrida queda `fallo` con su mensaje.
  - `nuevo` (RF-041) se deduce sin un campo más: está en propuesta y la empresa ya confirmó otros.
  - `PATCH` por `categoria` cambia las propuestas de esa categoría; si no le queda ninguna, da
    `409 producto_confirmado`. Con `ids`, uno confirmado da 409 y uno ajeno da 404.
  - Confirmar con producción ya hecha responde `200` sin aprender; con una corrida activa, `200`
    con esa.
  - Nuevos `409 sin_corrida` y `409 nada_que_reintentar`; el panel trae `fecha` (contrato).
  - Las líneas descartadas de una fila cuentan las de todos los archivos vigentes de la empresa
    (historia y, desde la Historia F, cierres).
  - `vendido_semana_pasada` de una fila de varios días: sin venta ese día dentro de la historia es
    0 (RN-007); antes de la historia, vacío.
  - Las vistas de productos van en `jornadas` (confirmar lanza el motor), para que `ventas` no
    dependa de `jornadas`.

---

## Phase 6: Historia D — Saber si la app me sirve (P1)

**Goal**: el diagnóstico o las semanas que faltan (RF-022, RF-023).

**Independent Test**: la mejora de la demo es 0,201, igual que la tienda 768 en
`docs/mejora-por-tienda.md`.

- [x] T037 [D] `GET /api/diagnostico`:
  - devuelve `franja`, `dias_historia`, `semanas_faltantes`, `diagnostico` (o vacío con menos de
    90 días), `conteo`, `costos`, `supuestos` y `avisos`, desde la última corrida lista;
  - cada cifra lleva su etiqueta.
- [x] T038 [P] [D] Pruebas en `backend/jornadas/tests/test_diagnostico.py`:
  - **La demo**: mejora de 0,2009 (con 3 decimales) y conteo de 32 de motor y 1 sin sugerencia.
  - **Historia recortada a 60 días**: sin diagnóstico y con 5 semanas faltantes.
  - **Un tipo de demanda que no le gana al dueño**: si la demo no trae ninguno, se verifica con los
    `por_tipo` y el conteo que entrega el motor, sin inventar el caso.

- **Resultado (2026-12-07)**: 173 pruebas OK en 57 s. La demo: mejora 0,2009 (0,201 con 3
  decimales), WAPE 0,491 contra 0,614, calibración del 01-05 al 28-05-2024 y evaluación del 29-05
  al 25-06-2024, igual que la tienda 768 en `docs/mejora-por-tienda.md`; conteo de 32 de motor y
  1 sin sugerencia. Recortada a 60 días: sin diagnóstico y 5 semanas faltantes.
- **Tipo que no le gana al dueño** (`medido`): la demo no trae ninguno. Sus 3 tipos (errática, 2
  productos; intermitente, 5; pareja, 26) le ganan al dueño en la evaluación y el conteo da 0 en
  «método del dueño». La prueba lo verifica con lo que entrega el motor y compara el diagnóstico
  de la API con el del motor, sin inventar el caso.
- **Decisiones al implementar**:
  - Sin corrida lista: `409 sin_diagnostico` (contrato).
  - La respuesta trae también `manana` y el `id` de la corrida; `costos.escenario` es el escenario
    con que corrió el motor.
  - El motor sobre la demo leída directo se calcula una sola vez por corrida de pruebas
    (`justo.pruebas.motor_demo`), y lo comparten esta prueba y la de igualdad.

---

## Phase 7: Historia E — Revisar, cambiar y aprobar la producción (P1)

**Goal**: ver, cambiar, aprobar, reabrir y descargar (RF-024 a RF-031).

**Independent Test**: cambiar una cantidad, escribir un número en la fila «sin sugerencia»,
aprobar todo y descargar solo lo aprobado.

- [x] T039 [E] `GET /api/produccion`:
  - las filas por local;
  - la `pestana` de cada fila y el conteo de `pestanas` (RF-025);
  - el aviso de día incompleto, calculado al leer (RN-001);
  - `necesita_numero` y `cambiada`;
  - las etiquetas (contrato).
- [x] T040 [E] `GET /api/productos/{id}/serie`:
  - la serie de la corrida, si el producto pasó por el motor completo;
  - si no, la venta de las últimas 8 semanas y `con_pronosticos: false` (RF-027).
- [x] T041 [E] Cambiar y aprobar filas (RF-028, RF-029):
  - **`PATCH /api/produccion/filas/{id}`**:
    - la cantidad tiene que ser mayor o igual a 0;
    - entera si la empresa vende en unidades;
    - con motivo si cambia una propuesta;
    - sin motivo si la fila no tenía propuesta.
  - **`POST .../filas/{id}/aprobar`**: guarda quién aprobó y a qué hora; si era la última fila
    pendiente, la producción pasa a `aprobada` (RF-030).
  - **`409 fila_aprobada`** al cambiar una fila ya aprobada.
- [x] T042 [E] Aprobar todo, reabrir y descargar (RF-029 a RF-031):
  - **`POST /api/produccion/aprobar`**: todo o nada, con la lista de filas que faltan.
  - **`POST /api/produccion/reabrir`**.
  - **`GET /api/produccion/planilla.csv`**: con la codificación y las columnas de la planilla de
    D15, solo las filas aprobadas.
  - **Panel**: agregar el paso `cerrar_dia`.
- [x] T043 [E] Igualdad de la producción por la API: `GET /api/produccion` devuelve las mismas 9
  columnas que T036, en `test_igualdad.py`.
- [x] T044 [P] [E] Pruebas de las vistas en `backend/jornadas/tests/test_produccion.py`:
  - **Pestañas**: los conteos con la demo (1 por encargo, 33 en total).
  - **Líneas descartadas**: con un archivo con 2 líneas con problema de un producto en días
    distintos, la fila trae 2 líneas y 2 días (RF-025).
  - **Serie** (`GET /api/productos/{id}/serie`): con motor completo, y con 60 días sin
    pronósticos (RF-027).
  - **Aprobar fila por fila**: guarda quién y a qué hora, y la última deja la producción
    `aprobada`.
  - **Cambios**:
    - con motivo y sin motivo;
    - una cantidad con decimales en una empresa que vende en unidades.
  - **Aprobar todo**:
    - falla por la fila «sin sugerencia»;
    - pasa después de escribir su número.
  - **Reabrir**.
  - **La planilla**: solo trae filas aprobadas y abre con «;» y coma decimal.
  - **Filas de varios días**: no tienen aprobación y traen `vendido_semana_pasada` (RF-026).

**Checkpoint**: la producción del 26-06-2024 de la demo se aprueba y se descarga.

- **Resultado (2026-12-07)**: 198 pruebas OK en 51 s (25 nuevas). T043 pasa: `GET /api/produccion`
  devuelve las mismas 9 columnas que el motor, en el mismo orden y local. Con el servidor real y
  `curl`: la demo aprende; «aprobar todo» da `faltan_numeros` con la fila del 860; se cambia una
  cantidad con motivo, se escribe 0,5 en el 860, se aprueba todo, el panel pasa a `cerrar_dia`
  del 2024-06-26 y la planilla trae las 33 filas con BOM, «;» y coma decimal.
- **Hallazgo** (`medido`): la serie de un producto (RF-027) es exacta contra el motor con la misma
  tabla; contra el CSV leído por pandas los pronósticos sin redondear cambian en el dígito 16, por
  las 15 cantidades de la Fase 5. Redondeados a 1 decimal (la producción) son iguales.
- **Decisiones al implementar**:
  - `FilaProduccion.aprobada` guarda la cantidad que eligió la persona y la fila está aprobada
    cuando tiene `aprobada_en`. Así un cambio guardado con `PATCH` no se pierde antes de aprobar,
    y reabrir quita las aprobaciones sin borrar lo escrito; lo aprobado igual a la propuesta
    vuelve a ser solo propuesta.
  - En la API, `cantidad` es lo escrito sin aprobar y `aprobada` solo aparece aprobada.
  - Sin unidades, la cantidad admite 1 decimal como máximo (RF-028).
  - Volver a la propuesta no es un cambio: no pide motivo y lo borra.
  - El orden de las filas es el del motor (RN-010): alfabético por producto; los de varios días
    van después, por nombre.
  - La pestaña de una fila de varios días es `varios_dias` aunque tenga líneas descartadas.
  - Nuevos `409 fila_varios_dias` y `409 dia_cerrado` en cambiar, aprobar y reabrir; «aprobar
    todo» con el día ya aprobado responde `200` sin cambiar nada (contrato).
  - La serie sin motor llega hasta la última fecha de la historia: un día sin línea es 0
    (`supuesto`, declarado) y antes de la historia, `null`.
  - El panel suma el paso `cerrar_dia` con la fecha de la producción aprobada.

---

## Phase 8: Historia F — Cerrar el día (P1)

**Goal**: subir el archivo del día, deducir, corregir, guardar y volver a aprender (RF-032 a
RF-042).

**Independent Test**: cerrar el 26-06-2024 con `dia_2024-06-26.csv` respondiendo «sí» y recibir
la producción del 27-06-2024.

- [x] T045 [P] [F] Reglas del cierre en `jornadas/reglas.py`:
  - **`estado(producido, vendido, unidades)`**: aplica RN-009 en su orden, con la comparación de
    RN-008.
  - **`acerto(sugerida, aprobada, vendido, agotado)`**: aplica RN-010.
  - **`sobro(producido, vendido)`**.
- [x] T046 [P] [F] Pruebas de las reglas del cierre en `test_reglas.py`, con números a mano:
  - **Los 5 estados**, más el día en que el local no abrió.
  - **El umbral de 10 %**: justo en el borde y apenas por encima.
  - **Comparación con unidades**: 9,5 vendidos contra 10 producidos.
  - **Quién acertó**:
    - sin agotar, con empate;
    - agotado con lo aprobado mayor y producido igual a lo aprobado (acertó el cambio);
    - agotado con lo aprobado menor (no se sabe);
    - agotado con lo producido distinto de lo aprobado;
    - una fila sin propuesta (no se calcula).
- [x] T047 [F] `POST /api/cierre/archivo` y `POST /api/cierre/archivo/{id}/asignacion`:
  - **Día que se cierra**: lo decide el servidor (RF-032).
  - **Columnas**: reutiliza la asignación del archivo aprobado, y si faltan columnas lo dice
    (RF-033); `/asignacion` responde lo mismo que la subida.
  - **Revisión**: `revision.revisar(..., modo="cierre")` (RF-034).
  - **Productos nuevos**: los informa.
  - **Original**: lo borra después de revisar.
  - **Errores**:
    - `409 sin_lineas_del_dia`, con las fechas que trae el archivo;
    - `409 nada_que_cerrar`.
- [x] T048 [F] `POST /api/cierre/deducir` arma el borrador sin guardar (RF-035 a RF-037):
  - lo producido según la respuesta de la persona;
  - lo vendido del archivo, o 0 con origen `sin_lineas`;
  - las correcciones de la persona, por local y producto;
  - el estado y quién acertó;
  - los productos de varios días, con lo producido opcional;
  - con `no_abrio`, todo en 0, sin preguntas ni comparaciones.
- [x] T049 [F] `POST /api/cierre` guarda (RF-038 a RF-041), en una transacción:
  - `Cierre` y `FilaCierre`;
  - las ventas del día en `Venta`: las del archivo, las corregidas, un 0 con origen `cero_cierre`
    para cada producto sin líneas, y las de varios días y productos nuevos;
  - los productos nuevos como **propuesta**;
  - la producción pasa a `cerrada`;
  - `lanzar(empresa, "cierre")` (RF-039).

  **Volver a cerrar** (RF-040):
  - si ya hay cierre de ese día, se borran el cierre, sus filas y las ventas de ese día;
  - la producción vuelve a `aprobada` antes de guardar el nuevo;
  - `409 corrida_activa` si hay una corrida en curso;
  - `409 siguiente_aprobado` si ya hay un producto del día siguiente aprobado.
- [x] T050 [F] Que se pueda volver a cerrar el último día (RF-032): el panel y las rutas del cierre
  aceptan el día de la última producción aprobada, o el último cerrado si se cumple RF-040.
- [x] T051 [P] [F] Pruebas en `backend/jornadas/tests/test_cierre.py`:
  - **Cerrar la demo** con `dia_2024-06-26.csv` y «sí»: 33 productos con estado, y la corrida
    nueva sugiere el 2024-06-27.
  - **Cierres que no se aceptan**:
    - sin producción aprobada;
    - un archivo de otro día (`dia_2024-06-27.csv`).
  - **«El local no abrió»**: la historia avanza un día con ventas en 0.
  - **Volver a cerrar**:
    - reemplaza el cierre;
    - con un producto del día siguiente aprobado, da 409.
  - **Un producto nuevo** queda en propuesta y fuera del motor.
  - **«No» con correcciones**.
  - **Lo vendido corregido** queda marcado.
  - **Dos locales**: una empresa con dos locales cierra con correcciones distintas por local.
  - **Columnas cambiadas**: un archivo del día con otro encabezado pide reasignar (RF-033).
  - **Día fuera de lo normal**: `dia_raro` queda guardado (RF-038).

**Checkpoint**: el ciclo diario completo funciona con la demo.

- **Resultado (2026-12-07)**: 235 pruebas OK en 84 s (37 nuevas). La demo cierra el 26-06-2024 con
  `dia_2024-06-26.csv` y «sí»: 33 productos con estado y la corrida del cierre sugiere el
  27-06-2024 con 91 días de historia. Con el servidor real y el hilo del motor (`curl`): aprender,
  aprobar, subir el archivo del día (33 líneas), deducir (6 se agotaron, 21 sobraron, 5 «revisar
  datos» y 1 no se produjo), guardar, la corrida del cierre en 15 s y el panel en `aprobar` del
  27-06 con `se_puede_volver_a_cerrar`.
- **Decisiones al implementar**:
  - Con unidades, 9,5 vendidos contra 10 producidos se comparan como 10 y 10: «se agotó»
    (RN-008, la mitad hacia arriba). Sin unidades, sobró 0,5 y «quedó bien» (Historia G).
  - `acerto` compara la **propuesta** (lo que la app ofreció aprobar) con lo aprobado; solo en
    «se agotó», «quedó bien» y «sobró».
  - Sin lo producido (varios días sin escribirlo, o un producto nuevo) no hay estado:
    `FilaCierre.estado` admite vacío (migración `0002`, data-model).
  - Con «no», lo producido de un producto que la persona no corrigió es lo aprobado (RF-035);
    las correcciones de lo producido valen también con «sí» (RF-037).
  - El original del día se borra al revisarlo: quedan en el `ArchivoVentas` las ventas del día ya
    sumadas, la categoría de los nuevos y las líneas con problemas (solo columnas asignadas). Las
    `LineaProblema` se crean al guardar el cierre, así un archivo abandonado no cuenta como
    líneas descartadas; las de «otra fecha» no cuentan como descartadas.
  - Un producto nuevo se corrige por su nombre (todavía no tiene `id`). Se crea al guardar, en
    propuesta, con `primera_fecha` si vendió; un producto sin venta previa mayor que 0 también
    recibe su `primera_fecha`.
  - Productos con ventas en el día que no estaban en la producción (por ejemplo, «ya no se
    vende») entran a la historia y al cierre, sin estado.
  - Volver a cerrar borra el cierre, sus filas, sus líneas y las ventas del día; el archivo
    anterior queda `reemplazado` (si es otro) y los productos en propuesta que quedan sin ventas
    se borran.
  - Todas las rutas del cierre dan `409 corrida_activa` con una corrida en curso, también el
    primer cierre: si no, la corrida del día siguiente no se lanzaría.
  - Nuevos `409 archivo_rechazado` y `409 archivo_no_sirve` (contrato).

---

## Phase 9: Historia G — Ver cómo resultó (P2)

**Goal**: resumen, destacados y detalle del último día cerrado (RF-043, RF-044).

**Independent Test**: con el cierre de la demo y una cantidad cambiada a mano, las reglas dan lo
calculado a mano.

- [x] T052 [G] `GET /api/resultados`:
  - **`resumen`**: las cuentas por estado y el total que sobró.
  - **`destacados`**:
    - los 3 que más sobraron, en cantidad, y a igual cantidad por nombre;
    - los que se agotaron.
  - **`productos`**.
  - **`dia_raro`**.
  - **`aviso_motor`** (RF-042).
  - **Las etiquetas.**
- [x] T053 [P] [G] Pruebas en `backend/jornadas/tests/test_resultados.py`:
  - **Un cierre armado a mano**: el orden de los destacados, el desempate y las etiquetas.
  - **La demo**: el producto cambiado trae `acerto`, y viene `aviso_motor` (RF-042).

- **Resultado (2026-12-07)**: 251 pruebas OK en 99 s (16 nuevas). Las reglas viven en
  `backend/jornadas/resultados.py`, que solo lee lo que el cierre guardó.
  - **Un cierre armado a mano**: 8 productos con lo producido y lo vendido elegidos para dar
    cada estado. Tres empatan en 4 sobrantes, así que entran «116» y «44» y queda fuera «berlin».
    El total que sobró es 19, y el cambio con su motivo trae `acerto`.
  - **La demo** cierra el 26-06-2024 con dos cambios hechos a mano:
    - el 280: propuesta 2,2, se aprueban 4,5 y se venden 4,1; «quedó bien» y acierta el cambio;
    - el 834: propuesta 1,8, se aprueban 1,2 y se venden 1,2; «se agotó» y no se sabe quién
      acertó (escenario 3 de la Historia G).
  - **El resumen de la demo, contado a mano**: 1 quedó bien, 20 sobraron, 7 se agotaron, 1 no se
    produjo y 4 en «revisar datos», con un total que sobró de 7,9.
  - **Los destacados**: el 541 sobró 1,3; el 120 y el 188 empatan en 0,6 y van por nombre.
- **Decisiones al implementar**:
  - Las filas son las de `deducir`, en el mismo orden, con dos campos más:
    - `cambiada`: se compara la propuesta con lo aprobado como en RN-008;
    - `motivo`: el del cambio, solo si hubo cambio.

    Así la pantalla sabe dónde hubo cambio aunque `acerto` no se calcule, por ejemplo en
    «revisar datos».
  - `nuevo` en resultados es un producto que no estaba en la producción y sigue en propuesta, como
    en `GET /api/productos`; al guardar, los nuevos ya tienen su `id`.
  - `resumen.sin_estado` cuenta las filas sin lo producido, para que las cuentas sumen el total.
    Si el local no abrió, todas son 0 y lo dice `no_abrio`.
  - `total_sobro` suma en `Decimal` los `sobro` ya redondeados: la suma es exacta (7,9, no
    7,8999…).
  - En «los que más sobraron», una fila que sobró 0 no entra. A igual cantidad van por nombre
    como texto y después por local, porque hay una fila por local.
  - La respuesta también trae `produjo_lo_aprobado`.
  - Nuevo `409 sin_cierre` (contrato).

---

## Phase 10: Historia H — Mis datos (P2)

**Goal**: descargar la historia, borrar la cuenta y que nadie vea datos de otra empresa (RF-045
a RF-047).

**Independent Test**: con dos cuentas, ninguna ve nada de la otra; al borrar una no queda nada
suyo.

- [x] T054 [H] `GET /api/ventas/historia.csv`, con la codificación de D15 y las columnas de la
  historia (RF-045).
- [x] T055 [H] `POST /api/cuenta/borrar` (RF-046): confirma la contraseña, borra todo en cascada,
  borra los originales que queden en disco y cierra la sesión.
- [x] T056 [P] [H] Pruebas de privacidad en `backend/cuentas/tests/test_privacidad.py` (SC-004,
  SC-005):
  - **Rutas con `id` de otra empresa**: con dos cuentas con datos, cada ruta del contrato que
    recibe un `id` da el mismo 404 que un `id` que no existe.
  - **Rutas sin `id`**: devuelven solo lo de la propia empresa.
  - **Borrar la cuenta**:
    - no quedan filas de esa empresa en ningún modelo;
    - no quedan archivos en `media/`.
  - **Contraseña equivocada**: no borra nada.
  - **Historia** (`historia.csv`): trae las 2.970 ventas de la demo, solo de esa empresa
    (RF-045).

- **Resultado (2026-12-07)**: 268 pruebas OK en 103 s, 17 nuevas en `test_privacidad.py`.
  - **Rutas**: una prueba recorre todas las rutas registradas y exige que cada una esté revisada.
    Las 8 que reciben un `id` en la dirección dan, con un `id` de otra empresa, la misma
    respuesta que con uno que no existe. Se prueba desde una empresa con datos y desde una recién
    creada, y al menos una de las dos llega a buscar el `id` (`404`). Al final, ninguna fila de
    ninguna tabla cambió.
  - **`id` en el cuerpo o en la consulta**: lo mismo con los productos, el local de la serie, el
    archivo de `deducir`, las correcciones y el local de `PUT /api/empresa`.
  - **Borrar la cuenta**: todas las filas de todas las tablas, sesiones incluidas, y los archivos
    en `media/` quedan como antes de crear esa cuenta. La otra empresa queda intacta.
    - Una corrida en cola o a medio calcular no guarda nada.
    - Con la contraseña equivocada no se borra nada.
    - Las pruebas fallan si se quita la señal que borra los originales, o el borrado de
      sesiones (se probó quitándolos).
  - **Historia**: las 2.970 ventas de la demo, cada cantidad igual a la guardada, y nada de la otra
    empresa. Al subir esa descarga a otra cuenta, las ventas quedan idénticas.
  - **Con el servidor real (`curl`)**:
    - la descarga trae 2.971 líneas (encabezado y 2.970 ventas);
    - borrar sin CSRF da `403`, y con la contraseña equivocada da `400`;
    - al borrar, el original que quedaba en disco se va y las dos sesiones (dos dispositivos)
      quedan cerradas.
- **Decisiones al implementar**:
  - La cantidad de la historia no usa `exportar.celda`, que deja 1 decimal: va con todos sus
    decimales (`Decimal(repr(x))`, sin notación exponencial) y coma decimal. La descarga se puede
    volver a subir sin perder nada (principio IV).
  - El original en disco se borra con una señal `post_delete` de `ArchivoVentas`, después de
    confirmar la transacción (`ventas/signals.py`). Django no borra el archivo de un `FileField`;
    así sirve para cualquier borrado, también en cascada, y si la transacción se deshace el
    original sigue en su lugar.
  - Al borrar la cuenta se borran todas sus sesiones, no solo la del dispositivo que borra: las
    sesiones guardan el `id` de la cuenta. Se leen una por una, lo que basta para esta app.
  - `deducir` con el archivo de otra empresa da `404 no_existe`, como uno que no existe
    (RF-047); `409 archivo_no_sirve` es solo para un archivo propio que no sirve (contrato).
  - `GET /api/ventas/archivos` (la lista) ya estaba desde la Fase 4.

---

## Phase 11: Polish — recorrido completo, tiempos y documentación

- [x] T057 Prueba del recorrido completo (SC-001) en `backend/jornadas/tests/test_recorrido.py`,
  solo con la API, en el orden de `quickstart.md`: de registrarse a la producción del 27-06-2024.
  Revisa en cada respuesta que cada campo numérico tenga su etiqueta según la tabla «Etiquetas»
  del contrato (principio VI), y que `GET /api/panel` dé el `paso` esperado en cada etapa.
- [x] T058 Medir el tiempo de aprender con la demo (SC-006), con el hilo real y
  `TransactionTestCase`: desde
  `confirmar` hasta `listo` en menos de 60 s. Anotar aquí la medición.
- [x] T059 [P] `README.md`:
  - **Sección nueva «App web (API)»**, que dice:
    - qué hace;
    - cómo levantarla (`backend/.env`, `migrate`, `runserver`);
    - cómo correr sus pruebas;
    - que el frontend se conecta en la spec 006.
  - **Lista del método SDD**: agregar el paso 6 (spec 004).
  - **Declaración**: agregar Django y DRF a las herramientas.
- [x] T060 [P] Marcar 004 como «Hecha» en `specs/README.md` y la spec como «Implementada», con la
  fecha.
- [x] T061 Correr las dos suites (`python -m unittest` en la raíz y `python manage.py test` en
  `backend/`) y anotar aquí los totales y los tiempos.

- **Resultado (2026-12-07)**:
  - **T057, recorrido completo** (`test_recorrido.py`), de punta a punta solo con la API, con
    sesión y CSRF de verdad:
    - recorre de registrarse a la producción del 27-06-2024 (30 respuestas JSON y la
      planilla), en el orden de `quickstart.md`;
    - el panel da el paso esperado en cada etapa, la mejora es 0,2009 y el 280 cambiado a mano
      «quedó bien» y acertó el cambio.
  - **Etiquetas**: un revisor genérico exige que cada número de cada respuesta vaya como
    `{"valor", "etiqueta"}` o esté en el `etiquetas` de esa respuesta, con una de las 4
    etiquetas. Las etiquetas clave se comparan con la tabla del contrato. Encontró 3 respuestas
    sin etiquetas completas, ya arregladas:
    - la vista previa del archivo (`filas[].cantidad`);
    - la fila suelta de `PATCH` y aprobar una fila;
    - «Cantidad sugerida (estimado)» en la producción: su etiqueta va en cada fila, en
      `etiqueta_sugerida`, y ahora `etiquetas` la nombra.

    El revisor tiene sus propias pruebas, y falla si se quita una de esas etiquetas (se probó
    quitándola).
  - **T058, tiempo de aprender (SC-006)** (`test_tiempo.py`, `TransactionTestCase` y el hilo
    real): desde `confirmar` hasta `listo`, **11,6 s** con la máquina sola y 18,2 s con la suite
    de la raíz corriendo al mismo tiempo. El límite es 60 s.
  - **T059**: README con la sección «App web (API)», el paso 6 del método SDD, y Django y DRF en
    las herramientas.
  - **T060**: 004 «Hecha» en `specs/README.md` y la spec «Implementada (2026-12-07)».
  - **T061**:
    - `python -m unittest` en la raíz: **76 OK en 357 s** (SC-007);
    - `python manage.py test` en `backend/`: **272 OK en 136 s**.
- **Decisiones al implementar**:
  - Los números que no son cifras no llevan etiqueta: los `id`, `orden`, `fila` (número de fila
    del archivo) y los días de la semana de un local (contrato, «Etiquetas»).
  - En `etiquetas`, el valor puede ser una referencia a la etiqueta de otro campo («la de
    `etiqueta_sugerida` de su fila», «las mismas de `productos[]`»), cuando la etiqueta cambia
    fila por fila.

---

## Dependencies & Execution Order

- **Setup (1)** → **Foundational (2)** → A → B → C → D y E → F → G y H → **Polish (11)**.
- **El orden sigue el recorrido de la demo**: cada historia usa los datos que deja la anterior
  (no hay producción sin productos confirmados, ni cierre sin producción aprobada).
- **Paralelo dentro de cada fase**: las tareas [P]. Los módulos puros (T018, T019, T029, T045) se
  pueden escribir antes que sus vistas.
- **Puerta**: T036 (igualdad). Si falla, no se sigue a la Historia D.

### Parallel Opportunities

- **Fase 2**: T008 y T009, una vez que existen los modelos de cuentas y empresas.
- **Historia B**: T018, T019, T021 y T022 juntas; después T020 y las vistas.
- **Historias C y F**: T029, T030, T045 y T046 (`reglas.py` y sus pruebas) mientras se hacen las
  vistas.

## Implementation Strategy

- **MVP**: Setup, Foundational y las Historias A a E. La demo llega a aprobar la producción del
  26-06-2024.
- **Demo completa**: más la Historia F (cierre) y la G (cómo resultó).
- **Cierre de la spec**: la Historia H y el Polish.
- **Un commit por fase**, con las pruebas pasando antes de cada uno.
