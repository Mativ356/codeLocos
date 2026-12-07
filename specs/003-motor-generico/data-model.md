# Data Model: Motor genérico

## Tabla de ventas (entrada)

Una fila por local, producto y día. Columnas en [contracts/tabla-ventas.md](contracts/tabla-ventas.md).

- **Validación**: fecha, producto y cantidad presentes y sin valores vacíos; `fecha` se convierte
  con `pd.to_datetime` sobre una copia (texto `AAAA-MM-DD` o fecha) y una que no se lee es error; cantidad numérica y ≥ 0; sin filas
  repetidas para el mismo local, producto y día; escenario conocido. La tabla ya viene revisada
  (spec 004); si no cumple, el módulo lanza un error y no sugiere.

## Planificado para mañana (entrada opcional)

Una fila por local y producto, con descuento, feriado y promoción del día sugerido. Solo se usa
una columna si también viene en la tabla de ventas. Si se usa, es un supuesto (principio II).

## Matrices (interno)

Lo que `armar_matrices` entrega al motor (research D2 y D3). Todas tienen una fila por serie y
una columna por día, del primero al último de la tabla, más una columna para mañana.

| Campo | Qué es | Sin fila ese día | Columna de mañana |
|---|---|---|---|
| `series` | tabla con `local`, `producto` (ids en su tipo original, ordenados) y `categoria` (etiqueta original de la primera fila, «sin categoría» si falta, o `None` si no viene la columna) | — | — |
| `fechas` | los días, más mañana | — | mañana |
| `venta` | cantidad vendida | 0 (contado en `ceros_asumidos`) | NaN |
| `dia_semana` | 0 = lunes | — | el de mañana |
| `primera_venta` | índice del primer día con venta > 0; D si nunca vendió | — | — |
| `categoria_modelo` | códigos de `pd.factorize` de `series.categoria`, para el modelo global; `None` si no viene o hay más de 255 | — | — |
| `dia_completo`, `fraccion` | solo si vienen las dos columnas; si no, `None` | verdadero y 1 | verdadero y 1 |
| `descuento`, `feriado`, `promo` | solo si vienen | NaN | de `manana`, o NaN |
| `ceros_asumidos` | combinaciones sin fila puestas en 0 | — | — |

Un día con fila pero sin dato en `dia_completo` o `fraccion_con_stock` cuenta como completo (no se
corrige) y se avisa.

## Resultado (salida)

| Campo | Qué es | Etiqueta |
|---|---|---|
| `franja` | `no alcanza`, `metodo del dueno` o `motor` | — |
| `dias_historia` | días de ventas del negocio (del primero al último de la tabla) | medido |
| `semanas_faltantes` | `ceil((90 − dias_historia) / 7)`; 0 desde 90 días | medido |
| `manana` | día sugerido: el siguiente a la última fecha de la tabla | — |
| `escenario` | uno de los 3 escenarios de costos | supuesto |
| `quiebres_corregidos` | si se corrigieron quiebres (solo con columnas de stock) | — |
| `ceros_asumidos` | combinaciones local, producto y día sin fila que se tomaron como venta 0 | medido |
| `supuestos` | lista de textos: cada supuesto que usó la sugerencia (abajo) | supuesto |
| `avisos` | lista de textos: limitaciones de la tabla que el negocio debe saber (abajo) | — |
| `filas` | sugerencia de mañana (abajo) | — |
| `conteo` | cuántas filas por origen: motor, método del dueño, historia insuficiente, sin sugerencia | medido |
| `diagnostico` | solo en la franja `motor` (abajo) | medido |
| `series` | una por local y producto, solo en la franja `motor` (abajo) | — |

Con `franja = no alcanza`, `filas`, `conteo`, `diagnostico` y `series` van vacíos.

**`supuestos`** (cada uno, solo si aplica):
- el escenario de costos elegido;
- lo planificado para mañana (descuento, feriado, promoción), entregado por el negocio;
- la tabla trae descuento, feriado o promoción pero no lo de mañana: el modelo lo trata como
  desconocido;
- `ceros_asumidos` > 0: «sin fila = no se vendió».

**`avisos`** (cada uno, solo si aplica):
- sin columnas de stock: los quiebres no se corrigieron;
- días sin dato de stock que se tomaron como completos;
- series en que la categoría cambia (se usó la primera);
- más de 255 categorías: el modelo global va sin categoría.

## Fila de la sugerencia

Las 9 columnas de la spec 002 (RF-003), en su orden, más `Local` al comienzo. Origen, texto,
avisos y orden según RN-002 a RN-010 de la spec 002, salvo la franja del dueño (research D7:
origen «método del dueño» con `TEXTO_POCA_HISTORIA`).

## Diagnóstico

| Campo | Qué es |
|---|---|
| `calibracion`, `evaluacion` | primer y último día de cada periodo |
| `wape_agente`, `wape_dueno`, `mejora` | en los días de evaluación; mejora = 1 − agente / dueño |
| `por_tipo` | por tipo de demanda: series, modelo elegido, WAPE del agente y del dueño |

## Serie de producto

| Campo | Qué es | Etiqueta |
|---|---|---|
| `local`, `producto` | identificación | — |
| `fechas` | los 56 días de la ventana más mañana (57) | — |
| `venta` | venta por día (vacía en mañana) | medido |
| `agente`, `dueno` | pronósticos en los 56 días y mañana | estimado |

## Estados

No hay estados: cada llamada es independiente y no guarda nada.
