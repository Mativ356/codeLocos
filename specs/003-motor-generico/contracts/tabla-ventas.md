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

- Los quiebres se corrigen solo si vienen `dia_completo` y `fraccion_con_stock`. Una fila sin
  dato en esas columnas cuenta como día completo (no se corrige) y se avisa.
- **Sin fila = venta 0** (RN-005): un local, producto y día que no aparece es un día sin venta y
  día completo. Se cuenta y se declara como supuesto.
- `local` y `producto` se usan en su tipo original: los números quedan números (el orden de las
  series depende de eso).
- Si la `categoria` de un producto cambia en la tabla, se usa la de su primera fila y se avisa.
  Una fila sin categoría cuenta como «sin categoría». Con más de 255 categorías (contando «sin
  categoría»), el modelo global va sin categoría y se avisa; la columna «Categoría» de la
  sugerencia sigue mostrando la etiqueta.
- `fecha` puede venir como fecha o como texto `AAAA-MM-DD`; una que no se lee es un error.
- No lleva datos de personas.

## Archivos de ejemplo (`salida/ejemplo/`)

CSV en UTF-8, separador `,`, punto decimal y fechas `AAAA-MM-DD`: el formato que entregaría una
caja o una planilla, para subirlo después a la app.

| Archivo | Columnas |
|---|---|
| `empresa_ejemplo.csv` | todas (40 tiendas, hasta el 25-06-2024) |
| `empresa_ejemplo_manana.csv` | `local`, `producto`, `descuento`, `feriado`, `promo` del 26-06-2024 |
| `mejora_por_tienda.csv` | `local`, `series`, `wape_agente`, `wape_dueno`, `mejora` (medido); también se publica en `docs/mejora-por-tienda.md` |
| `tienda_demo.csv` | `fecha`, `local`, `producto`, `categoria`, `cantidad` (tienda mediana, hasta el 25-06-2024) |
| `dia_AAAA-MM-DD.csv` | las mismas de `tienda_demo.csv`, un archivo por día del 26-06 al 02-07 |
