# Research: Motor genérico

Decisiones de diseño de la spec 003. Cada una dice qué se eligió, por qué y qué se descartó.
Las celdas son las de `notebook/main.ipynb`, numeradas desde 1.

## D1 · Entrada: una tabla larga y lo planificado para mañana aparte

- **Decisión**: el módulo recibe una tabla con una fila por local, producto y día (columnas en
  [contracts/tabla-ventas.md](contracts/tabla-ventas.md)) y, opcionalmente, lo planificado para
  mañana (descuento, feriado y promoción por local y producto).
- **Por qué**: es la forma en que llegan las ventas de cualquier negocio y la que dejará la
  revisión del archivo de la spec 004. Lo planificado va aparte porque mañana no tiene ventas: si
  fuera en la misma tabla, la última fecha con ventas dejaría de ser hoy.
- **Descartado**: recibir las matrices serie × día ya armadas (obliga a quien llama a conocer el
  motor); leer archivos dentro del módulo (eso es de la spec 004).

## D2 · Matrices iguales a las del cliente A

- **Decisión**: las series son los pares (local, producto) ordenados; los días van del primero al
  último de la tabla sin huecos; una combinación sin fila vale venta 0. Así se arman las mismas
  matrices que en la celda 10.
- **Por qué**: con FreshRetailNet (local = `store_id`, producto = `product_id`) el orden y los
  valores quedan idénticos a los del cliente A, condición para RN-002.
- **Descartado**: dejar como faltante el día sin fila. El motor no acepta faltantes en la venta, y
  en una tabla de ventas un día sin fila es un día sin venta.

## D3 · Mañana con una columna vacía

- **Decisión**: a las matrices se les agrega una columna para mañana con la venta vacía (NaN), y
  se llama a `pronosticar_todos(..., desde=D, hasta=D + 1)`, donde D es el número de días de la
  tabla.
- **Por qué**: revisamos los cinco modelos. El del dueño lee D − 7; el promedio, D − 7 a D − 28;
  Holt-Winters y TSB anotan el pronóstico de *t* antes de leer la venta de *t*; el modelo global
  entrena con días anteriores a D y arma las variables de D con días anteriores, más el calendario
  y lo planificado de D. Si algún modelo leyera la columna de mañana, el resultado saldría NaN y la
  prueba lo detectaría.
- **Descartado**: rellenar mañana con ceros (un error así pasaría inadvertido).

## D4 · Franjas de historia

- **Decisión**: D < 14 días, no alcanza; de 14 a 90 días, método del dueño para todo; desde 91
  días (13 semanas), motor completo.
- **Por qué**: el motor necesita como mínimo 85 días: la ventana de elección y medición son 56
  días (celda 19), y el promedio de 4 semanas y el modelo global necesitan 28 días antes de esa
  ventana (inicio = 28 en la celda 35). Con 85 días el modelo global entrenaría la primera vez con
  un solo día; 91 da una semana de margen.
- **Descartado**: achicar las ventanas para negocios con poca historia (cambiaría las reglas del
  motor, fuera de alcance).

## D5 · Motor completo: la misma secuencia del notebook

Con `INICIO_CAL = D − 56` e `INICIO_EVA = D − 28`, en este orden:

1. **Descuento** (si viene): se marcan y se dejan en blanco los anómalos (celdas 13 y 14, RO-008).
2. **Tipo de demanda para el diagnóstico**: con la venta hasta `INICIO_EVA` (celda 21).
3. **Quiebres** (si vienen día completo y fracción con stock): `corregir_quiebres` (celda 23).
   Sin esas columnas, la demanda es la venta y todos los días cuentan como completos.
4. **Variables extra**: solo las que vienen (descuento, feriado, promoción) y `quiebres_7d` si
   viene el día completo (celda 39). La categoría se numera con `pd.factorize`; sin categoría, el
   modelo global va sin ella.
5. **Backtest** de los 56 días con `pronosticar_todos` (celda 39).
6. **Diagnóstico**: elegir por tipo con los días de calibración y medir el WAPE en los de
   evaluación, para el agente y para el dueño, en total y por tipo (celdas 39, 40 y 42).
7. **Elección final**: tipo con la venta hasta D, elección y «por encargo» en los últimos 28 días,
   y el pronóstico de esos días para el colchón (celda 48).
8. **Mañana**: `pronosticar_todos` con la columna vacía (D3), `combinar` y
   `cantidad_a_producir` (celdas 46 y 48).

- **Por qué**: es exactamente `cliente_a.correr_motor` más el diagnóstico de la celda 42, sin
  cambiar una línea del motor.

## D6 · Por qué el primer día es idéntico al notebook (RN-002)

La celda 48 pronostica los 7 días de la prueba final de una vez (`desde = 90`, `hasta = 97`). El
pronóstico del primer día (`t = 90`) no depende de los días 91 a 96: los cuatro modelos simples
solo leen días anteriores, y el modelo global del bloque que empieza en 90 entrena con los días
28 a 89, igual en los dos casos, con la misma semilla. Por eso la prueba compara solo el primer
día. Los días siguientes no serían iguales a propósito: en la app la elección se rehace cada
noche, y en el notebook queda fija los 7 días.

## D7 · Franja «método del dueño»: texto propio

- **Decisión**: con 14 a 90 días, cada fila sale con origen «historia insuficiente», sugerida =
  lo que haría el dueño y el texto «Menos de 13 semanas de ventas del negocio: se sugiere lo mismo
  que la semana pasada.» Este texto lo define esta spec; la tabla de la spec 002 no cambia.
- **Por qué**: el texto de la spec 002 para «método del dueño» dice que el sistema no mejora lo
  suficiente, y aquí no se probó. Decir eso sería una cifra sin respaldo (principio VI).

## D8 · Historia de cada producto

- **Decisión**: los días de historia de un producto se cuentan desde su primera venta. Si hace una
  semana el producto aún no se vendía, lo que haría el dueño queda vacío. Para los modelos, los días
  anteriores a la primera venta valen 0, como en el cliente A.
- **Por qué**: cumple RF-010 sin cambiar lo que ven los modelos, lo que mantiene RN-002.
- **Consecuencia**: con FreshRetailNet, algunos productos pueden salir «historia insuficiente» en
  la tabla genérica y no en la del cliente A. RN-002 compara elección y pronóstico, no la fila.

## D9 · Script de datos de ejemplo

- **Decisión**: `preparar_ejemplo.py` en la raíz, junto a `generar_tabla.py`. Lee FreshRetailNet
  y escribe en `salida/ejemplo/` (ya ignorada por git):
  - la tabla de las 40 tiendas en formato genérico, con día completo y fracción con stock calculados
    como en la celda 23, y lo planificado para el 26-06-2024;
  - la mejora de cada tienda corriendo la tabla genérica sin columnas de stock, como la entregaría
    un negocio;
  - la tabla de la tienda mediana, solo con fecha, local, producto, categoría y cantidad;
  - 7 archivos diarios, del 26-06-2024 al 02-07-2024, con las mismas columnas que la tabla de la
    tienda mediana.
- **Por qué**: todo sale de datos reales y se puede rehacer con un comando. El cálculo de la
  fracción con stock se copia de la celda 23 con su referencia, como hace `cliente_a.py`.
- **Descartado**: subir los archivos generados al repositorio (los datos de terceros se descargan).

## D10 · Pruebas con datos reales

- **Decisión**: `tests/test_generico.py` con `unittest`. Todos los casos usan recortes de
  FreshRetailNet; si faltan los datos, la prueba falla, como la de caracterización.
- **Casos**: igualdad con el cliente A (elección y primer día en las 2.481 series y WAPE de
  evaluación del diagnóstico igual a la celda 42); no mirar el futuro (alterar los días desde mañana
  en la tabla de una tienda); las tres franjas (recortes de 10 días, 6 semanas y 13 semanas); tabla
  sin local; producto que empieza tarde; sin columnas de stock no hay corrección y se avisa.
