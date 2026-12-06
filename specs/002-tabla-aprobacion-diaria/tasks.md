---

description: "Tareas de la tabla diaria de aprobación de cantidades"
---

# Tasks: Tabla diaria de aprobación de cantidades

**Input**: `specs/002-tabla-aprobacion-diaria/` (plan.md, spec.md, research.md, data-model.md,
contracts/, quickstart.md)

**Prerequisites**: `train.parquet` y `eval.parquet` en la raíz del repositorio (README, «Datos»).
Hoy no están en la copia local.

**Tests**: sí. El plan los pide: una prueba de caracterización como puerta y pruebas de las
reglas de la tabla, ambas con `unittest`.

**Organization**: por historia de usuario. US1 = HU-1 (P1), US2 = HU-2 (P2) y US3 = HU-3 (P3).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (otro archivo, sin dependencias pendientes)
- **[Story]**: US1, US2 o US3

## Reglas para quien implemente (valen para todas las tareas)

- **No modificar** `notebook/main.ipynb` ni `requirements.txt`. No agregar dependencias.
- En `produccion/nucleo.py` y `produccion/cliente_a.py`, **copiar el código del notebook sin
  cambiar su lógica**. Los números de celda cuentan desde 1 en el orden del archivo, igual que
  en la spec 001. Para leer una celda sin ejecutar nada:
  `python3 -I -c "import json;print(''.join(json.load(open('notebook/main.ipynb'))['cells'][N-1]['source']))"`
- **Único cambio permitido en la copia**: una variable global que la función lee sin recibirla
  pasa a ser parámetro o constante del módulo, con el mismo valor. Cada función copiada lleva un
  comentario `# celda N del notebook`.
- **No copiar** `auditar_ventas`, nada del cliente B, `elegir_por_producto`, clima, Monte Carlo,
  robustez ni gráficos (research D1).

---

## Phase 1: Setup

**Purpose**: estructura del paquete según plan.md

- [ ] T001 Crear `produccion/__init__.py` y `tests/__init__.py` vacíos en la raíz del repositorio
- [ ] T002 [P] Agregar `salida/` a `.gitignore`, debajo de `*.csv`, con el comentario «tablas generadas»

---

## Phase 2: Foundational — motor copiado y puerta de caracterización

**Purpose**: tener el motor importable y demostrar que da lo mismo que el notebook.

**⚠️ PUERTA**: si T009 falla en una sola comparación, **se detiene todo**. Se busca la
diferencia de copia. No se ajustan tolerancias ni se toca el notebook.

- [ ] T003 Crear `produccion/nucleo.py` con las constantes de la celda 3 (`SEMILLA = 42`,
  `N_TIENDAS = 40`, `CAL = 28`, `EVA = 28`, `HISTORIA_MIN = 56`), `CANDIDATOS` y `NOMBRES` de la
  celda 27, y copias literales de:
  - `clasificar_demanda` (celda 21)
  - `dueno` y `promedio_4` (celda 29)
  - `holt_winters` (celda 31)
  - `tsb` (celda 33)
  - `modelo_global` (celda 35; `SEMILLA` como constante del módulo)
- [ ] T004 Agregar a `produccion/nucleo.py`:
  - `corregir_quiebres` (celda 23), con `dia_semana` y `pasado` como parámetros nuevos. Su
    cuerpo queda igual.
  - `wape` y `pronosticar_todos` (celda 39); `pronosticar_todos` recibe `dia_semana` y
    `categoria_a` como parámetros nuevos (antes eran globales)
  - `wape_por_serie`, `elegir_por_tipo` (con `CANDIDATOS` del módulo), `combinar` y
    `marcar_por_encargo` (celda 42)
  - `ESCENARIOS` y `razon_critica` (celda 45)
  - `cantidad_a_producir` (celda 46)

  Agregar también `CLAVES_ESCENARIO = {'frutas': <1.ª clave de ESCENARIOS>, 'panaderia': <2.ª>,
  'panaderia-recupera': <3.ª>}`.
- [ ] T005 Crear `produccion/cliente_a.py` con `cargar(datos: Path)`, que copia las celdas 5 y
  10:
  - Elige las 40 tiendas con `np.random.default_rng(SEMILLA)` sobre las tiendas ordenadas de
    `train.parquet`.
  - Lee `train.parquet` y `eval.parquet` filtrando esas tiendas.
  - Arma `todo`, `series`, `fechas`, `n`, `D` y `D_TRAIN`, y las matrices `venta`,
    `horas_sin_stock`, `descuento`, `feriado`, `promo`, `venta_hora`, `sin_stock_hora` y
    `dia_semana`.
  - Mantiene el `assert` de la celda 10.
  - Si falta un archivo, lanza `FileNotFoundError` con su ruta.
- [ ] T006 En `produccion/cliente_a.py`, crear `correr_motor(datos: Path)`. Devuelve un objeto
  `Corrida` (`dataclass`) y copia en orden:
  - **Auditoría (celdas 13 y 14)**: **antes** de dejar el descuento en blanco, guardar
    `problema_descuento = (descuento > 1) | (descuento == 0)`, una matriz booleana serie × día.
  - **Tramos (celda 19)**: `INICIO_CAL` e `INICIO_EVA`.
  - **Clasificación (celda 21)**: `clase_a = clasificar_demanda(venta[:, :INICIO_EVA])`.
  - **Perfil horario, fracción y corrección (celda 23)**: `ok`, `pasado`, `perfil`, `fraccion` y
    `demanda`.
  - **Extras y categoría (celda 39)**: `quiebres_7d`, `extras_a` y `categoria_a`.
  - **Backtest (celda 39)**: `pron = pronosticar_todos(demanda, venta, INICIO_CAL, D_TRAIN,
    extras_a, dia_semana, categoria_a)`, con la función de `nucleo.py` (T004). Debe empezar en
    `INICIO_CAL` (research D5).
  - **Selección y prueba final (celda 48)**: `clase_final`, `sel`, `pron_sel`,
    `eleccion_final`, `encargo_final` y `F_sel`. Luego
    `pron_final = pronosticar_todos(demanda, venta, D_TRAIN, D, extras_a)` y `F_final`.

  La `Corrida` guarda: `series`, `fechas`, `D_TRAIN`, `venta`, `demanda`, `ok`,
  `problema_descuento`, `clase_a`, `clase_final`, `eleccion_final`, `encargo_final`,
  `pron_final`, `F_final`, `F_sel`, `real_sel = venta[:, INICIO_CAL:D_TRAIN][:, sel]`,
  `valido_sel = ok[:, INICIO_CAL:D_TRAIN][:, sel]` y la lista de tiendas.
- [ ] T007 En `produccion/cliente_a.py`, crear `cantidades(corrida, clave_escenario)`. Devuelve la
  matriz serie × 7 días de
  `cantidad_a_producir(F_final, F_sel, real_sel, valido_sel, razon_critica(*ESCENARIOS[...]))`,
  igual que en la celda 63.
- [ ] T008 Crear `tests/test_caracterizacion.py` (`unittest`). Corre `correr_motor` **una sola
  vez** en `setUpClass`, con los datos de la raíz del repositorio. Si falta un archivo, la prueba
  **falla** (no se salta) con un mensaje que dice cuál. Compara **exacto, redondeando igual que el
  notebook**:
  - **Celda 10**: `n == 2481`, `D == 97` y `D_TRAIN == 90`.
  - **Celda 21**: conteos de `clase_a`: pareja 2203, errática 194, intermitente 60 y esporádica 24.
  - **Celda 23**: `f"{1 - ok[:, :90].mean():.1%}" == "45.2%"` y la demanda escondida da `"27.5%"`.
  - **Celda 48**: WAPE de la prueba final en días completos (`valido = ok[:, 90:]`), con
    `round(x, 3)`:
    - dueño 0.389
    - agente (`F_final`) 0.282
    - global 0.282
    - Holt-Winters 0.338
    - TSB 0.339
    - promedio de 4 semanas 0.367
    - mejora del agente sobre el dueño 0.275
  - **Celda 48**: `eleccion_final` es `'global'` en todas las series. Los conteos de
    `clase_final` son errática 208, esporádica 32, intermitente 39 y pareja 2202. `encargo_final`
    tiene 36 series.
  - **Celda 49**: copiar `simular` y `comparar_politicas` de la celda 46 **dentro del archivo de
    prueba** (no en el paquete). Con `round(x, 1)`, por escenario frutas / panaderia /
    panaderia-recupera:
    - Dueño: merma 19.4 / 19.4 / 19.4; no atendida 19.6 / 19.6 / 19.6; ganancia 35.3 / 67.5 / 74.0
    - Pronóstico del agente: merma 15.4 / 15.4 / 15.4; no atendida 12.2 / 12.2 / 12.2; ganancia 50.4 / 77.1 / 82.4
    - Pronóstico + colchón: merma 8.0 / 15.1 / 20.1; no atendida 24.3 / 12.4 / 8.1; ganancia 60.3 / 77.2 / 84.2
  - **Celda 37**: se porta la prueba de no mirar el futuro. Con `t0 = 50` se alteran `demanda` y
    `venta` desde `t0` con `np.random.default_rng(1).random(...) * 100`. Para los 5 modelos, el
    pronóstico de `t0` no cambia (`np.allclose`).
- [ ] T009 Correr `python -m unittest tests.test_caracterizacion -v`. **Puerta**: todo debe pasar
  (tarda alrededor de 1,5 minutos). Si algo falla, anotar qué cifra difiere y detenerse.

**Checkpoint**: el motor copiado reproduce el notebook. Recién ahora se puede empezar US1.

---

## Phase 3: User Story 1 — Decidir cuánto producir mañana (Priority: P1) 🎯 MVP

**Goal**: el script exporta la tabla de una tienda y un día, con la sugerencia, lo que haría el
dueño, la explicación y la columna «Decisión» vacía.

**Independent Test**: `python generar_tabla.py --tienda <válida> --dia 2024-06-26 --escenario
panaderia`; importar el archivo en Google Sheets y comprobar CA-01 a CA-06, CA-09 a CA-11 y CA-13
a CA-17 (quickstart.md, paso 4).

### Tests for User Story 1

- [ ] T010 [P] [US1] Crear `tests/test_tabla.py` (`unittest`, **sin datos reales**). Usa un
  resultado del motor inventado de 4 a 6 series, rotulado `ilustrativo` en un comentario. Prueba
  `produccion.tabla.armar_filas`:
  - **RN-002**: con `eleccion == 'dueno'`, el origen es «método del dueño» y la sugerida es igual
    al dueño.
  - **RN-004**: con `dias_historia < 56`, el origen es «historia insuficiente», la sugerida es
    igual al dueño y la explicación contiene «Menos de ocho semanas de ventas». Si además no hay dato
    del dueño, las dos cantidades quedan vacías.
  - **RN-006**: ninguna explicación supera 160 caracteres ni contiene WAPE, ADI, CV², cuantil,
    razón crítica, boosting, Holt-Winters, TSB o modelo global (comparación sin distinguir
    mayúsculas).
  - **RN-006 y research D6**: si la cantidad del motor es mayor que el pronóstico, la explicación
    contiene «en este producto el pronóstico suele quedarse corto»; si es menor, «en este
    producto el pronóstico suele pasarse»; si X e Y se muestran iguales con un decimal (por
    ejemplo 12,34 y 12,31 → «12,3»), ninguno de los dos. Con un escenario
    de razón crítica > 0,5 dice «cuesta más que falte»; con < 0,5, «cuesta más que sobre».
  - **RN-006 y CA-17**: la explicación no tiene ningún dígito sin etiqueta. Comprobar con
    `re.findall(r"(?<![\d,])\d+(?:,\d+)?(?![\d,])(?! \((?:medido|estimado|supuesto|ilustrativo)\))", texto)`,
    que debe devolver una lista vacía. Esto incluye los textos de «método del dueño», «sin
    sugerencia» e «historia insuficiente», que no deben tener dígitos.
  - **RN-006, aviso 1 (E1)**: sin dato del dueño, la explicación contiene «Sin venta registrada
    hace una semana.»
  - **RN-006, prioridad (I4)**: con quiebre el día de referencia y una explicación que no deja
    espacio, se omite «La semana pasada se acabó antes de cerrar.»; si hay espacio, se agrega.
  - **RN-007**: las cantidades tienen un decimal y nunca son negativas; una sugerida 0 se muestra
    «0,0», no vacía.
  - **RN-009**: «Decisión» siempre vacía.
  - **RF-002 y CA-05**: no hay productos repetidos.
- [ ] T011 [P] [US1] Crear `tests/test_exportar.py` (`unittest`). Exporta una tabla inventada a una
  carpeta temporal y comprueba:
  - los primeros bytes son el BOM de UTF-8;
  - separador `;` y coma decimal;
  - 9 filas de encabezado `clave;valor` en el orden de contracts/tabla-csv.md (incluida la fila
    «Supuesto;El feriado, la promoción y el descuento del día se conocen de antemano.»), una fila vacía y la
    fila de títulos con las 9 columnas exactas de RF-003;
  - «supuesto» en el escenario, «estimado» y «medido» en los títulos;
  - un texto con `;` o comillas queda bien entre comillas.

### Implementation for User Story 1

- [ ] T012 [US1] Crear `produccion/tabla.py` con `extraer(corrida, tienda, dia, clave_escenario)`.
  Devuelve, por cada serie de la tienda, los campos de «Resultado del motor» de data-model.md
  para el índice `j = fecha − 2024-06-26` (de 0 a 6):
  - `pronostico = F_final[:, j]`
  - `cantidad_motor = cantidades(...)[:, j]`
  - `venta_dueno = pron_final['dueno'][:, j]`
  - `quiebre_ref = ~ok[:, D_TRAIN + j − 7]`
  - `dias_historia`: días con registro antes de *d*
  - `problemas`: suma de `problema_descuento` en los días anteriores a *d*
- [ ] T013 [US1] En `produccion/tabla.py`, crear `armar_filas(resultado, nombre_escenario)` con las
  columnas de RF-003 en orden. El origen se evalúa en este orden exacto (data-model.md):
  `por_encargo → «sin sugerencia»`; `dias_historia < 56 → «historia insuficiente»` (sugerida =
  dueño); `eleccion == 'dueno' → «método del dueño»` (sugerida = dueño); si no, `«motor»`
  (sugerida = `cantidad_motor`).
  - **Cantidades**: `max(0, x)` y un decimal; vacío si no hay dato.
  - **«Decisión»**: vacía.
  - **Explicación**: textos literales de spec.md RN-006, «160 caracteres o menos». X e Y con un
    decimal y coma.
    - motor: `f"Venta esperada {X} (estimado), sugerida {Y} (estimado): en este producto el
      pronóstico suele {tramo}; cuesta más que {costo}."`, con:
      - `ajuste = round(cantidad_motor, 1) − round(pronostico, 1)`, sobre los valores ya
        redondeados a un decimal, tal como se muestran;
      - `tramo` = «quedarse corto» si `ajuste > 0` y «pasarse» si `ajuste < 0`. Si `ajuste == 0`,
        se omite «en este producto el pronóstico suele {tramo}; » y queda «…(estimado): cuesta
        más que {costo}.»;
      - `costo` = «falte» si la razón crítica del escenario es > 0,5; si no, «sobre».
    - método del dueño: «El sistema no mejora lo suficiente en este producto; se sugiere lo mismo
      que la semana pasada.»
    - historia insuficiente: «Menos de ocho semanas de ventas: se sugiere lo mismo que la semana
      pasada.»
    - Avisos al final, en este orden (función `agregar_avisos(texto, sin_dueno, problema,
      quiebre)`):
      1. si no hay dato del dueño: « Sin venta registrada hace una semana.»;
      2. si hay problema de datos: « Revisar datos.» (se activa en US3; aquí el parámetro llega en
         falso);
      3. si `quiebre_ref`: « La semana pasada se acabó antes de cerrar.», solo si el total queda
         en 160 caracteres o menos.
  - En esta fase, «Por encargo» y «Problema de datos» quedan vacíos (se llenan en US2 y US3).
- [ ] T014 [US1] Crear `produccion/exportar.py` con `exportar(filas, encabezado, carpeta)`. Escribe
  `tabla_<tienda>_<AAAA-MM-DD>.csv` según contracts/tabla-csv.md: UTF-8 con BOM, `;`, coma
  decimal, las 9 filas de encabezado de data-model.md, una fila vacía y luego la tabla. Devuelve
  la ruta.
- [ ] T015 [US1] Crear `generar_tabla.py` en la raíz según contracts/cli.md: `argparse` con
  `--tienda`, `--dia`, `--escenario` (`frutas` · `panaderia` · `panaderia-recupera`), `--datos`
  (por defecto, la raíz del repositorio) y `--salida` (por defecto `salida/`).
  - **Validaciones antes de correr el motor** (las que se puedan): día «entre 2024-06-26 y
    2024-07-02» y escenario válido. Después de cargar: tienda «una de las 40 tiendas de la
    muestra» (si no, el mensaje lista las 40).
  - **Pedido imposible**: código de salida 1, mensaje en español y **ningún archivo escrito**
    (RF-012).
  - **Éxito**: imprime la ruta, el número de filas y los conteos «por encargo», «problema de
    datos» e «historia insuficiente».
  - El encabezado lleva: «Ventas usadas hasta» = *d* − 1, «Modelo entrenado con datos hasta» =
    2024-06-25 (research D4) y la fila «Supuesto» con el texto «El feriado, la promoción y el
    descuento del día se conocen de antemano.» (principio II, constitución 3.0.1).
- [ ] T016 [US1] Correr `python -m unittest tests.test_tabla tests.test_exportar -v` y generar
  una tabla real con `generar_tabla.py` para *d* = 2024-06-26.

**Checkpoint**: US1 se puede entregar sola: hay tabla, se abre y se puede decidir.

---

## Phase 4: User Story 2 — Productos «por encargo» (Priority: P2)

**Goal**: los productos que el motor marca «por encargo» se ven marcados y sin sugerencia.

**Independent Test**: en la tabla exportada, filtrar «Por encargo» = «sí» → sugerida vacía y
origen «sin sugerencia» (CA-07).

- [ ] T017 [P] [US2] En `tests/test_tabla.py`, agregar casos: una serie «por encargo» tiene
  «Por encargo» = «sí», sugerida vacía, origen «sin sugerencia» y la explicación «Ventas muy
  irregulares: producir solo lo encargado.». Ninguna serie sin la marca tiene ese origen. Una serie
  «por encargo» que además tiene `dias_historia < 56` sigue con el origen «sin sugerencia», porque
  ese caso se evalúa primero.
- [ ] T018 [US2] En `produccion/tabla.py`, `extraer` lee `encargo_final` y `armar_filas` llena
  «Por encargo» con «sí» o vacío. Se aplica la rama «sin sugerencia» (RN-003).
- [ ] T019 [US2] Correr `python -m unittest tests.test_tabla -v` y regenerar la tabla real.
  Comprobar que la cantidad de filas «por encargo» que imprime el script coincide con las de esa
  tienda en `encargo_final`.

---

## Phase 5: User Story 3 — Productos con datos con problemas (Priority: P3)

**Goal**: los productos con descuento anómalo en su historia se avisan y mantienen su sugerencia.
Las filas que necesitan atención van primero.

**Independent Test**: filtrar «Problema de datos» no vacío → hay cantidad sugerida y la
explicación contiene «Revisar» (CA-08). El orden de las filas sigue RN-010 (CA-12).

- [ ] T020 [P] [US3] En `tests/test_tabla.py`, agregar casos:
  - `problemas = 2` → «Descuento anómalo en 2 días (medido)», sugerida presente (RN-005) y la
    explicación contiene «Revisar datos.» sin pasar de 160 caracteres, incluso con pronóstico y
    sugerida de 7 caracteres (por ejemplo «12345,6»).
  - Con problema de datos y quiebre el día de referencia, cuando no caben los dos avisos, se
    mantiene «Revisar datos.» y se omite el de quiebre (prioridad de RN-006).
  - Una serie «por encargo» con problema → las dos marcas y sugerida vacía.
  - Orden RN-010: primero las con problema de datos, luego las «por encargo» y luego el resto;
    dentro de cada grupo, por producto.
- [ ] T021 [US3] En `produccion/tabla.py`, llenar «Problema de datos» con «Descuento anómalo en N
  días (medido)» si `problemas > 0`, y pasar `problema=True` a `agregar_avisos` (T013), que pone
  « Revisar datos.» antes del aviso de quiebre. El origen no cambia.
- [ ] T022 [US3] En `produccion/tabla.py`, ordenar las filas con la clave `(sin problema de datos,
  sin «por encargo», producto)` (RN-010).
- [ ] T023 [US3] Correr `python -m unittest tests.test_tabla -v` y regenerar la tabla real.

---

## Phase 6: Polish & Cross-Cutting

- [ ] T024 [P] En `tests/test_caracterizacion.py`, agregar una prueba de no mirar el futuro **a
  nivel de tabla**: se copia la `Corrida`, se alteran `venta`, `demanda` y `ok` desde
  `D_TRAIN + j`, se recalcula solo la prueba final y se comprueba que las cantidades del día
  `D_TRAIN + j` no cambian (RN-001).
- [ ] T025 [P] (Documentación; aceptada en el análisis aunque no está en la spec.) Agregar en
  `README.md` una sección «Tabla diaria de aprobación» con el comando de
  quickstart.md (paso 3), qué tiendas y días se pueden pedir, y que la columna «Decisión» la llena
  la persona.
- [ ] T026 Validar a mano en Google Sheets los CA-01 a CA-17 según quickstart.md (paso 4).
  Anotar el resultado de CA-01 (si los números se importan como números con configuración
  regional de Chile) en `specs/002-tabla-aprobacion-diaria/quickstart.md`.
- [ ] T027 Comprobar las garantías:
  - `git diff --exit-code notebook/main.ipynb requirements.txt` no muestra cambios;
  - `git status` no muestra `.parquet` ni `.csv`;
  - el paso 5 de quickstart.md (pedido imposible) no deja ningún archivo en `salida/`.

---

## Dependencies & Execution Order

- **Phase 1** → **Phase 2** → **puerta T009** → Phase 3 (US1) → Phase 4 (US2) y Phase 5 (US3)
  → Phase 6.
- **US2 y US3** tocan el mismo archivo (`produccion/tabla.py`), así que se hacen una después de la
  otra aunque sean independientes en funcionalidad. Cada una se puede entregar por separado sobre
  US1.
- **Dentro de la fase 2**: T003 → T004 → T005 → T006 → T007 → T008 → T009 (todas dependen de la
  anterior).
- **Dentro de US1**: T010 y T011 [P] → T012 → T013 → T014 → T015 → T016.

## Parallel Opportunities

- T002 junto con T001.
- T010 y T011 (archivos de prueba distintos), mientras se escribe T012.
- T017 o T020 (pruebas) mientras se implementa la tarea anterior de su fase.
- T024 y T025 en la fase final.

## Implementation Strategy

1. **MVP = Fases 1, 2 y 3**: el motor copiado pasa la puerta y la tabla se exporta. Ya cumple el
   principio III (la persona decide).
2. **Después**: US2 («por encargo») y luego US3 (problema de datos y orden). Al final de cada una
   se regenera la tabla y se revisa en la planilla.
3. **Si la puerta T009 falla, no se avanza a ninguna historia.**
