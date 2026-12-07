# Servilleta 003 · Motor genérico

## Qué quiero

Hoy el motor solo corre con FreshRetailNet (`cliente_a.py`). Quiero que corra con las ventas de cualquier negocio, sin cambiar el motor: un archivo nuevo, `produccion/generico.py`, que use las funciones de `nucleo.py` tal cual.

## Qué recibe

Una tabla de ventas por día:

- **Obligatorio:** fecha, producto y cantidad.
- **Local:** si no viene, se asume un solo local.
- **Opcional:** categoría, fracción del día con stock, descuento, feriado y promoción. Lo que no viene, no se usa.
- **Productos:** recibe solo los que le pasan. Cuáles entran (por ejemplo, solo los de un día) lo decide quien lo llama.

## Qué entrega

- **Mañana:** el día siguiente a la última fecha de la tabla. Por local y producto entrega el pronóstico, la cantidad según costos y el origen (motor, método del dueño, historia insuficiente o sin sugerencia, que es el «por encargo»). Usa la tabla de la spec 002.
- **Diagnóstico medido:** el error del agente contra repetir la semana pasada. Elige el modelo con 4 semanas y mide en las 4 siguientes.
- **La serie de cada producto:** su venta y sus pronósticos, para verla en la app.

## Reglas

- **Historia de la empresa:**
  - menos de 14 días: no sirve;
  - de 14 a 89 días: todo va con el método del dueño, y se dice cuántas semanas faltan;
  - desde 90 días: motor completo.
  - *Corregido tras el análisis (2026-12-07): decía 13 semanas (91 días); FreshRetailNet tiene 90 días y nunca habría llegado al motor.*
- **Historia de cada producto:** sigue la regla de la spec 002. Con menos de 8 semanas es «historia insuficiente». Los días antes de su primera venta no cuentan.
- **Quiebres:** se corrigen solo si viene la fracción con stock. Con datos del usuario no se corrigen, y se dice.
- **Sin mirar el futuro:** solo usa lo que se sabía la noche anterior (principio II).
- **Costos:** los 3 escenarios que ya existen.

## Pruebas

- **Igual al notebook:** con FreshRetailNet y las mismas entradas, da la misma elección de modelo y el mismo pronóstico del primer día que `cliente_a.py`.
- **Sin mirar el futuro:** cambiar los datos desde mañana en adelante no cambia la sugerencia.
- **Las pruebas de antes:** las 36 siguen pasando.

## Datos de ejemplo, todos reales

- **Empresa de ejemplo:** las 40 tiendas del notebook, pasadas al formato genérico con un script. Su «hoy» es el 25-06-2024.
- **Tienda de la demo:** se corren las 40 tiendas por separado, se publica la distribución de resultados y la demo usa la tienda mediana, no la mejor.
- **Cerrar el día:** 7 archivos diarios, del 26-06 al 02-07, sacados de `eval.parquet`. Los CSV generados no se suben al repo; la tabla de la mejora por tienda (`docs/mejora-por-tienda.md`) sí.

## Fuera de esta spec

- No se toca `nucleo.py`, `cliente_a.py` ni `tabla.py`.
- Nada de Django: eso es la spec 004.
- Nada de LLM: eso es la spec 005.
- No se corrigen quiebres a partir de la hora del agotado: queda para una versión siguiente.
