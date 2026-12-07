---

description: "Tareas del motor genérico"
---

# Tasks: Motor genérico

**Input**: `specs/003-motor-generico/` (plan.md, spec.md, research.md, data-model.md,
contracts/, quickstart.md)

**Prerequisites**: `train.parquet` y `eval.parquet` en la raíz del repositorio (README, «Datos»).

**Tests**: sí. La spec pide la prueba de igualdad con el notebook (RN-002, SC-001), la de no mirar
el futuro (SC-002) y que las pruebas existentes sigan pasando (SC-003). Todas con `unittest` y
datos reales (research D10).

**Organization**: por historia de usuario. US1 = HU-1 (P1), US2 = HU-2 (P1), US3 = HU-3 (P2),
US4 = HU-4 (P2) y US5 = HU-5 (P3).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: tarea en otro archivo que se puede hacer en paralelo con las de al lado: una prueba
  junto a la implementación de su historia o de la siguiente, o un script o documento sin
  dependencias pendientes. Las [P] que van en `tests/test_generico.py` no se escriben en paralelo
  entre sí.
- **[Story]**: US1 a US5

## Reglas para quien implemente (valen para todas las tareas)

- **No modificar** `produccion/nucleo.py`, `produccion/cliente_a.py`, `produccion/tabla.py`,
  `produccion/exportar.py`, `notebook/main.ipynb` ni `requirements.txt`. No agregar dependencias.
- Se **importan** las funciones del motor; no se copian ni se reescriben. Lo único que se copia
  es el cálculo de la fracción con stock de la celda 23, en `preparar_ejemplo.py`, con el
  comentario `# celda 23 del notebook` (research D9).
- Cada paso que repite al notebook lleva el comentario `# celda N del notebook`, como en
  `cliente_a.py`.
- Ninguna función cambia lo que recibe: se trabaja sobre copias.
- Ningún cálculo que no sea un modelo usa la columna de mañana (research D3).
- Si la prueba de igualdad (T008) falla, **se detiene todo** hasta encontrar la diferencia. No se
  ajustan tolerancias.

---

## Phase 1: Setup

**Purpose**: confirmar el punto de partida.

- [x] T001 Correr `python -m unittest` en la raíz y anotar en este archivo cuántas pruebas pasan
  antes de empezar (se esperan 36)
  - **Resultado (2026-12-07)**: 36 pruebas, todas OK, en 69 s.

---

## Phase 2: Foundational — matrices genéricas y puerta de igualdad

**Purpose**: armar las matrices del motor desde una tabla de ventas y demostrar que, con
FreshRetailNet, el motor da lo mismo que el cliente A. Todas las historias dependen de esto.

- [x] T002 Crear `produccion/generico.py` con:
  - las constantes `DIAS_MINIMOS = 14` y `DIAS_MOTOR = 90` (research D4) y
    `TEXTO_POCA_HISTORIA = 'Menos de 90 días de ventas del negocio: se sugiere lo mismo que la semana pasada.'`
    (research D7);
  - `validar(tabla, escenario)`: lanza `ValueError` con un mensaje en español si falta `fecha`,
    `producto` o `cantidad` o alguna fila las trae vacías, si una fecha no se lee con
    `pd.to_datetime`, si hay cantidades negativas o no numéricas, si hay filas repetidas
    para el mismo local, producto y día, o si el escenario no está en `nucleo.CLAVES_ESCENARIO`
    (contracts/modulo.md). No modifica la tabla.
- [x] T003 En `produccion/generico.py`, agregar la clase `Matrices` (dataclass) y
  `armar_matrices(tabla, manana=None)`, con los campos y reglas de data-model.md («Matrices») y
  research D1 a D3:
  - sin columna `local`, todo es un solo local `'local'`;
  - `series`: DataFrame con `local`, `producto` (pares únicos y ordenados, **con los ids en su
    tipo original**, sin convertir a texto) y `categoria` (etiqueta original de la primera fila;
    «sin categoría» si esa fila no la trae; `None` si no viene la columna);
  - `fecha` convertida con `pd.to_datetime` sobre una copia;
  - fechas del primer al último día sin huecos, más una columna para mañana;
  - `venta` (series × días + 1): la cantidad; 0 donde no hay fila (RN-005), contado en
    `ceros_asumidos`; NaN en la columna de mañana;
  - `dia_semana` de todas las fechas, incluida mañana;
  - `primera_venta`: índice del primer día con venta > 0; D si la serie nunca vendió (no usar
    `argmax` sin revisar, que daría 0);
  - `categoria_modelo`: `pd.factorize(series.categoria)`; `None` si no viene o si hay más de 255
    categorías (contando «sin categoría»); aviso si la categoría cambia en alguna serie o si hay
    más de 255;
  - `dia_completo` (booleano) y `fraccion` solo si vienen las dos columnas, si no `None`; sin fila,
    sin dato o en la columna de mañana: verdadero y 1 (aviso si hubo filas sin dato);
  - `descuento`, `feriado` y `promo` solo si vienen; los días sin dato quedan NaN; la columna de
    mañana sale de `manana` (NaN si no viene);
  - `avisos` y `supuestos` de la tabla (data-model.md).
- [x] T004 En `produccion/generico.py`, agregar la clase `Motor` (dataclass: `corrida`, `pron`,
  `real_bt`, `valido_bt`, `INICIO_CAL`, `INICIO_EVA`) y `correr_motor(m: Matrices) -> Motor`, que
  repite `cliente_a.correr_motor` sobre **copias** de las matrices genéricas, en el orden de
  research D5. `corrida` es un `cliente_a.Corrida` con `D_TRAIN = D`:
  - descuento anómalo marcado y dejado en blanco (celdas 13 y 14), solo si viene descuento,
    **incluida la columna de mañana**;
  - `clase_a` con `venta[:, :INICIO_EVA]` (celda 21);
  - demanda: `corregir_quiebres` con `pasado = arange(D + 1) < INICIO_EVA` si vienen
    `dia_completo` y `fraccion` (celda 23); si no, la venta y todos los días completos;
  - extras solo de las columnas que vienen, **en el orden `descuento`, `feriado`, `promo`,
    `quiebres_7d`**, con `quiebres_7d` solo si vienen las dos columnas de stock, calculado para t
    de 7 a D inclusive (celda 39);
  - backtest de 56 días con `pronosticar_todos(..., INICIO_CAL, D, ...)`; `clase_final` con
    `venta[:, :D]`; elección final, «por encargo» y `F_sel` (celdas 39 y 48);
  - mañana con `pronosticar_todos(demanda, venta, D, D + 1, ...)` y `combinar` (research D3).
- [x] T005 [P] Crear `preparar_ejemplo.py` en la raíz con `tabla_freshretailnet(datos, hasta)`:
  carga las 40 tiendas con `cliente_a.cargar` y devuelve la tabla genérica hasta el día `hasta`
  (local = `store_id`, producto = `product_id` como enteros, categoria = `first_category_id`,
  cantidad = `sale_amount`, descuento **original, sin dejar en blanco**, feriado, promo), con
  `dia_completo` y `fraccion_con_stock` calculados como en la celda 23 con `pasado` = días
  anteriores a `D − 28` de la tabla generada (62 hasta el 25-06-2024, como `cliente_a`), y lo
  planificado para el día siguiente (descuento original, feriado, promo). Sin escribir archivos
  todavía.
- [x] T006 Crear `tests/test_generico.py` con la clase `TestIgualdad` (si faltan los datos, la
  prueba falla; no se salta). En `setUpClass`, correr `cliente_a.correr_motor` y
  `generico.correr_motor` con la tabla de T005 hasta el 2024-06-25 y su planificado del 26-06.
- [x] T007 En `TestIgualdad`, comparar en las 2.481 series: orden de las series, `clase_a`,
  `clase_final`, `eleccion_final`, `encargo_final` y `F_sel` iguales (RN-002).
- [x] T008 En `TestIgualdad`, comparar el pronóstico de mañana del genérico con la primera
  columna de `F_final` del cliente A, con `np.testing.assert_array_equal` (SC-001). **PUERTA.**
- [x] T009 [P] En `tests/test_generico.py`, clase `TestEntrada`: un `ValueError` de `validar` por
  cada caso de contracts/modulo.md (incluidos valores vacíos, fecha que no se lee y escenario
  desconocido), usando filas reales de una tienda de FreshRetailNet.

**Checkpoint**: T008 pasa. A partir de aquí las historias se pueden hacer en orden de prioridad.

**Resultado (2026-12-07)**: T008 pasa a la primera: el pronóstico de mañana es idéntico bit a bit
al primer día del cliente A en las 2.481 series, en los 5 modelos y en el combinado. 12 pruebas
nuevas en 98 s.

---

## Phase 3: User Story 1 — Sugerencia de mañana con las ventas de mi negocio (P1) 🎯 MVP

**Goal**: con una tabla de ventas, entregar una fila por local y producto para el día siguiente a
la última fecha de la tabla, con las reglas de la spec 002.

**Independent Test**: tabla de una tienda de FreshRetailNet solo con fecha, producto, categoría y
cantidad → una fila por producto para el 2024-06-26, con las columnas de la spec 002 más `Local`.

- [x] T010 [US1] En `produccion/generico.py`, agregar la clase `Resultado` (dataclass) con los
  campos de data-model.md, y `sugerir(tabla, escenario, manana=None)`: valida (con el escenario),
  arma las matrices, calcula la franja, `dias_historia` y `semanas_faltantes`
  (`ceil((90 − días) / 7)`, 0 desde 90) y, en la franja `motor`, corre el motor.
- [x] T011 [US1] En `produccion/generico.py`, agregar `filas_manana(motor, m, escenario)`: un
  `tabla.ResultadoSerie` por serie, igual que `tabla.extraer` pero con la columna de mañana, y
  `tabla.armar_filas` por local, agregando `Local` como primera columna:
  - `cantidad_motor` con `cantidad_a_producir` y la razón crítica del escenario;
  - `dias_historia = D − primera_venta` (research D8);
  - `venta_dueno` vacía si hace una semana el producto aún no se vendía;
  - `quiebre_ref` desde `dia_completo` de hace una semana si viene; si no, falso;
  - `problemas`: días con descuento anómalo antes de mañana, si viene descuento.
- [x] T012 [US1] En `sugerir`, llenar `quiebres_corregidos` (verdadero solo si vinieron las
  columnas de stock, RF-011), `escenario`, `ceros_asumidos`, `conteo` (contando las filas por
  origen), `supuestos` y `avisos` según data-model.md (RF-015).
- [x] T013 [P] [US1] En `tests/test_generico.py`, clase `TestSugerencia` con la tabla de una
  tienda (la primera de la muestra, solo columnas obligatorias más categoría):
  - mañana = 2024-06-26, franja `motor` y una fila por producto;
  - columnas = `Local` + las 9 de la spec 002, en orden;
  - origen dentro de los cuatro valores de la spec 002 y `conteo` igual al recuento de las filas;
  - `quiebres_corregidos` falso y el aviso de quiebres sin corregir en `avisos`;
  - `supuestos` trae el escenario; con `manana`, también lo planificado; con descuento en la tabla
    y sin `manana`, el supuesto de «desconocido»;
  - `sugerir` no cambia la tabla ni lo planificado que recibe;
  - sin columna `local`, todas las filas tienen el mismo local;
  - RN-005: borrar de la tabla las filas con cantidad 0 da exactamente las mismas `filas` y
    `ceros_asumidos` igual a las filas borradas. La prueba afirma antes sus premisas: ninguna serie
    queda sin filas, el primer y el último día siguen en la tabla y la categoría de la primera fila
    de cada serie no cambia (si no, falla con un mensaje claro; no se salta).
- [x] T013b [P] [US1] En `tests/test_generico.py`, clase `TestAvisos` (RF-015), con la tabla de
  una tienda: cambiar la categoría de una fila que no sea la primera de su serie → aviso de
  categoría que cambia y la columna «Categoría» con la de la primera fila; en la tabla de las 40
  tiendas, usar el producto como categoría (451 distintas, más de 255) → aviso, la sugerencia se
  entrega igual y `categoria_modelo` es `None`; dejar vacío `dia_completo` en algunas
  filas de una tabla con columnas de stock → aviso de días sin dato de stock.
- [x] T014 [P] [US1] En `tests/test_generico.py`, clase `TestSinFuturo` (SC-002, research D3),
  con las matrices de una tienda hasta el 2024-06-25:
  - correr `correr_motor` dos veces **con las mismas `Matrices`**: resultados idénticos y `m` sin
    cambios (no se modifica la entrada);
  - correr con la venta de mañana vacía (NaN) y con valores al azar en esa columna (semilla
    fija): el pronóstico, la cantidad y la elección deben ser idénticos;
  - ningún pronóstico de mañana es NaN.

**Checkpoint**: US1 funciona sola: una tabla cualquiera da la sugerencia de mañana.

**Resultado (2026-12-07)**: 12 pruebas nuevas OK. `filas_dueno` (T019) quedó escrita aquí porque
`sugerir` la llama; sus pruebas son las de la fase 5. Una tienda (82 productos, 90 días) tarda
24,5 s: casi todo es el modelo global, que con menos de 10.000 filas de entrenamiento no usa
parada temprana y hace las 300 iteraciones. No se cambia (sería cambiar el motor); para la spec 004
conviene correr el motor en segundo plano.

---

## Phase 4: User Story 2 — Saber si la app le gana a mi método (P1)

**Goal**: diagnóstico medido igual al del notebook.

**Independent Test**: con la tabla de una tienda, el diagnóstico trae WAPE del agente, del dueño,
la mejora y los periodos, marcados `medido`.

- [x] T015 [US2] En `produccion/generico.py`, agregar `diagnostico(motor, fechas)`, que repite la
  celda 42 con `motor.pron`, `motor.real_bt`, `motor.valido_bt` y `motor.corrida.clase_a`:
  `en_cal = arange(56) < 28`, elección por tipo con los días de calibración y WAPE en los de
  evaluación, en total y por tipo, más las fechas de cada periodo (data-model.md).
- [x] T016 [US2] Conectar `diagnostico` en `sugerir` (`Resultado.diagnostico`, solo en la franja
  `motor`).
- [x] T017 [P] [US2] En `TestIgualdad`, comparar el WAPE de evaluación del agente (0,314) y del
  dueño (0,421) y la mejora (0,254) con la salida guardada de la celda 42 del notebook, redondeados
  a 3 decimales.
- [x] T018 [P] [US2] En `TestSugerencia`, que el diagnóstico tenga mejora = 1 − agente / dueño y
  que el periodo de evaluación termine el 2024-06-25.

**Checkpoint**: US1 y US2 funcionan; el MVP está completo.

**Resultado (2026-12-07)**: el diagnóstico con FreshRetailNet da lo que guarda la celda 42:
WAPE de evaluación del agente 0,314, del dueño 0,421 y mejora 0,254, con el modelo global elegido
en los cuatro tipos. Calibración del 01-05 al 28-05-2024 y evaluación del 29-05 al 25-06-2024.

---

## Phase 5: User Story 3 — Empezar aunque tenga poca historia (P2)

**Goal**: franjas de historia (RF-007 a RF-009).

**Independent Test**: recortes reales de una tienda en los bordes de cada franja.

- [x] T019 [US3] En `sugerir`: con menos de 14 días, franja `no alcanza` y resultado sin filas;
  con 14 a 89, franja `metodo del dueno` y `filas_dueno(m, escenario)`; desde 90, franja `motor`.
  `filas_dueno` usa `tabla.armar_filas` por local, agregando `Local` como primera columna, como
  en T011 (research D7): cada serie como
  `ResultadoSerie(eleccion='dueno', por_encargo=False, dias_historia=HISTORIA_MIN, …)`, con
  `venta_dueno = venta[:, D − 7]` (vacía si el producto aún no se vendía), `quiebre_ref` y
  `problemas` como en T011 y la categoría de `series`; después reemplaza la «Explicación» por
  `agregar_avisos(TEXTO_POCA_HISTORIA, …)` con las tres condiciones recalculadas desde la
  `ResultadoSerie` de ese producto (buscada por producto, porque `armar_filas` reordena): dueño
  vacío, `problemas > 0` y `quiebre_ref`. No se leen del texto anterior: con `TEXTO_DUENO` el
  aviso de quiebre no cabe en 160 caracteres y `armar_filas` lo omite; con `TEXTO_POCA_HISTORIA`
  caben los tres. Sin diagnóstico ni series.
- [x] T020 [P] [US3] En `tests/test_generico.py`, clase `TestFranjas` con recortes reales de una
  tienda (los últimos N días hasta el 2024-06-25): 13 días → `no alcanza`; 14 días → dueño;
  42 días → dueño para todos, con `TEXTO_POCA_HISTORIA` y 7 semanas faltantes; 89 días → dueño y
  1 semana faltante; 90 días → `motor` y 0 semanas faltantes.
- [x] T021 [P] [US3] En `TestFranjas`, producto que empieza tarde: en la tabla de una tienda hasta
  el 2024-06-25, elegir el producto de mayor venta, borrar sus primeros 40 días y comprobar que
  sale «historia insuficiente» con `tabla.TEXTO_HISTORIA` mientras la franja sigue siendo
  `motor`. La prueba afirma antes que, en la corrida modificada, ese producto no quedó «por
  encargo».

**Checkpoint**: un negocio nuevo recibe sugerencia sin inventar mejoras.

**Resultado (2026-12-07)**: 9 pruebas nuevas OK (T020, T021 y T013b, que había quedado pendiente
en la fase 3). Los bordes 13/14/42/89/90 días dan `no alcanza`, dueño (11, 7 y 1 semanas
faltantes) y `motor`. El producto que más vende, sin sus primeros 40 días, sale «historia
insuficiente» y no «por encargo».

---

## Phase 6: User Story 4 — Ver la historia de un producto (P2)

**Goal**: serie por producto (RF-012).

**Independent Test**: para un producto, fechas, venta y pronósticos del mismo largo.

- [x] T022 [US4] En `produccion/generico.py`, agregar `series(motor, m)`: por local y producto,
  los 56 días de la ventana más mañana, la venta (vacía en mañana) y los pronósticos del agente
  (`combinar(motor.pron, eleccion_final)` y `F_final`) y del dueño (`motor.pron['dueno']` y
  `pron_final['dueno']`). Conectarla en `Resultado.series`.
- [x] T023 [P] [US4] En `TestSugerencia`, que cada serie tenga los cuatro arreglos del mismo
  largo (57) y que la venta de mañana esté vacía.

**Resultado (2026-12-07)**: OK. Cada serie va del 01-05 al 26-06-2024 (57 puntos), sin vacíos salvo
la venta de mañana, y el último punto del dueño es la venta de hace una semana.

---

## Phase 7: User Story 5 — Empresa de ejemplo y demo con datos reales (P3)

**Goal**: el script de contracts/script.md.

**Independent Test**: `python preparar_ejemplo.py` escribe los archivos de
contracts/tabla-ventas.md y `docs/mejora-por-tienda.md`, e imprime la mejora mínima, mediana y
máxima.

- [x] T024 [US5] En `preparar_ejemplo.py`, `main()` con `--datos` y `--salida`
  (contracts/script.md): si falta un archivo de datos, mensaje y código distinto de 0 sin escribir
  nada.
- [x] T025 [US5] Escribir `empresa_ejemplo.csv` y `empresa_ejemplo_manana.csv` (todas las
  columnas, 40 tiendas, hasta el 2024-06-25).
- [x] T026 [US5] Medir cada tienda con `sugerir` sobre su tabla con solo fecha, local, producto,
  categoría y cantidad (90 días: franja `motor`); escribir `mejora_por_tienda.csv` y
  `docs/mejora-por-tienda.md` (cifras `medido`, cita de FreshRetailNet, tienda de la demo
  marcada) y elegir la tienda mediana: ordenadas de menor a mayor mejora, la de la posición 20
  contando desde 1 (research D9); se imprime cuál es.
- [x] T027 [US5] Escribir `tienda_demo.csv` y los 7 archivos `dia_AAAA-MM-DD.csv` del 26-06 al
  02-07, con las columnas de contracts/tabla-ventas.md.
- [x] T028 [P] [US5] En `tests/test_generico.py`, clase `TestEjemplo`: cada archivo diario trae
  solo su propia fecha, y `tienda_demo.csv` termina el 2024-06-25. Si los archivos no existen, la
  prueba falla con un mensaje que dice que hay que correr `python preparar_ejemplo.py` (no se
  salta, research D10).

**Resultado (2026-12-07)**: `python preparar_ejemplo.py` corrió las 40 tiendas por separado, sin
columnas de stock (7 a 24 s cada una). Mejora `medido`: mínima 8,8 %, mediana 20,1 % y máxima
24,7 %. La tienda de la demo es la **768** (posición 20 de 40). Con todas las tiendas juntas y la
corrección de quiebres, el notebook mide 25,4 %: corrida sola y sin columnas de stock, una tienda
mejora menos. La tabla completa está en `docs/mejora-por-tienda.md`. T028: 4 pruebas OK.

---

## Phase 8: Polish

- [x] T029 Correr `python -m unittest`: pasan las 36 pruebas anteriores y todas las nuevas
  (SC-003).
- [x] T030 Medir el tiempo de `sugerir` con `tienda_demo.csv` y anotarlo aquí (SC-004).
- [x] T031 [P] Agregar al README una sección «Motor genérico» con cómo correr
  `preparar_ejemplo.py`, la mejora mínima, mediana y máxima de las 40 tiendas (`medido`), la
  tienda de la demo y el enlace a `docs/mejora-por-tienda.md`.
- [x] T032 [P] Marcar la spec 003 como «Hecha» en `specs/README.md`.
- [x] T033 Recorrer quickstart.md completo y anotar el resultado.

**Resultado (2026-12-07)**:
- T029: `python -m unittest`: 76 pruebas OK (36 anteriores y 40 nuevas) en 435 s.
- T030: `sugerir` con `tienda_demo.csv` leído desde el CSV: 17,3 s (SC-004: menos de 30 s).
- T033: quickstart §1 (76 OK), §2 (archivos en `salida/ejemplo/` y `docs/mejora-por-tienda.md`;
  mínima 8,8 %, mediana 20,1 %, máxima 24,7 %; demo = 768) y §3 (franja `motor`, mañana
  2024-06-26, 33 filas con `Local` + las 9 columnas, diagnóstico `medido` con mejora 0,201,
  `quiebres_corregidos` falso con su aviso y el escenario en `supuestos`): todo como se esperaba.

---

## Dependencies & Execution Order

- Phase 1 → Phase 2 (T008 es la puerta) → historias.
- US1 (Phase 3) antes que US2: `sugerir` y `Resultado` son de US1.
- US3, US4 y US5 dependen de US1; US5 usa `sugerir` para medir las tiendas.
- Polish al final.

### Parallel Opportunities

- T005 y T009 en paralelo con T002 a T004 (otros archivos o solo `validar`).
- Las pruebas marcadas [P] de cada historia, en paralelo con la implementación de la siguiente.

## Implementation Strategy

1. **MVP**: Phases 1 a 4 (puerta de igualdad, sugerencia y diagnóstico). Con eso la spec 004 ya
   puede usar el motor.
2. Luego US3 (franjas), US4 (series) y US5 (datos de la demo), en ese orden.
3. Commit al final de cada fase con prefijo `SPEC003:`.
