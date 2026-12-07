# Research: Motor genérico

Decisiones de diseño de la spec 003. Cada una dice qué se eligió, por qué y qué se descartó.
Las celdas son las de `notebook/main.ipynb`, numeradas desde 1.

## D1 · Entrada: una tabla larga y lo planificado para mañana aparte

- **Decisión**: el módulo recibe una tabla con una fila por local, producto y día (columnas en
  [contracts/tabla-ventas.md](contracts/tabla-ventas.md)) y, opcionalmente, lo planificado para
  mañana (descuento, feriado y promoción por local y producto).
- **Por qué**: es la forma en que llegan las ventas de cualquier negocio y la que dejará la
  revisión del archivo de la spec 004. Lo planificado va aparte porque mañana no tiene ventas: si
  fuera en la misma tabla, la última fecha de la tabla dejaría de ser hoy. Mañana es el día
  siguiente a la última fecha de la tabla, aunque ese día solo tenga ceros.
- **Lo planificado es un supuesto** (principio II): si se usa, el resultado lo declara en
  `supuestos`. Si la tabla trae descuento, feriado o promoción y no viene lo de mañana, no se
  exige (un negocio puede no saberlo): la columna de mañana queda vacía, el modelo global la trata
  como desconocida y `supuestos` lo dice.
- **Descartado**: recibir las matrices serie × día ya armadas (obliga a quien llama a conocer el
  motor); leer archivos dentro del módulo (eso es de la spec 004); exigir lo planificado (dejaría
  sin sugerencia a quien no lo sabe); asumir «sin promoción» cuando no viene (sería inventar un
  dato).

## D2 · Matrices iguales a las del cliente A

- **Decisión**: las series son los pares (local, producto) ordenados, con los ids **en su tipo
  original** (enteros quedan enteros: como texto, «10» quedaría antes que «9» y el orden ya no
  sería el del cliente A). Los días van del primero al último de la tabla sin huecos.
- **Sin fila = venta 0** (RN-005 de la spec): en una tabla de ventas, un local, producto y día sin
  fila es un día en que ese producto no se vendió. Ese día cuenta como completo (no hubo un
  quiebre registrado; no se corrige nada). Es un supuesto: el resultado informa cuántas
  combinaciones se asumieron en 0 (`ceros_asumidos`) y lo declara en `supuestos` si son más de 0.
- **Categoría**: la de la primera fila de la serie (la más antigua), como el cliente A, que toma
  la primera tras ordenar por fecha. Si la categoría cambia dentro de una serie, se usa esa y se
  avisa. Una fila sin categoría toma la etiqueta «sin categoría», que cuenta como una más. Se
  guardan dos cosas: la **etiqueta original** en `series` (para la columna «Categoría» de la spec
  002) y los **códigos** de `pd.factorize`, en el orden de las series, para el modelo global. Con
  más de 255 categorías (contando «sin categoría») el modelo global no puede usarlas
  (`max_bins = 255` en sklearn 1.9.1; con 256 lanza error): va sin códigos y se avisa; la columna
  «Categoría» sigue mostrando la etiqueta.
- **Por qué**: con FreshRetailNet (local = `store_id`, producto = `product_id`, todas las filas
  presentes) el orden y los valores quedan idénticos a los del cliente A, condición para RN-002.
- **Descartado**: dejar como faltante el día sin fila (el motor no acepta faltantes en la venta);
  convertir los ids a texto.

## D3 · Mañana con una columna vacía

- **Decisión**: a las matrices se les agrega una columna para mañana con la venta vacía (NaN), y
  se llama a `pronosticar_todos(..., desde=D, hasta=D + 1)`, donde D es el número de días de la
  tabla. En esa columna, `dia_completo` vale verdadero y `fraccion` 1 (ningún modelo las lee;
  solo dan forma a las matrices).
- **Por qué**: revisamos los cinco modelos contra `nucleo.py`. El del dueño lee D − 7; el
  promedio, D − 7 a D − 28; Holt-Winters y TSB anotan el pronóstico de *t* antes de leer la venta
  de *t* (lo que actualizan después con NaN se descarta); el modelo global entrena con
  `range(28, D)` y arma las variables de D con columnas anteriores, más el calendario, lo
  planificado y `quiebres_7d[:, D]`, que sale de `ok[:, D-7:D]`. `corregir_quiebres` deja la
  columna D en NaN sin propagarlo. Si algún modelo leyera la columna de mañana, el resultado
  saldría NaN y la prueba lo detectaría.
- **Cuidado**: todo cálculo sobre la venta que no sea un modelo usa solo las columnas pasadas:
  la clase de demanda se calcula con `venta[:, :INICIO_EVA]` y `venta[:, :D]`, nunca con la matriz
  completa (la columna vacía cambiaría el ADI).
- **Descartado**: rellenar mañana con ceros (un error así pasaría inadvertido).

## D4 · Franjas de historia

- **Decisión**: con menos de 14 días, no alcanza; de 14 a 89 días, método del dueño para todo;
  desde **90 días** (12 semanas y 6 días), motor completo. `DIAS_MOTOR = 90`.
- **Por qué**: el motor necesita como mínimo 85 días: la ventana de elección y medición son 56
  días (celda 19), y el promedio de 4 semanas y TSB necesitan 28 días antes de esa ventana; el
  modelo global, 29 (entrena con `range(28, INICIO_CAL)`; con 84 días ese rango queda vacío y
  `np.vstack` falla). Se elige 90 y no 85 porque **90 es exactamente la configuración que midió
  el notebook** (FreshRetailNet tiene 90 días de entrenamiento; `test_caracterizacion` exige
  `D_TRAIN == 90`): con 90 días las ventanas son las mismas que respaldan la mejora publicada. Con
  85 a 89 días el motor correría, pero el modelo global entrenaría la primera vez con 1 a 5 días,
  una configuración que nunca se midió.
- **Corrección**: la versión anterior decía 91 días («13 semanas»). Con eso la tabla de
  FreshRetailNet hasta el 25-06-2024 caía en la franja del dueño y la demo nunca llegaba al motor
  (hallazgo C1 del análisis).
- **Semanas faltantes**: `ceil((90 − días) / 7)`, 0 desde 90 días. Con 42 días faltan 7 semanas.
- **Descartado**: achicar las ventanas para negocios con poca historia (cambiaría las reglas del
  motor, fuera de alcance); 85 días (sin medición que lo respalde).

## D5 · Motor completo: la misma secuencia del notebook

Con `INICIO_CAL = D − 56` e `INICIO_EVA = D − 28`, en este orden, **sobre copias** de las
matrices (el cliente A deja el descuento en blanco en el mismo arreglo; aquí correr el motor dos
veces con las mismas matrices debe dar lo mismo):

1. **Descuento** (si viene): se marcan y se dejan en blanco los anómalos (celdas 13 y 14, RO-008),
   **también en la columna de mañana**, como hace el cliente A con los días de la prueba final.
2. **Tipo de demanda para el diagnóstico**: con `venta[:, :INICIO_EVA]` (celda 21).
3. **Quiebres** (si vienen día completo y fracción con stock): `corregir_quiebres` con `pasado` =
   días anteriores a `INICIO_EVA` (celda 23). Sin esas columnas, la demanda es la venta y todos los
   días cuentan como completos. Un día sin dato de stock cuenta como completo (no se corrige: sin
   dato no se toca la venta) y se avisa.
4. **Variables extra**: solo las que vienen, **en este orden**: `descuento`, `feriado`, `promo`
   y `quiebres_7d` si vienen las dos columnas de stock (celda 39). El orden importa: el modelo global las
   apila en el orden del diccionario. La categoría según D2; sin categoría, el modelo global va
   sin ella.
5. **Backtest** de los 56 días con `pronosticar_todos(..., INICIO_CAL, D)` (celda 39).
6. **Diagnóstico**: elegir por tipo con los días de calibración y medir el WAPE en los de
   evaluación, para el agente y para el dueño, en total y por tipo (celdas 39, 40 y 42).
7. **Elección final**: tipo con `venta[:, :D]`, elección y «por encargo» en los últimos 28 días,
   y el pronóstico de esos días para el colchón (celda 48).
8. **Mañana**: `pronosticar_todos` con la columna vacía (D3), `combinar` y
   `cantidad_a_producir` (celdas 46 y 48).

- **Salida**: `correr_motor` devuelve, además de un `cliente_a.Corrida` (con `D_TRAIN = D`), el
  pronóstico del backtest (`pron`) y `real_bt` y `valido_bt` completos, que el diagnóstico y las
  series necesitan y `Corrida` no guarda.
- **Por qué**: es exactamente `cliente_a.correr_motor` más el diagnóstico de la celda 42, sin
  cambiar una línea del motor.

## D6 · Por qué el primer día es idéntico al notebook (RN-002)

La celda 48 pronostica los 7 días de la prueba final de una vez (`desde = 90`, `hasta = 97`). El
pronóstico del primer día (`t = 90`) no depende de los días 91 a 96: los cuatro modelos simples
solo leen días anteriores, y el modelo global del bloque que empieza en 90 entrena con los días
28 a 89, igual en los dos casos, con la misma semilla (la parada temprana es determinista con
`random_state` fijo). Con D = 90, `INICIO_CAL` (34) e `INICIO_EVA` (62) son los del cliente A.
Por eso la prueba compara solo el primer día. Los días siguientes no serían iguales a propósito:
en la app la elección se rehace cada noche, y en el notebook queda fija los 7 días.

Condiciones (todas verificadas contra el código en el análisis): mismo orden de series (D2), mismo
orden de extras (D5.4), descuento anómalo en blanco también en mañana (D5.1) y clases sin la
columna de mañana (D3).

## D7 · Franja «método del dueño»: texto propio

- **Decisión**: con 14 a 89 días, cada fila sale con origen **«método del dueño»**, sugerida = lo
  que haría el dueño y el texto `TEXTO_POCA_HISTORIA` = «Menos de 90 días de ventas del negocio:
  se sugiere lo mismo que la semana pasada.». Es una **excepción explícita** a la RN-006 de la
  spec 002, que da a «método del dueño» su propio texto; la tabla y el código de la spec 002 no
  cambian. CA-09 de la spec 002 se sigue cumpliendo (sugerida = lo que haría el dueño).
- **Por qué este origen**: es lo que dicen la servilleta y la HU-3, y es lo que pasa: se usa el
  método del dueño para todo el negocio. «Historia insuficiente» queda reservado, como en la spec
  002, para el producto con menos de 56 días dentro de un negocio que sí corre el motor.
- **Por qué otro texto**: el de la spec 002 para «método del dueño» dice que el sistema no mejora
  lo suficiente, y aquí no se probó. Decir eso sería una cifra sin respaldo (principio VI).
- **Cómo se arman las filas**: con `tabla.armar_filas`, sin copiar nada de `tabla.py`. Cada serie
  entra como `ResultadoSerie(eleccion='dueno', por_encargo=False, dias_historia=HISTORIA_MIN, …)`,
  que da origen «método del dueño», sugerida = dueño, el «Problema de datos» por descuento anómalo
  (principio IV: siempre se informa) y el orden de RN-010. Después solo se reemplaza la
  «Explicación» por `agregar_avisos(TEXTO_POCA_HISTORIA, sin_dueno, problema, quiebre)`, con los
  mismos tres avisos de la fila; el orden no depende de la explicación. «Por encargo» va vacío:
  sin motor no se calcula.
- **Descartado**: origen «historia insuficiente» (choca con el CA-16 de la spec 002, que ata ese
  origen al texto de «menos de ocho semanas»).

## D8 · Historia de cada producto

- **Decisión**: los días de historia de un producto se cuentan desde su primera venta hasta
  mañana (`D − primera_venta`). Un producto sin ninguna venta en la tabla tiene 0 días. Si hace
  una semana el producto aún no se vendía, lo que haría el dueño queda vacío. Para los modelos, los
  días anteriores a la primera venta valen 0, como en el cliente A.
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
- **Fracción con stock en el ejemplo**: el `pasado` del cálculo de la celda 23 son los días
  anteriores a `D − 28` de la tabla que se genera (62 con la tabla hasta el 25-06-2024), como en
  `cliente_a`; si no, la igualdad no se cumple.
- **Tienda mediana**: con 40 tiendas ordenadas de menor a mayor mejora, la de la posición 20
  contando desde 1 (la menor de las dos centrales: entre dos medianas se muestra la menos
  favorable, principio VI).
- **Publicación** (SC-005): la mejora de las 40 tiendas se publica en
  `docs/mejora-por-tienda.md` (cifras agregadas, `medido`, con la cita de FreshRetailNet), que sí
  va al repositorio; el README enlaza ese archivo y muestra mínima, mediana y máxima.
- **Por qué**: todo sale de datos reales y se puede rehacer con un comando. El cálculo de la
  fracción con stock se copia de la celda 23 con su referencia, como hace `cliente_a.py`.
- **Descartado**: subir los archivos generados de datos al repositorio (los datos de terceros se
  descargan).

## D10 · Pruebas con datos reales

- **Decisión**: `tests/test_generico.py` con `unittest`. Todos los casos usan recortes de
  FreshRetailNet; si faltan los datos, la prueba falla, como la de caracterización.
- **Casos**: igualdad con el cliente A (elección y primer día en las 2.481 series y WAPE de
  evaluación del diagnóstico igual a la celda 42); no mirar el futuro (alterar los días desde mañana
  en la tabla de una tienda); las franjas en sus bordes (recortes de 13, 14, 42, 89 y 90 días);
  tabla sin local; producto que empieza tarde; sin fila = venta 0 contado; supuestos declarados;
  sin columnas de stock no hay corrección y se avisa.
