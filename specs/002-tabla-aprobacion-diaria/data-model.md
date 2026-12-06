# Data Model: Tabla diaria de aprobación de cantidades

Las entidades salen de la spec (Key Entities). Los campos internos nombran lo que entrega el motor
copiado (`produccion/nucleo.py`, `produccion/cliente_a.py`).

## Pedido

| Campo | Tipo | Validación |
|---|---|---|
| tienda | entero | una de las 40 tiendas de la muestra (spec 001, RO-001); si no, RF-012 |
| dia | fecha | entre 2024-06-26 y 2024-07-02 (research D4); si no, RF-012 |
| escenario | clave | `frutas`, `panaderia` o `panaderia-recupera` → los tres escenarios de la celda 45; obligatorio |

## Resultado del motor (por serie, para el día *d*)

Sale de una sola corrida que reproduce las celdas 5 a 48 y 63 del notebook. No se guarda en disco.

| Campo | Origen en el notebook | Uso |
|---|---|---|
| store_id, product_id, first_category_id | `series` (celda 10) | identificar la fila |
| clase | `clase_final` (celda 48) | elegir el modelo |
| eleccion | `eleccion_final` (celda 48) | origen «motor» o «método del dueño» |
| por_encargo | `encargo_final` (celda 48) | RN-003 |
| pronostico | `F_final[:, d]` (celda 48) | la explicación |
| cantidad_motor | `cantidad_a_producir(F_final, F_sel, …, rc)[:, d]` (celdas 46 y 64) | la cantidad sugerida |
| venta_dueno | `pron_final['dueno'][:, d]` = venta de *d* − 7 (celda 29) | lo que haría el dueño |
| quiebre_ref | `~ok[:, d − 7]` (celda 23) | caso límite «se acabó la semana pasada» |
| dias_historia | días con registro antes de *d* | RN-004 |
| problemas | conteo de días antes de *d* con descuento > 1 o = 0 (celda 13) | RF-008 |

## Fila de la tabla (salida)

Campos y orden según RF-003. Reglas:

| Columna | Valor |
|---|---|
| Producto | `product_id` |
| Categoría | `first_category_id` |
| Por encargo | «sí» si `por_encargo`, si no, vacío |
| Problema de datos | «Descuento anómalo en N días (medido)» («en 1 día» si N = 1) si `problemas` > 0, si no, vacío |
| Origen de la sugerencia | ver la máquina de estados |
| Cantidad sugerida (estimado) | según el origen; un decimal; ≥ 0 |
| Lo que haría el dueño (medido) | `venta_dueno`, un decimal; vacío si no hay registro |
| Explicación | RN-006; 160 caracteres o menos |
| Decisión | siempre vacío |

### Origen de la sugerencia (se evalúa en este orden)

```text
por_encargo                         → «sin sugerencia»        sugerida = vacío
dias_historia < 56                  → «historia insuficiente» sugerida = dueño (vacío si no hay)
eleccion == 'dueno'                 → «método del dueño»      sugerida = dueño
si no                               → «motor»                 sugerida = cantidad_motor
```

`problemas` no cambia el origen: solo agrega el aviso (RN-005).

### Orden de las filas (RN-010)

Clave: (sin problema de datos, sin «por encargo», producto). Primero los productos con problema
de datos, luego los «por encargo» y luego el resto.

## Encabezado (RF-004)

| Clave | Ejemplo |
|---|---|
| Tienda | 57 |
| Día a producir | 2024-06-26 |
| Ventas usadas hasta | 2024-06-25 |
| Modelo entrenado con datos hasta | 2024-06-25 |
| Supuesto | El feriado, la promoción y el descuento del día se conocen de antemano. |
| Escenario de costos (supuesto) | Panadería: margen 60 %, lo que sobra se bota |
| Generada el | fecha y hora de generación |
| Unidades | escala de los datos de origen, no unidades enteras |
| Cómo decidir | escriba «ok» para aprobar o un número para producir otra cantidad |
