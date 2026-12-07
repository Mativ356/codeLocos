# Contrato: tabla de ventas

## Columnas

| Columna | Obligatoria | Tipo | Notas |
|---|---|---|---|
| `fecha` | sí | fecha | un día; sin hora |
| `producto` | sí | texto o número | identifica el producto dentro del local |
| `cantidad` | sí | número ≥ 0 | venta del día |
| `local` | no | texto o número | sin la columna, un solo local |
| `categoria` | no | texto o número | la usa el modelo global |
| `dia_completo` | no | sí/no | hubo stock todo el horario de venta |
| `fraccion_con_stock` | no | número entre 0 y 1 | parte de la demanda del día que tuvo stock |
| `descuento` | no | número | como en FreshRetailNet; > 1 o = 0 es anómalo (RO-008) |
| `feriado` | no | 0 o 1 | |
| `promo` | no | 0 o 1 | |

- Los quiebres se corrigen solo si vienen `dia_completo` y `fraccion_con_stock`.
- No lleva datos de personas.

## Archivos de ejemplo (`salida/ejemplo/`)

CSV en UTF-8, separador `,`, punto decimal y fechas `AAAA-MM-DD`: el formato que entregaría una
caja o una planilla, para subirlo después a la app.

| Archivo | Columnas |
|---|---|
| `empresa_ejemplo.csv` | todas (40 tiendas, hasta el 25-06-2024) |
| `empresa_ejemplo_manana.csv` | `local`, `producto`, `descuento`, `feriado`, `promo` del 26-06-2024 |
| `mejora_por_tienda.csv` | `local`, `series`, `wape_agente`, `wape_dueno`, `mejora` (medido) |
| `tienda_demo.csv` | `fecha`, `local`, `producto`, `categoria`, `cantidad` (tienda mediana, hasta el 25-06-2024) |
| `dia_AAAA-MM-DD.csv` | las mismas de `tienda_demo.csv`, un archivo por día del 26-06 al 02-07 |
