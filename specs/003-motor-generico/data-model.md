# Data Model: Motor genérico

## Tabla de ventas (entrada)

Una fila por local, producto y día. Columnas en [contracts/tabla-ventas.md](contracts/tabla-ventas.md).

- **Validación**: fecha, producto y cantidad no vacíos; cantidad ≥ 0; sin filas repetidas para el
  mismo local, producto y día. La tabla ya viene revisada (spec 004); si no cumple, el módulo
  avisa con un error y no sugiere.

## Planificado para mañana (entrada opcional)

Una fila por local y producto, con descuento, feriado y promoción del día sugerido. Solo se usa
una columna si también viene en la tabla de ventas.

## Resultado (salida)

| Campo | Qué es | Etiqueta |
|---|---|---|
| `franja` | `no alcanza`, `metodo del dueno` o `motor` | — |
| `semanas_historia` | semanas de ventas del negocio | medido |
| `semanas_faltantes` | semanas que faltan para 13 (0 si ya llega) | medido |
| `manana` | día sugerido: el siguiente a la última fecha con ventas | — |
| `escenario` | uno de los 3 escenarios de costos | supuesto |
| `quiebres_corregidos` | si se corrigieron quiebres (solo con columnas de stock) | — |
| `filas` | sugerencia de mañana (abajo) | — |
| `diagnostico` | solo en la franja `motor` (abajo) | medido |
| `series` | una por local y producto (abajo) | — |

Con `franja = no alcanza`, `filas`, `diagnostico` y `series` van vacíos.

## Fila de la sugerencia

Las 9 columnas de la spec 002 (RF-003), en su orden, más `Local` al comienzo. Origen, texto,
avisos y orden según RN-002 a RN-010 de la spec 002, salvo la franja del dueño (research D7).

## Diagnóstico

| Campo | Qué es |
|---|---|
| `calibracion`, `evaluacion` | primer y último día de cada periodo |
| `wape_agente`, `wape_dueno`, `mejora` | en los días de evaluación; mejora = 1 − agente / dueño |
| `por_tipo` | por tipo de demanda: series, modelo elegido, WAPE del agente y del dueño |
| `conteo` | cuántas filas por origen: motor, método del dueño, historia insuficiente, por encargo |

## Serie de producto

| Campo | Qué es | Etiqueta |
|---|---|---|
| `local`, `producto` | identificación | — |
| `fechas` | los 56 días de la ventana más mañana | — |
| `venta` | venta por día (vacía en mañana) | medido |
| `agente`, `dueno` | pronósticos en los 56 días y mañana | estimado |

## Estados

No hay estados: cada llamada es independiente y no guarda nada.
