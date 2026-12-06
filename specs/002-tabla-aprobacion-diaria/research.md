# Research: Tabla diaria de aprobación de cantidades

Decisiones técnicas de la Fase 0. Las tres primeras son las que pidió evaluar el usuario; las
demás resuelven dudas que aparecieron al leer el notebook.

## D1. Llevar el motor a un módulo, copiado sin cambiar su lógica

**Decision**: aceptada, con dos precisiones.

1. **No basta con copiar las funciones**: también hay que copiar el código suelto de las celdas
   que arma los datos. El resultado depende de él: la carga de las 40 tiendas (celda 5), las
   matrices (celda 10), dejar en blanco los descuentos anómalos (celda 14), el perfil horario y la
   corrección de quiebres (celda 23), `quiebres_7d` y los extras (celda 39) y la corrida de la
   prueba final (celda 48).
2. **Hay variables globales**: varias funciones las leen sin recibirlas. `corregir_quiebres`
   usa `dia_semana` y `pasado`, `modelo_global` usa `SEMILLA` y `elegir_por_tipo` usa
   `CANDIDATOS`. El único cambio permitido es volverlas constantes del módulo o parámetros, con
   los mismos valores. Ningún cálculo, umbral ni orden de operaciones cambia.

**Rationale**: el notebook no se puede importar, y ejecutarlo celda por celda desde un script
arrastraría gráficos, el cliente B y unos 3 minutos de cálculo que la tabla no usa. Copiar es lo
más simple (principio I). El riesgo de copiar es que las dos versiones se desalineen, y eso lo
controla D2.

**Qué no se copia** (principio VII): `auditar_ventas` y todo el cliente B (la spec 002 es solo
del cliente A), `elegir_por_producto` (solo sirve para comparar, RO-028), clima, Monte Carlo,
robustez y gráficos.

**Alternatives considered**:
- *Ejecutar el notebook desde el script* (leer sus celdas y ejecutarlas): no duplica código, pero
  es frágil (depende del orden y del texto de las celdas), ejecuta todo y mezcla el notebook con
  el producto. Rechazada.
- *Exportar el notebook completo a un script*: arrastra lo mismo que la anterior. Rechazada.
- *Reescribir el motor «más limpio»*: viola la restricción de no cambiar su comportamiento.
  Rechazada.

## D2. Prueba de caracterización como puerta de entrada

**Decision**: aceptada y ampliada. **Si falla, la implementación se detiene** y no se genera
ninguna tabla.

**Corrección de la referencia**: los WAPE 0,389 (dueño) y 0,282 (agente) no son RO-R01 (esa regla
son los conteos de datos). Salen de la tabla «Prueba final del cliente A» de la spec 001
(celda 48).

**Qué compara** (todo contra las salidas guardadas del notebook, con los decimales que muestran):

| Qué | Valor esperado | Celda | Por qué |
|---|---|---|---|
| Series × días | 2.481 × 97 (90 + 7) | 10 | la carga y la muestra son iguales |
| Días con quiebre / demanda escondida | 45,2 % / 27,5 % | 23 | la corrección de quiebres |
| Tipos de demanda (series) | pareja 2.203, errática 194, intermitente 60, esporádica 24 | 21 | la clasificación |
| WAPE de la prueba final, 7 filas | dueño 0,389 · agente 0,282 · global 0,282 · Holt-Winters 0,338 · TSB 0,339 · prom. 4 sem. 0,367 | 48 | cada modelo, no solo el total |
| Elección y «por encargo» | global en los 4 tipos; 36 series | 48 | la regla de elección |
| Política con colchón, 3 escenarios | merma 8,0 / 15,1 / 20,1 · no atendida 24,3 / 12,4 / 8,1 · ganancia 60,3 / 77,2 / 84,2 | 49 | **la cantidad que muestra la tabla** |

**Rationale**: la tabla muestra cantidades, no WAPE. Una prueba que solo mire los dos WAPE podría
pasar con un colchón mal copiado. Las cifras de la celda 49 son las únicas guardadas que dependen
de `cantidad_a_producir`.

**Comparación al nivel de lo guardado**: el notebook muestra 3 decimales (WAPE) o 1 decimal (%).
La prueba redondea igual y compara exacto. Es la única referencia `medida` disponible; no se
inventan valores con más precisión.

**Reproducibilidad**: el README dice que el notebook se reprodujo el 2026-12-06 con pandas
3.0.5, numpy 2.5.3 y scikit-learn 1.9.1 (las versiones de `requirements.txt`) y que todos los
errores coincidieron. Solo varió un conteo del cliente B, que aquí no se usa. El modelo global
tiene semilla fija (`SEMILLA = 42`).

**Si faltan los datos, la prueba falla** (no se salta), con un mensaje que dice qué archivo falta.
Así la puerta no se puede pasar sin correr.

**Alternatives considered**:
- *Solo los dos WAPE*: no cubre la cantidad. Rechazada.
- *Guardar resultados intermedios del notebook y compararlos*: obligaría a modificar o volver a
  ejecutar el notebook. Rechazada.

## D3. Script que exporta un archivo separado por comas, que se abre en Google Sheets

**Decision**: aceptada, con estas precisiones de formato para cumplir CA-01 y RN-007:

- **Codificación UTF-8 con marca de orden de bytes (BOM)**: Google Sheets la lee igual, y además
  evita que Excel muestre mal las tildes si alguien abre el archivo ahí. No cuesta nada.
- **Separador de campos `;` y coma decimal (`12,3`)**: así una planilla configurada en español de
  Chile reconoce las cantidades como números. Con coma decimal, el separador `,` partiría cada
  número en dos columnas.
- **Encabezado de RF-004**: va como filas `clave;valor` al inicio, seguidas de una fila vacía y
  de la tabla con su propia fila de títulos.
- **Nombre del archivo**: `tabla_<tienda>_<AAAA-MM-DD>.csv`, en una carpeta de salida. `*.csv`
  ya está en `.gitignore`, así que las tablas no se suben al repositorio (principio VIII).

**Riesgo** `supuesto`: la configuración regional con que Google Sheets importa los números se
verifica a mano en el quickstart (CA-01). Si al importar las cantidades quedan como texto, la
alternativa es un archivo con separador `,` y punto decimal, importado con configuración regional
de EE. UU.

**Alternatives considered**: archivo de Excel (necesita otra librería y la spec no lo pide), o
escribir directo en Google Sheets (credenciales, secretos y red: viola el principio I y complica
el VIII). Rechazadas.

## D4. Qué días se pueden pedir

**Decision**: el día *d* debe ser uno de los 7 días de la prueba final (del 2024-06-26 al
2024-07-02), y la tienda una de las 40 de la muestra.

**Rationale**: el motor necesita lo planificado para *d* (feriado, promoción y descuento; RO-005),
y eso solo existe en los datos hasta el 2024-07-02. Además, el modelo global y la elección por
tipo se calculan con las 2.481 series a la vez. Reproducir exactamente la corrida de la celda 48
y quedarse con la columna de *d* y las filas de la tienda es lo que garantiza que la tabla muestra
el motor sin cambios. Pedir otra tienda u otro día es un «pedido imposible» (RF-012).

**Consecuencia**: el encabezado muestra dos fechas para ser honesto: «ventas usadas hasta *d* − 1»
y «modelo entrenado con datos hasta 2024-06-25». Las dos son anteriores a *d* (RN-001).

## D5. El backtest debe empezar donde empieza en el notebook

**Decision**: los pronósticos de selección se calculan desde `INICIO_CAL` hasta `D_TRAIN` (56
días), igual que la celda 39, aunque la elección use solo los últimos 28.

**Rationale**: Holt-Winters elige sus parámetros con los días anteriores a `desde`. Si se empieza
en otro día, sus pronósticos cambian y la elección podría cambiar. Es lo que más tiempo toma
(ver «Tiempo estimado» en plan.md).

## D6. Explicación del motor cuando el colchón va «contra» los costos

**Decision**: la explicación dice dos cosas ciertas por separado: la dirección real del ajuste y
lo que cuesta más en el escenario. Ejemplo (`ilustrativo`): «Venta esperada 12,3 (estimado),
sugerida 11,8 (estimado): en este producto el pronóstico suele pasarse; cuesta más que falte.»
Siempre con 160 caracteres o menos. El texto exacto está en spec.md, RN-006.

**Rationale**: el colchón es un cuantil de los errores pasados (RO-032). Con razón crítica 0,6 el
colchón puede ser negativo si el pronóstico del producto suele quedar alto. Decir «se sugiere
menos porque que falte cuesta más» sería falso (principio VI).

## D7. Herramienta de pruebas

**Decision**: el módulo `unittest` de la biblioteca estándar.

**Rationale**: la restricción fija las dependencias a las de `requirements.txt`, y `unittest` no
agrega ninguna (principio I).

## D8. Historia insuficiente (RN-004) con datos del cliente A

**Decision**: el camino se implementa, pero con estos datos nunca se activa: las 2.481 series
tienen 62 días o más antes de la evaluación y 90 antes de la prueba final (spec 001, celda 21).
Se prueba con una matriz pequeña inventada en las pruebas de la tabla, rotulada `ilustrativo`.
