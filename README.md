# ¿Cuánto producir mañana? · D05 · codeLocos

**Primer Hackathon del Comercio 2026** · Desafío D05 «¿Cuánto producir hoy?» · Equipo codeLocos (`HK26-P-0203-QYD`): José Ignacio Saavedra y Matías Vergara.

Cada noche, una panadería o cualquier negocio que produce perecibles decide cuánto producir para el día siguiente. Si produce de más, bota; si produce de menos, pierde ventas. Lo más común es repetir lo que se vendió el mismo día de la semana pasada.

Este repositorio prueba, **con ventas reales y públicas**, un motor que recomienda cuánto producir de cada producto. El motor recomienda; la persona aprueba o ajusta.

## Resultados principales

Prueba final con 7 días que el modelo nunca vio, en 40 tiendas de productos frescos (2.481 series tienda × producto) de FreshRetailNet-50K:

| | Repetir la semana pasada | Nuestro motor |
|---|---|---|
| Error del pronóstico (WAPE) | 0,389 | **0,282** (27,5 % menos; intervalo 95 %: 25,8 % a 29,1 %) |
| Ganancia, % de la ideal (escenario panadería, margen 60 %, lo que sobra se bota) | 67,5 % | **77,2 %** |
| Demanda no atendida (mismo escenario) | 19,6 % | **12,4 %** |

- **Demanda escondida:** el 45 % de los días el producto se agotó alguna hora. Con quiebres simulados, la corrección baja el error de 32 % a 20 %.
- **Datos sucios:** con Online Retail II, la auditoría detecta anulaciones, duplicados y precios en cero, sin corregirlos, y usa el 96 % de las líneas.
- Los escenarios en plata usan **precios y costos supuestos**: los datos no los traen.
- Ninguna evaluación mira el futuro: se separa por fecha, y una prueba confirma que ningún modelo usa datos posteriores al día que pronostica.

## Cómo verlo y probarlo

1. **Ver los resultados sin instalar nada:** abre [`notebook/main.ipynb`](notebook/main.ipynb) en GitHub. Viene ejecutado, con tablas y gráficos.
2. **Ver los gráficos principales:** [`notebook/grafico_merma_quiebre.png`](notebook/grafico_merma_quiebre.png) y los demás `grafico_*.png` de la misma carpeta.
3. **Ejecutarlo:** descarga los datos (sección «Datos») en la raíz del repositorio, instala con `pip install -r requirements.txt` y ejecuta el notebook completo. Tarda unos 4 minutos; la primera vez convierte el Excel a parquet.

## Tabla diaria de aprobación

Para una tienda y un día, `generar_tabla.py` arma la tabla que una persona revisa en la tarde para decidir cuánto producir mañana: cantidad sugerida, lo que haría el dueño, una explicación corta y una columna «Decisión» vacía. La persona la llena con «ok» o con otra cantidad; la tabla no se lee de vuelta. Los productos «por encargo» van marcados y sin sugerencia, y los que tienen descuentos anómalos llevan un aviso.

```bash
python generar_tabla.py --tienda 57 --dia 2024-06-26 --escenario panaderia
```

- **Tiendas:** las 40 de la muestra del notebook. Si se pide otra, el mensaje lista las válidas.
- **Días:** del 2024-06-26 al 2024-07-02, los 7 de la prueba final.
- **Escenarios de costos:** `frutas`, `panaderia` o `panaderia-recupera`.
- **Salida:** `salida/tabla_<tienda>_<día>.csv` (UTF-8, separador «;» y coma decimal). Se abre en Google Sheets con la configuración regional de Chile.
- Corre el motor completo, así que tarda cerca de un minuto. El motor es una copia de las funciones del notebook en `produccion/`. La prueba `python -m unittest tests.test_caracterizacion` comprueba que da los mismos resultados que el notebook y que la tabla de un día no cambia si se alteran los datos de ese día en adelante.

## Motor genérico: las ventas de cualquier negocio

`produccion/generico.py` corre el mismo motor, sin cambiar ninguna regla, con una tabla de ventas cualquiera: una fila por día y producto, con `fecha`, `producto` y `cantidad` obligatorias y, si las tiene, `local`, `categoria`, columnas de stock, descuento, feriado y promoción. Para el día siguiente a la última fecha de la tabla entrega la misma tabla de la spec 002, un diagnóstico medido (el error del motor contra repetir la semana pasada, en 4 semanas que la elección del modelo no vio) y la serie de cada producto. Cada supuesto que usa queda declarado; por ejemplo, un día sin fila se toma como venta 0 y se cuenta.

- **Historia:** con menos de 14 días no sugiere; de 14 a 89 días sugiere lo mismo que la semana pasada y dice cuántas semanas faltan; desde 90 días corre el motor completo.
- **Igual al notebook:** con FreshRetailNet, el pronóstico y la elección de modelo son idénticos a los del notebook en las 2.481 series, y el diagnóstico da los mismos WAPE de la celda 42.
- **Cada tienda por separado**, sin columnas de stock (como llegaría un negocio): mejora **medida** mínima 8,8 %, mediana 20,1 % y máxima 24,7 % frente a repetir la semana pasada. Es menos que con las 40 tiendas juntas y la corrección de quiebres. La tabla completa está en [`docs/mejora-por-tienda.md`](docs/mejora-por-tienda.md); la demo usa la tienda mediana (768), no la mejor.
- Una tienda tarda menos de 25 segundos.

```bash
python preparar_ejemplo.py      # unos 15 minutos: mide las 40 tiendas y escribe salida/ejemplo/
python -m unittest              # 76 pruebas, unos 7 minutos
```

`preparar_ejemplo.py` escribe en `salida/ejemplo/` la empresa de ejemplo (40 tiendas), la tabla de la tienda de la demo y 7 archivos diarios del 26-06-2024 al 02-07-2024 para cerrar el día; esos archivos no se suben. Especificación: [`specs/003-motor-generico/`](specs/003-motor-generico/spec.md).

## App web (API)

`backend/` es la app web por API (Django y Django REST Framework): lo que una persona hace cada día, de punta a punta, usando el motor genérico sin cambiarlo.

1. **Cuenta y empresa:** se registra, define su rubro y sus locales.
2. **Sus ventas:** sube su historia (CSV o Excel, con formato chileno), confirma qué columna es cada dato (la IA lo propone) y recibe un veredicto: aprobado, aprobado con observaciones o rechazado, con las líneas que no se usan, por qué y un texto corto que lo explica. El archivo original se borra al revisarlo.
3. **Productos:** dice cuáles duran un día (entran al motor) y cuáles varios; la IA propone la duración y la persona confirma.
4. **Aprender:** el motor corre en segundo plano; la demo aprende en unos 12 segundos.
5. **¿Me sirve?:** el diagnóstico medido contra repetir la semana pasada (mejora de 20,1 % en la tienda de la demo).
6. **Producción de mañana:** una fila por producto con la cantidad propuesta. La persona la cambia (con un motivo), aprueba y descarga la planilla.
7. **Cerrar el día:** sube las ventas del día; la app deduce lo que sobró, si se agotó y quién acertó donde hubo cambio, y vuelve a aprender para el día siguiente.
8. **Mis datos:** descarga su historia en CSV, sin redondear, o borra su cuenta con todos sus datos. Ninguna cuenta ve datos de otra.

Cada cifra que entrega la API lleva su etiqueta: **medido**, **estimado** o **supuesto** (principio VI). La producción que entrega es igual, fila por fila, a la del motor genérico con la misma tabla.

```bash
cp backend/.env.example backend/.env    # y poner una clave propia en DJANGO_SECRET_KEY
cd backend
python manage.py migrate
python manage.py runserver              # la API queda en http://127.0.0.1:8000/api/
python manage.py test                   # las pruebas de la app web (necesitan salida/ejemplo/)
```

- **Las rutas y sus respuestas** están en el [contrato](specs/004-api-web/contracts/api.md); el recorrido de la demo, paso a paso, en el [quickstart](specs/004-api-web/quickstart.md).
- **Las pantallas** están en `frontend/` y Django las sirve en la misma dirección: ver «La app» más abajo.
- `backend/.env`, la base de datos y los archivos subidos no se suben al repositorio.

Especificación: [`specs/004-api-web/`](specs/004-api-web/spec.md).

### IA en la revisión del archivo

La IA ayuda en tres pasos de la revisión. **Propone; no decide:** el veredicto, las líneas y las cifras siguen saliendo de las reglas, y lo que propone queda en propuesta hasta que la persona confirma.

| Parte | Qué hace | Si la IA no responde o lo que responde no sirve |
|---|---|---|
| Columnas | Propone qué columna es cada dato, también con encabezados como «Fec. Emisión» o «Glosa» | Las reglas por nombre de la 004 |
| Duración | Propone «1 día» o «varios días» para cada producto, por su nombre, su categoría y el rubro | «1 día», como en la 004 |
| Explicación | Explica el veredicto en un párrafo: qué encontró, qué no se usará y qué cambiar | Los textos de la revisión, juntos |

**La explicación no puede inventar cifras.** Cada número que trae (fechas y meses incluidos) tiene que estar en la revisión, y tiene que nombrar el conteo de cada problema; si no, se descarta y va la de reglas. Toda respuesta lleva su origen (`ia`, `reglas`, `regla` o `persona`) y el texto de la IA va marcado como escrito por IA.

**Qué se manda y a quién.** Solo a Model Studio de Alibaba Cloud (región Singapur), y solo esto:

- **columnas:** los encabezados y hasta 5 valores por columna;
- **duración:** el rubro y el nombre y la categoría de cada producto. Los nombres sin letras (códigos como «116») no se mandan;
- **explicación:** la revisión (veredicto, resumen, motivos, observaciones y problemas con su conteo y un ejemplo).

Nunca el archivo completo, el nombre de la empresa, los locales con sus horarios ni datos de la cuenta. **Las columnas que parecen RUT, correo o teléfono** (la mayoría de sus primeros 20 valores) no se mandan ni se proponen, con o sin IA; es una regla simple y puede dejar pasar formas raras. El registro guarda solo las fichas y el tiempo de cada llamada, nunca lo mandado. Alibaba Cloud declara que no usa los datos de sus clientes para entrenar modelos sin un consentimiento aparte ([aviso de privacidad](https://www.alibabacloud.com/help/en/model-studio/privacy-notice), [política de retención](https://www.alibabacloud.com/help/en/model-studio/data-retention-policy)).

**Configuración** (en `backend/.env`; ver `backend/.env.example`). Sin `DASHSCOPE_API_KEY` la app funciona igual, con las reglas. Con `manage.py test` la IA queda apagada aunque haya clave: las pruebas no salen a la red.

- `IA_MODELO=qwen4-35b-a3b` (sin razonamiento, con `IA_EXTRAS={"enable_thinking": false}`) y `IA_MODELO_RESPALDO=glm-5.4`, que responde si el principal falla en columnas y duración.
- `IA_TIMEOUT` (15 s por llamada), `IA_PARTES` (las partes encendidas; por omisión las tres) e `IA_TANDA` (40 productos por llamada de duración).

**Medición** (`python manage.py medir_ia [--jev]`, 2026-12-07). Cifras **medidas** sobre conjuntos **ilustrativos** escritos por nosotros (`backend/ia/conjuntos/`): 16 juegos de encabezados con trampas, 60 productos de los 5 rubros y 6 revisiones. Los productos de la demo son códigos, así que la duración no se puede medir con ella.

| | Columnas (80 datos) | Duración (60 productos) | Explicación (6 revisiones) | Tiempo típico por llamada |
|---|---|---|---|---|
| Reglas | 57 | 30 (todo en «1 día») | — | — |
| qwen4-35b-a3b | **79** | **57** | **6 pasan la validación** | 1,6 a 2,3 s |
| glm-5.4 | 80 | 54 | 0 (se pasa de 15 s) | 5 a 11 s |
| Jev (Typesafe), umbral 0,8 | — | 48 (42 sin respuesta clara) | — | 0,2 s |

Las tres partes mejoran a las reglas y quedan encendidas. La explicación va sin respaldo porque glm-5.4, que razona, no alcanzó a escribirla en 15 s. Jev quedó fuera: no se usa en la app y solo se le mandaron, al medir, los productos del conjunto ilustrativo. Con la demo, subir tarda 0,04 s (trae los 5 nombres de la plantilla, así que no se pregunta) y revisar unos 3 s; la demo completa gasta unas 500 fichas. El detalle está en [`specs/005-ia-revision/tasks.md`](specs/005-ia-revision/tasks.md).

Especificación: [`specs/005-ia-revision/`](specs/005-ia-revision/spec.md).

### La app: cómo abrirla

`frontend/` son las pantallas del diseño de Figma (React, TypeScript y Tailwind) conectadas a la API: registro, empresa, subir la historia, columnas, veredicto, productos, aprender, producción, cierre del día, resultados y mis datos. **No muestran cifras propias:** cada número sale de la API con su etiqueta (medido, estimado o supuesto). Del diseño se quitaron las funciones que no existen (ingresar con Google, recuperar la contraseña, equipo, configuración, notificaciones) y las cifras de ejemplo.

```bash
cd frontend
npm install
npm run build                           # construye frontend/dist
cd ../backend
python manage.py runserver              # la app queda en http://127.0.0.1:8000/
```

Para la demo, en «Configura tu empresa» el local se llama **768** (como en el archivo), se sube `salida/ejemplo/tienda_demo.csv` y se cierra cada día con `salida/ejemplo/dia_2024-06-26.csv` y los siguientes. Para cambiar las pantallas con recarga automática: `npm run dev` en `frontend/` (puerto 5173, con la API en el 8000).

**Prueba de punta a punta** (`npm run e2e` en `frontend/`, cerca de 1 minuto; la primera vez, `npx playwright install chromium`): construye las pantallas, levanta Django con una base de datos nueva y sin IA, y recorre la demo completa en Chromium: registro, empresa, historia, productos, aprender (mejora medida de 20,1 %), producción del 26-06-2024 con un cambio con motivo, aprobar, cerrar el día, resultados y la producción del 27-06-2024. Otra prueba revisa que no queden las cifras de ejemplo del diseño. Con `JUSTO_CAPTURAS=<carpeta>` guarda una captura de cada pantalla.

Especificación: [`specs/006-frontend/`](specs/006-frontend/spec.md).

## Qué hace el notebook

1. **Auditar** los datos y avisar los errores, sin corregirlos.
2. **Diagnosticar** si alcanza la historia y qué tipo de demanda tiene cada producto (pareja, errática, intermitente o esporádica).
3. **Recuperar la demanda escondida** de los días en que el producto se agotó, usando el perfil de ventas por hora.
4. **Probar cinco modelos** (repetir la semana pasada, promedio de 4 semanas, Holt-Winters, TSB y un modelo global de gradient boosting) y elegir por tipo de demanda; si ninguno gana por al menos 2 %, se queda el método del dueño.
5. **Convertir el pronóstico en una cantidad** según cuánto cuesta que sobre y cuánto que falte (modelo *newsvendor*).
6. **Comprobarlo** con días que el modelo nunca vio, con intervalos de confianza por bootstrap.

## Datos

No se incluyen en el repositorio. Descárgalos y déjalos en la **raíz** del repositorio:

| Archivo | Fuente | Licencia | Dónde |
|---|---|---|---|
| `train.parquet`, `eval.parquet` | FreshRetailNet-50K, Dingdong (Wang et al., 2025) | CC BY 4.0 [confirmar en la página oficial] | https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K (carpeta `data/`) |
| `online_retail_II.xlsx` | Online Retail II (Chen, 2012), UCI Machine Learning Repository | CC BY 4.0 | https://doi.org/10.24432/C5CG6D |

FreshRetailNet-50K son ventas y stock por hora de un supermercado online de productos frescos; Online Retail II es una tienda en línea de artículos de regalo del Reino Unido, y se usa solo para probar la auditoría de datos sucios. **No son datos de panaderías**: la panadería es el ejemplo de uso. No se usan datos de personas: de Online Retail II se borra la columna `Customer ID` al cargarlo.

## Reproducibilidad

Reproducido el 6 de diciembre de 2026 con pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1 y pyarrow 26.0.1. Todos los errores y mejoras coinciden; solo el conteo de productos «por encargo» del cliente B varía levemente entre versiones (425 contra 430 de 1.000).

## Cómo trabajamos: Spec-Driven Development

Usamos GitHub Spec Kit 1.0.8 con Claude Code. Cada etapa tiene su commit:

1. **Constitución** (`.specify/memory/constitution.md`): 8 principios. Va en la versión 4.0.0;
   el registro de enmiendas explica cada cambio.
2. **Especificación inversa** (`specs/001-motor-pronostico-existente/`): el motor del notebook se
   construyó antes de la especificación, así que documentamos lo que hace (38 reglas observadas,
   cada una con su celda).
3. **Nueva funcionalidad, especificación primero** (`specs/002-tabla-aprobacion-diaria/`):
   spec → plan → tareas → 4 pasadas de análisis de consistencia (que obligaron a enmendar la
   constitución) → implementación.
4. **Prueba de caracterización:** el motor copiado a `produccion/` reproduce las cifras del
   notebook; si no coinciden, la implementación se detiene.
5. **Motor genérico** (`specs/003-motor-generico/`): servilleta → spec → plan → tareas → 3 pasadas
   de análisis de consistencia → implementación por fases, con una prueba de igualdad con el
   notebook como puerta.
6. **App web por API** (`specs/004-api-web/`): servilleta → historias de usuario → spec → plan,
   contrato y modelo de datos → tareas con análisis de consistencia → implementación en 11 fases,
   una por historia de usuario. La puerta es una prueba de igualdad: la producción de la API es
   la del motor genérico, fila por fila. Una prueba recorre la demo completa solo con la API y
   revisa que cada cifra lleve su etiqueta.
7. **IA en la revisión** (`specs/005-ia-revision/`): servilleta → spec → plan → tareas →
   implementación por fases con un proveedor falso en las pruebas (sin red) → medición con los
   modelos reales contra las reglas, que decidió qué partes quedan encendidas.

## Herramientas y declaración

- Código: Python, pandas, NumPy, scikit-learn, matplotlib. Holt-Winters y TSB implementados a mano. La app web: Django y Django REST Framework, con SQLite.
- Asistencia de IA: Claude (Anthropic) para investigar, revisar, documentar y escribir código a partir de nuestras especificaciones. Cada especificación la aprobamos nosotros, y el código pasa las pruebas antes de cada commit.
- IA dentro de la app: `qwen4-35b-a3b` y `glm-5.4` en Model Studio de Alibaba Cloud, por su API compatible con OpenAI, llamada con la biblioteca estándar de Python. Jev (`jev-latest`, Typesafe) se midió y no se usa.
- Hecho durante el hackathon. Las librerías y los conjuntos de datos son de terceros, con las licencias indicadas arriba.

## Citas

- Wang, Y., Gu, J., Long, L., Li, X., Shen, L., Fu, Z., Zhou, X. y Jiang, X. (2025). FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail. arXiv:2505.16319. https://arxiv.org/abs/2505.16319
- Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
