# Research: API web

Cada decisión dice qué se eligió, por qué y qué más se consideró. Las RF y RN son de
[spec.md](spec.md).

## D1. Estructura: un proyecto Django en `backend/` con cuatro apps

- **Decisión**: `backend/` con el proyecto `justo` (configuración) y cuatro apps: `cuentas`
  (usuario y sesión), `empresas` (empresa, locales y panel), `ventas` (archivos, revisión,
  productos e historia) y `jornadas` (corridas del motor, producción, aprobación, cierre y
  resultados). El motor se importa desde `produccion/` en la raíz, sin copiarlo.
- **Por qué**: cada app tiene sus modelos, sus rutas y sus pruebas, y coincide con una parte de
  la servilleta. `jornadas` no se llama `produccion` para no chocar con el paquete del motor.
- **Alternativas**: una sola app (menos archivos, pero un `models.py` con 12 modelos que mezcla
  cuentas con cierres); el motor copiado dentro de `backend/` (dos copias que pueden divergir).

## D2. Versiones fijas: Django 6.1.4 y Django REST Framework 3.18.3

- **Decisión**: se agregan a `requirements.txt` con `==`. `openpyxl` ya estaba.
- **Por qué**: son las últimas publicadas al 2026-12-07 (`pip index versions`) y funcionan con
  Python 3.12. DRF da serializadores y validación sin escribirlos a mano.
- **Alternativas**: solo Django con `JsonResponse` (una dependencia menos, pero validar cada
  entrada a mano); FastAPI (no trae cuentas ni sesiones; habría que armarlas).

## D3. Sesión con cookie de Django y CSRF, sin CORS

- **Decisión**: `SessionAuthentication` de DRF; `GET /api/csrf` deja la cookie `csrftoken` y el
  frontend la devuelve en `X-CSRFToken`. En desarrollo, Vite reenvía `/api` al backend (spec 006),
  así que todo es del mismo origen y no se necesita `django-cors-headers`.
- **Por qué**: es lo estándar de Django, no guarda tokens en el navegador y no agrega dependencias
  (principio I).
- **Alternativas**: tokens JWT (otra dependencia y manejo de expiración); CORS con cookies entre
  orígenes (más configuración y más riesgo).

## D4. Usuario propio con el correo como identificador

- **Decisión**: `cuentas.Usuario(AbstractBaseUser, PermissionsMixin)` con `correo` único (se guarda
  en minúsculas), `nombre` y la contraseña con el hash de Django (PBKDF2). Validadores de Django:
  `MinimumLengthValidator(8)`, `CommonPasswordValidator` y `NumericPasswordValidator` (RF-002).
- **Por qué**: el registro es con correo, sin nombre de usuario (HU-01). Definirlo antes de la
  primera migración evita cambiarlo después.
- **Alternativas**: el `User` de Django con el correo en `username` (confuso y sin unicidad sin
  mayúsculas).

## D5. Lectura de archivos: módulo puro `ventas/lectura.py`

- **Decisión**: funciones sin Django, probadas aparte:
  - **CSV**: se prueba UTF-8 (con o sin BOM) y, si falla, Latin-1. El separador es el que más
    aparece en la primera línea entre «;» y «,». Todo se lee como texto (`dtype=str`).
  - **Excel**: `.xlsx` con `openpyxl`, primera hoja; las fechas y los números llegan con su tipo.
    `.xls` y cualquier otra extensión se rechazan con su mensaje (RF-008).
  - **Fechas** (RF-010): expresiones regulares para `dd-mm-aaaa`, `dd/mm/aaaa` y `aaaa-mm-dd`, con
    hora opcional que se descarta. Una fecha que no calza o no existe (31-02) es «fecha que no se
    lee». Nunca se usa `pd.to_datetime` sin formato: lee «03-04-2024» como 4 de marzo.
  - **Cantidad** (RF-011): con «;», se quitan los puntos y la coma pasa a punto; con «,», se lee
    tal cual. Excel: el número de la celda.
- **Por qué**: es la parte con más casos y la que más falla con archivos reales; sin Django se
  prueba rápido y con datos generados.
- **Alternativas**: detectar el formato con `pd.to_datetime(dayfirst=True)` (no es estricto y
  acepta fechas ambiguas en silencio); `csv.Sniffer` (falla con columnas de una sola palabra).

## D6. Propuesta de columnas por nombre

- **Decisión**: se normaliza el nombre (minúsculas, sin tildes ni espacios al borde) y se busca la
  primera columna que contenga alguna de estas raíces, en este orden de prioridad:
  - fecha: `fecha`, `date`, `dia`;
  - producto: `producto`, `descripcion`, `articulo`, `item`, `product`, `nombre`;
  - cantidad: `cantidad`, `unidades`, `cant`, `qty`, `kilos`, `kg`;
  - local: `local`, `sucursal`, `tienda`, `store`;
  - categoría: `categoria`, `familia`, `linea`, `category`.

  Una columna se asigna a un solo dato. Nada que se llame `monto`, `total` o `precio` se propone
  como cantidad.
- **Por qué**: cubre las cajas comunes y el formato de la demo; la IA llega en la spec 005.
- **Alternativas**: mirar los valores (fechas, números) además del nombre; queda para la 005.

## D7. Revisión: módulo puro `ventas/revision.py`

- **Decisión**: recibe la tabla leída, la asignación, los locales de la empresa y la fecha de hoy
  (hora de Chile), y devuelve las líneas válidas sumadas por día, local y producto, los problemas
  por línea con su número de fila (fila 2 = primera línea de datos, como la ve una planilla), el
  resumen y el veredicto (RF-012 a RF-015, RN-006). El orden es:
  1. repetidas: idénticas en todas las columnas del archivo original (RF-012);
  2. problemas de cada línea (RF-013), en el orden de la spec; una línea cuenta en su primer
     problema;
  3. suma por día, local y producto;
  4. resumen y veredicto.
- **Por qué**: las mismas funciones sirven para el archivo de historia y el del cierre (RF-034),
  cambiando solo los umbrales.

## D8. Qué se guarda y cuándo se borra el archivo original

- **Decisión**: el archivo subido se guarda en `backend/media/originales/` con un nombre aleatorio
  y se borra al dar el veredicto, al reemplazarlo o, si se abandona, en la siguiente subida o
  consulta del panel de esa empresa después de 24 horas, y con un comando
  `python manage.py borrar_originales` para correr a mano o programado (RF-048). La limpieza es
  de todas las empresas y corre como máximo una vez por hora, desde un middleware que guarda en
  memoria la hora de la última limpieza (SC-005).
  - Aprobado: se guardan las ventas sumadas (`Venta`) y las líneas con problemas con su fila y
    solo las columnas confirmadas (`LineaProblema`).
  - Rechazado: solo el resumen y un ejemplo por problema, en JSON en el `ArchivoVentas`.
- **Por qué**: cumple el principio VIII sin un proceso aparte (D10).
- **Alternativas**: guardar el archivo en memoria entre pasos (se pierde si el servidor se
  reinicia); Celery Beat para borrar (descartado en D10).

## D9. Historia de ventas en la base de datos

- **Decisión**: `Venta(empresa, local, producto, fecha, cantidad)`, una fila por día con venta, y
  también las filas en 0 que deja un cierre (RF-039). Para el motor se arma un `DataFrame` con
  `fecha, local, producto, categoria, cantidad` de los productos que entran (RF-019).
- **Rango completo (RN-015)**: si los productos que entran no tienen fila en la primera o en la
  última fecha de la historia, se agrega una fila en 0 a uno de ellos en esa fecha. El motor toma
  la primera venta de un producto como su primer día con venta mayor que 0, así que esas filas no
  cambian la historia de nadie. Las combinaciones en 0 que informa el resultado se corrigen
  restando esas filas agregadas, en el número y en el texto del supuesto, que se vuelve a armar.
- **Orden**: con los productos como texto, el orden «por producto» de la spec 002 es alfabético
  («860», «116», …, «44»); la producción guarda el orden que da el motor.
- **Por qué**: así el motor recibe la tabla de la spec 003 sin cambios, y la prueba de igualdad
  (SC-002) compara con `generico.sugerir` sobre esa misma tabla.
- **Productos como texto**: la app lee los códigos de producto, local y categoría como texto
  («280»), y la medición de `docs/mejora-por-tienda.md` usó números. Se comprobó con la tienda de
  la demo: mejora 0,2009 en los dos casos y las 33 filas iguales (`medido`, 2026-12-07).
- **Alternativas**: pasarle al motor un rango de fechas (cambiaría `generico.py`).

## D10. Motor en un hilo, una corrida activa por empresa

- **Decisión**:
  - `Corrida` con estado `en cola`, `aprendiendo`, `listo` o `falló`. Una restricción única
    condicional de la base (`UniqueConstraint(empresa, condition=estado in (en cola,
    aprendiendo))`) impide dos corridas activas: el segundo intento choca y recibe la corrida en
    curso (RF-021).
  - La corrida se lanza con `transaction.on_commit` en un `threading.Thread` de tipo daemon.
  - **A medias**: cada proceso del servidor genera un identificador al arrancar y lo guarda en
    las corridas que lanza. Una corrida activa con otro identificador quedó de un proceso que ya
    no existe (por ejemplo, el servidor se reinició) y se marca «falló». También se marca así una
    activa con más de 10 minutos (el motor tarda menos de 1 minuto con la demo, SC-006). Las dos
    revisiones se hacen al consultar la corrida y al lanzar otra, así que un cierre después de
    reiniciar no queda esperando.
  - **Pruebas y `on_commit`**: dentro de un `TestCase` las funciones de `on_commit` no se
    ejecutan solas. Las pruebas usan `captureOnCommitCallbacks(execute=True)`, y la que mide el
    hilo real (SC-006) usa `TransactionTestCase`, porque otro hilo no ve los datos de una
    transacción sin confirmar.
  - **Pruebas**: con `JUSTO_MOTOR_EN_HILO = False` el motor corre en el mismo hilo, sin esperas.
  - **Cuenta borrada a mitad de corrida**: al guardar, la corrida ya no existe; el hilo lo detecta
    y no guarda nada (RF-046).
- **Por qué**: cumple RF-020 y RF-021 sin Celery ni Redis (principio I). La restricción de la base
  es la forma atómica de «solo una a la vez» en SQLite.
- **Alternativas**: Celery con Redis (dos servicios más para una corrida de 30 s); correr el motor
  dentro de la petición (la página queda colgada 30 s y el servidor de desarrollo se bloquea).

## D11. SQLite con WAL

- **Decisión**: `backend/db.sqlite3`, con `init_command` que activa `journal_mode=WAL` y
  `transaction_mode = "IMMEDIATE"`, para que el hilo del motor escriba mientras otras peticiones
  leen.
- **Por qué**: un archivo, sin servidor; alcanza para la demo y para un piloto chico.

## D12. Cantidad propuesta (RN-003) y comparaciones (RN-008)

- **Decisión**: `Empresa.vende_en_unidades` se fija al aprobar el archivo: es verdadero si todas
  las ventas guardadas (ya sumadas por día, RN-003) son enteras. Con la razón crítica del escenario (`nucleo.razon_critica`):
  mayor que 0,5 → hacia arriba (`ceil`) del valor con 1 decimal; menor que 0,5 → hacia abajo
  (`floor`); igual → al más cercano con la mitad hacia arriba. Panadería da 0,6 (arriba) y frutas
  0,3 (abajo). Las comparaciones del cierre redondean con `Decimal` y `ROUND_HALF_UP`, no con
  `round` de Python (que redondea la mitad al par).

## D13. Reglas del cierre en un módulo puro `jornadas/reglas.py`

- **Decisión**: funciones sin Django para el estado de un producto (RN-009), quién acertó
  (RN-010), lo que sobró y la cantidad propuesta. Se prueban con números a mano.
- **Por qué**: son las reglas con más casos borde, y separadas de la base se prueban todas.

## D14. Producción del día y su relación con las corridas

- **Decisión**:
  - **Producción**: `Produccion(empresa, fecha, corrida, estado)`, con estado pendiente, aprobada
    o cerrada. Una corrida lista crea o reemplaza la producción de su fecha mientras esa
    producción no tenga ninguna fila aprobada.
  - **Filas**: las 9 columnas de la spec 002 se guardan como vienen del motor, en JSON, para que
    la API las devuelva igual que `generico.sugerir` (SC-002).
  - **Fechas**: la fecha de la producción es la de la corrida (`Resultado.manana`), que es el día
    siguiente a la última fecha de la historia (RN-001).

## D15. Planilla CSV de la producción

- **Decisión**: la codificación de `produccion/exportar.py` (UTF-8 con BOM, «;» y coma decimal,
  que `celda` aplica solo a `float`; por eso las cantidades se guardan como número de punto
  flotante). La usan las tres descargas, cada una con sus columnas:
  - **planilla**: las columnas de abajo;
  - **líneas con problemas**: `fila` más las columnas asignadas, como venían;
  - **historia**: `fecha;local;producto;categoria;cantidad;origen`.

  Columnas de la planilla:
  Local, Producto, Categoría, Cantidad aprobada, Cantidad sugerida (estimado), Motivo
  del cambio, Aprobada por y Aprobada a las. Solo las filas aprobadas (RF-031).
- **Por qué**: ya está probado que se abre bien en una planilla configurada para Chile.

## D16. Pruebas

- **Decisión**:
  - **Módulos puros** (`lectura`, `revision`, `reglas`): pruebas con tablas armadas a mano.
  - **Archivos chilenos** (SC-003): se generan en la prueba desde `tienda_demo.csv` (CSV con «;»
    y coma decimal en Latin-1, con BOM, fechas con «/» y un `.xlsx` hecho con `openpyxl`), porque
    `.gitignore` no deja subir CSV ni Excel.
  - **API**: `APIClient` de DRF, con dos cuentas para la privacidad.
  - **Recorrido de la demo** (SC-001): una prueba que hace todo el camino con `tienda_demo.csv` y
    `dia_2024-06-26.csv`. Si `salida/ejemplo/` no existe, la prueba falla con el mensaje de cómo
    generarla (como en la spec 003, D10).
  - **Cómo se corren**: `python manage.py test` desde `backend/`; las 76 de antes siguen con
    `python -m unittest` desde la raíz.
- **Por qué**: igual que en las specs anteriores, las pruebas usan datos reales y no se saltan en
  silencio.
