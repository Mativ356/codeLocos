# Quickstart: validar la tabla diaria de aprobación

## Requisitos previos

1. `train.parquet` y `eval.parquet` de FreshRetailNet-50K en la raíz del repositorio (ver la
   sección «Datos» del README). Hoy **no están** en la copia local.
2. El entorno con `requirements.txt` instalado (pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1,
   pyarrow 26.0.1).

## Paso 1 — Puerta: prueba de caracterización (obligatoria)

```bash
python -m unittest tests.test_caracterizacion -v
```

**Esperado**: todas las comparaciones de research.md (D2) pasan. Tarda alrededor de 1 minuto
(`estimado`).

**Si falla una sola comparación, se detiene todo**: no se sigue al paso 2 y se informa qué cifra
difiere. Si falta un archivo de datos, la prueba **falla** (no se salta).

## Paso 2 — Pruebas de la tabla (sin datos reales)

```bash
python -m unittest tests.test_tabla -v
```

**Esperado**: se cumplen las reglas RN-002 a RN-010 sobre casos inventados (`ilustrativo`),
incluidos historia insuficiente, «por encargo» con problema de datos, dueño sin dato,
sugerencia 0,0 y una explicación de más de 160 caracteres. Tarda unos segundos.

## Paso 3 — Generar una tabla real

```bash
python generar_tabla.py --tienda <una de las 40> --dia 2024-06-26 --escenario panaderia
```

Para saber qué tiendas hay, pedir una tienda inválida: el mensaje lista las 40 válidas.

## Paso 4 — Comprobar los CA en Google Sheets (a mano, sin leer código)

Importar `salida/tabla_<tienda>_2024-06-26.csv` (Archivo → Importar → Subir, separador
detectado automáticamente, configuración regional de la hoja: Chile).

| CA | Cómo se mira |
|---|---|
| CA-01 | importado en una hoja configurada para Chile: tildes y ñ correctas; `=SUMA()` sobre la columna de cantidad sugerida da un número |
| CA-02, CA-03 | las primeras 9 filas, en el orden de RF-004: la fila «Supuesto» de lo planificado; «supuesto» en el escenario; «Ventas usadas hasta» y «Modelo entrenado con datos hasta» anteriores al día |
| CA-04 | la fila de títulos tiene las 9 columnas en orden |
| CA-05 | Datos → Limpiar datos → Quitar duplicados en «Producto» no quita ninguna fila |
| CA-06 | filtrar «Decisión» no vacía → 0 filas |
| CA-07 | filtrar «Por encargo» = sí → sugerida vacía y origen «sin sugerencia» |
| CA-08 | filtrar «Problema de datos» no vacío → la explicación contiene «Revisar» |
| CA-09 | filtrar origen «método del dueño» o «historia insuficiente» → sugerida = dueño |
| CA-10 | ordenar las cantidades de menor a mayor → la primera es ≥ 0 |
| CA-11 | columna auxiliar `=LARGO(H…)` → máximo 160; buscar los términos técnicos → 0 |
| CA-12 | recorrer las filas: primero las con problema de datos, luego «por encargo» y luego el resto |
| CA-13 | escribir «ok» y «7,5» en dos filas de «Decisión» → ninguna otra celda cambia |
| CA-14 | 5 productos al azar: comparar «Lo que haría el dueño» con la venta del 2024-06-19 en los datos de origen |
| CA-15 | revisar los títulos: solo hay identificadores de tienda, producto y categoría |
| CA-16 | filtrar origen «historia insuficiente» → el aviso está en la explicación (con estos datos, 0 filas) |
| CA-17 | en «Explicación» y «Problema de datos», cada número va seguido de (medido), (estimado), (supuesto) o (ilustrativo) |

**Si las cantidades se importan como texto** (CA-01 falla): es el riesgo anotado en research.md
(D3). Hay que probar la alternativa antes de seguir.

## Paso 5 — Pedido imposible (RF-012)

```bash
python generar_tabla.py --tienda 99999 --dia 2024-06-26 --escenario panaderia   # tienda fuera de la muestra
python generar_tabla.py --tienda <válida> --dia 2024-07-03 --escenario panaderia # día fuera de rango
```

**Esperado**: código distinto de 0, un mensaje claro y ningún archivo nuevo en `salida/`.
