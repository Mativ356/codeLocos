# Implementation Plan: Tabla diaria de aprobación de cantidades

**Branch**: `main` (sin rama propia) | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-tabla-aprobacion-diaria/spec.md`

## Summary

Para una tienda del cliente A, un día de la prueba final y un escenario de costos, un script
genera la tabla de aprobación de la spec 002 y la exporta en un archivo separado por `;` que se
abre en Google Sheets. El motor se copia del notebook a un módulo **sin cambiar su lógica**. Una
prueba de caracterización es la puerta de entrada: debe reproducir las salidas guardadas del
notebook, el pronóstico **y la cantidad**. Si no las reproduce, no se sigue.

## Technical Context

**Language/Version**: Python 3 (el notebook corrió con 3.12.10; el `.venv` local tiene 3.14.4 y
según el README reproduce el notebook)

**Primary Dependencies**: pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1 y pyarrow 26.0.1, según
`requirements.txt`. No se agrega ninguna.

**Storage**: archivos. Entrada: `train.parquet` y `eval.parquet` (no versionados). Salida:
`salida/*.csv` (ignorado por `.gitignore`).

**Testing**: `unittest` de la biblioteca estándar (research D7)

**Target Platform**: el computador del equipo (Linux), por línea de comandos

**Project Type**: módulo de Python más un script de línea de comandos

**Performance Goals**: una tabla en alrededor de 1 minuto (ver «Tiempo estimado»)

**Constraints**: no modificar `notebook/main.ipynb`; no cambiar el comportamiento del motor; no
subir datos; sin red ni credenciales

**Scale/Scope**: 40 tiendas, 2.481 series y 97 días; una tabla por tienda y día, para los 7 días
de la prueba final (research D4)

## Constitution Check

*GATE: pasa antes de la Fase 0 y se revisó de nuevo después de la Fase 1.*

| Principio | Cómo lo cumple el diseño | Cómo se verifica |
|---|---|---|
| I. Simplicidad | Se copia el motor en vez de reescribirlo; un script, sin servicio ni interfaz; sin dependencias nuevas; `unittest` | Revisión: `requirements.txt` no cambia y no hay archivos fuera de la estructura de abajo |
| II. Sin mirar el futuro (constitución 3.0.1) | Se reproduce la corrida de la celda 48, que pronostica cada día con lo que se sabía la noche anterior: lo registrado hasta *d* − 1 (ventas y stock por hora), los datos fijos del producto (categoría), el calendario (día de la semana de *d*) y lo planificado para *d* (feriado, promoción y descuento) (RO-005, RO-006, RO-015, RO-016 y RO-022). El encabezado muestra las dos fechas de corte y declara el supuesto de que lo planificado se conoce de antemano (RF-004, S-02) | La prueba de caracterización reproduce la celda 48. Se porta la prueba de «no mira el futuro» de la celda 37 (alterar datos desde *d* no cambia la tabla). CA-02 y CA-03 |
| III. La persona decide | La columna «Decisión» se exporta vacía; nada se aplica solo | CA-06 y CA-13 |
| IV. Los datos no se corrigen (constitución 2.0.0) | Un descuento anómalo deja de usarse como campo (el motor lo deja en blanco, RO-008) y la venta de ese día sí se usa, como permite la regla 2.0.0 («si está en otro campo, solo se deja de usar ese campo»). El número de días con el valor descartado se informa en «Problema de datos» (RN-005) | CA-08 y CA-17. La caracterización garantiza que no se agregó ninguna limpieza |
| V. Le gana al dueño o no se usa | Con origen «método del dueño» o «historia insuficiente», sugerida = dueño | CA-09; pruebas de la tabla para RN-002 y RN-004 |
| VI. Cifras honestas | Títulos con «estimado» y «medido»; escenario «supuesto»; aviso de unidades; explicación sin afirmaciones falsas (research D6) | CA-02, CA-04, CA-11 y CA-17 |
| VII. Cero alcance fantasma | No se copia el cliente B, `elegir_por_producto`, el clima ni los gráficos; nada de leer la planilla de vuelta | Revisión de `produccion/nucleo.py` contra la lista de research D1 |
| VIII. Datos con respeto | Sin datos personales; datos y tablas fuera del repositorio; sin secretos ni red | CA-15; `git status` sin `.parquet` ni `.csv`; contrato del script (sin red) |

**Resultado**: pasa. No hay violaciones que justificar.

## Decisiones (resumen; el detalle está en [research.md](research.md))

1. **Copiar el motor a un módulo**: aceptada. Se copian también las celdas que arman los datos, no
   solo las funciones. Las variables globales pasan a constantes del módulo con los mismos
   valores. No se copia lo que la spec 002 no usa (D1).
2. **Prueba de caracterización como puerta**: aceptada y ampliada.
   - **Referencia corregida**: los WAPE 0,389 y 0,282 vienen de la celda 48 (tabla «Prueba final»
     de la spec 001), no de RO-R01.
   - **Cantidad incluida**: también se comparan las cifras de la celda 49, porque la tabla muestra
     cantidades y no WAPE.
   - **Sin datos falla**: si faltan los datos, la prueba falla, no se salta (D2).
3. **Script, archivo separado por comas y Google Sheets**: aceptada, con UTF-8 con BOM, separador
   `;` y coma decimal, para que una hoja configurada para Chile reconozca los números. Ese formato
   es un riesgo `supuesto` que se verifica a mano (D3).
4. **Días y tiendas válidos**: solo las 40 tiendas y los 7 días de la prueba final. Se corre el
   motor completo y se filtra (D4).
5. **El backtest empieza en `INICIO_CAL`**, como en el notebook, para no cambiar los parámetros de
   Holt-Winters (D5).
6. **La explicación separa la dirección del colchón y el costo**, para no decir algo falso (D6).

## Project Structure

### Documentation (this feature)

```text
specs/002-tabla-aprobacion-diaria/
├── spec.md
├── plan.md              # este archivo
├── research.md          # Fase 0
├── data-model.md        # Fase 1
├── quickstart.md        # Fase 1
├── contracts/
│   ├── cli.md           # contrato del script
│   └── tabla-csv.md     # contrato del archivo exportado
├── checklists/requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks; no se crea aquí)
```

### Source Code (repository root)

```text
produccion/
├── __init__.py
├── nucleo.py          # COPIA del notebook sin cambios de lógica; cada función cita su celda.
│                      #   Constantes (celda 3), dueno/promedio_4 (29), holt_winters (31), tsb (33),
│                      #   modelo_global (35), clasificar_demanda (21), corregir_quiebres (23),
│                      #   wape/pronosticar_todos (39), wape_por_serie/elegir_por_tipo/combinar/
│                      #   marcar_por_encargo (42), ESCENARIOS/razon_critica (45), cantidad_a_producir (46)
├── cliente_a.py       # COPIA del código suelto: carga (5), matrices (10), auditoría A (13–14),
│                      #   perfil y corrección (23), extras (39), corrida de la prueba final (48)
│                      #   → resultado del motor por serie (data-model.md)
├── tabla.py           # NUEVO: reglas RN-002 a RN-011 → filas, explicación y orden
└── exportar.py        # NUEVO: encabezado y archivo según contracts/tabla-csv.md
generar_tabla.py       # NUEVO: script según contracts/cli.md
tests/
├── __init__.py
├── test_caracterizacion.py  # puerta: celdas 10, 21, 23, 48 y 49; además la prueba de no mirar el futuro
├── test_tabla.py            # reglas de la tabla con casos inventados, sin datos reales
└── test_exportar.py         # formato del archivo exportado (contracts/tabla-csv.md)
salida/                # se crea al generar; *.csv ya está en .gitignore
```

**Structure Decision**: un solo paquete `produccion/` en la raíz. Separa lo **copiado**
(`nucleo.py` y `cliente_a.py`, que no se tocan salvo para corregir una diferencia de copia) de lo
**nuevo** (`tabla.py` y `exportar.py`). Así, una revisión ve de inmediato si alguien cambió el
motor. El notebook queda igual y sigue siendo la referencia.

## Orden de trabajo y puerta

1. Copiar `nucleo.py` y `cliente_a.py`.
2. Escribir y correr `test_caracterizacion.py`. **Si falla una sola comparación, el plan se
   detiene**: se busca la diferencia de copia. No se ajustan tolerancias ni se toca el notebook.
3. Solo con la puerta en verde: `tabla.py`, `exportar.py`, `generar_tabla.py` y `test_tabla.py`.
4. Validar a mano en Google Sheets según [quickstart.md](quickstart.md).

## Tiempo estimado de ejecución

Todas son cifras `estimado`, a partir de los tiempos medidos en el notebook (celdas 39 y 48) en el
computador donde se corrió. En otro equipo pueden variar.

| Paso | Qué corre | Tiempo |
|---|---|---|
| Carga de las 40 tiendas y preparación | celdas 5, 10 y 23 | ~5 s |
| Backtest de selección (56 días, 5 modelos) | celda 39: 51,7 s medidos | ~52 s |
| Prueba final (7 días) | celda 48: 10,6 s medidos | ~11 s |
| Armar la tabla y exportar | nuevo | < 1 s |
| **Una tabla** | | **~70 s** |
| `test_caracterizacion` | la misma corrida + comparaciones + la prueba de la celda 37 (un pronóstico de un día por modelo, ~2 corridas cortas) | ~1,5 min |
| `test_tabla` | casos inventados | < 5 s |

La corrida completa se repite en cada tabla. No se guarda nada intermedio, para no agregar
complejidad (principio I). Si un día se necesitan las 40 tiendas, se puede agregar una opción para
generar todas en una corrida, pero hoy está fuera de alcance.

## Complexity Tracking

No hay violaciones de la constitución. Hay un riesgo de diseño que se acepta a sabiendas:

| Riesgo | Por qué se acepta | Control |
|---|---|---|
| El código del motor queda duplicado (notebook y `produccion/`) | El notebook no se puede importar ni modificar; copiar es lo más simple | `test_caracterizacion.py` falla si las dos versiones se separan |
| El formato numérico en Google Sheets depende de la configuración regional | Es lo que pidió el usuario (archivo separado por comas, Google Sheets) | CA-01, verificado a mano; alternativa documentada en research D3 |
