# Feature Specification: Motor de pronóstico existente (especificación inversa)

**Feature Branch**: `main` (sin rama propia: documenta un sistema ya construido)

**Created**: 2026-12-06

**Status**: Draft (todas las reglas observadas; pendiente la confirmación de Matías)

**Input**: Especificación inversa de `notebook/main.ipynb`. Describe lo que el motor hace hoy,
con las salidas guardadas en el notebook como evidencia. No especifica funcionalidad nueva.

## Cómo leer este documento

- **Fuente única de evidencia**: las celdas de `notebook/main.ipynb` y las salidas que tienen
  guardadas. No se volvió a ejecutar nada.
- **Numeración de celdas**: se cuenta desde 1, en el orden del archivo (la celda 1 es el título).
  Cada cita da también la sección del notebook (§).
- **Estado de cada regla**: `observada` (sale del notebook) o `confirmada por Matías`. Hoy todas
  las reglas están en `observada`; ninguna está confirmada.
- **Etiqueta de cada cifra** (principio VI de la constitución): `medido`, `estimado`, `supuesto`
  o `ilustrativo`.
- **Comportamiento observado ≠ requisito**: que el notebook haga algo no lo convierte en regla
  obligatoria. Los comportamientos que parecen accidentales o dependen de estos datos se marcan
  con **(posible accidente)** y no deben copiarse sin decisión explícita.
- **Las cuatro partes están separadas**: Parte 1 (comportamiento), Parte 2 (resultados),
  Parte 3 (supuestos y limitaciones) y Parte 4 (cambios propuestos). Solo la Parte 4 habla
  del futuro.

## User Scenarios & Testing *(mandatory)*

Escenarios que el notebook recorre hoy con dos clientes simulados (celda 2, «Fuentes de datos»):
**cliente A** = FreshRetailNet-50K (frescos, datos limpios, con quiebres de stock por hora) y
**cliente B** = Online Retail II (datos sucios, demanda muy irregular, sin stock por hora).

### User Story 1 - Recibir cuánto producir mañana de cada producto (Priority: P1)

Un negocio entrega su historial de ventas diarias por producto. El motor devuelve, para el día
siguiente, un pronóstico y una cantidad recomendada por producto, y compara con lo que haría el
dueño (repetir la venta del mismo día de la semana pasada).

**Why this priority**: es la razón de ser del motor (celda 1).

**Independent Test**: se verifica con la prueba final de la §11 (celdas 48 y 49): 7 días que
ningún paso anterior usó.

**Acceptance Scenarios** (observados):

1. **Given** 90 días de historia del cliente A, **When** se pronostican los 7 días siguientes
   uno por noche, **Then** el motor entrega un pronóstico por serie y día y su error se compara
   con el del dueño (celda 48).
2. **Given** un escenario de costos (margen y recuperación), **When** se pide la cantidad,
   **Then** el motor entrega pronóstico + colchón según costos (celdas 46 y 49).

---

### User Story 2 - Saber qué está mal en mis datos (Priority: P2)

El negocio recibe una lista de avisos sobre sus datos, con cuántas líneas tiene cada problema y un
ejemplo para encontrarlo en su sistema. El motor no corrige; las filas marcadas no se usan.

**Why this priority**: sin datos confiables no hay pronóstico (principio IV de la constitución).

**Independent Test**: tablas de avisos de la §3 (celdas 13 y 16) y conteo de líneas usadas
(celda 17).

**Acceptance Scenarios** (observados):

1. **Given** el registro de ventas del cliente B, **When** se audita, **Then** aparece una
   tabla con 7 avisos, sus conteos y un ejemplo de cada uno, y el registro original no cambia
   (celda 16).

---

### User Story 3 - Saber cuándo un producto no se puede pronosticar (Priority: P3)

Para productos cuya demanda es tan irregular que ni el mejor modelo supera a pronosticar cero,
el motor los marca «por encargo» en vez de inventar un número.

**Why this priority**: evita recomendaciones sin respaldo (celda 71, conclusión 5).

**Independent Test**: conteo de series «por encargo» en las celdas 42, 48 y 52.

**Acceptance Scenarios** (observados):

1. **Given** las series del cliente B, **When** se calibra el motor, **Then** las series con
   error ≥ 1 en la calibración quedan marcadas «por encargo» (celda 52).

### Edge Cases

Casos borde que el notebook ya trata (comportamiento observado, Parte 1):

- Serie sin ventas en el período de clasificación → tipo «sin venta», sin modelos candidatos y
  marcada «por encargo» (celdas 21, 27 y 42).
- Día con stock menos del 30 % del día → la demanda se estima con la mediana del mismo día de la
  semana (celda 23).
- Serie con menos de 7 días válidos para medir sus errores pasados → colchón 0 (celda 46).
- Día con la tienda cerrada (cliente B, casi siempre sábado) → queda en cero y no se evalúa
  (celdas 17, 18 y 51).
- Producto con menos de 8 semanas de historia (cliente B) → «historia insuficiente», no entra
  al backtest (celda 51).

Casos borde que el notebook **no** trata (ver Parte 4): cantidades en unidades enteras,
productos nuevos sin historia en el cliente A, días de cierre en el cliente A.

## Requirements *(mandatory)*

### Parte 1 — Comportamiento observado

Cada regla dice qué hace hoy el notebook, dónde se ve y su estado. Ninguna está confirmada.

#### Etapa 0: carga y separación en el tiempo

- **RO-001**: El cliente A son 40 tiendas elegidas al azar (con semilla fija) de las 898, cada una
  con todo su catálogo. Evidencia: §1.1, celdas 3 y 5. Estado: observada.
- **RO-002**: El cliente B se carga sin la columna de identificación del cliente comprador (dato
  personal). Evidencia: §1.2, celdas 2 y 7. Estado: observada.
- **RO-003**: Al cargar el cliente B se eliminan las líneas de la segunda hoja cuya fecha ya cubre
  la primera hoja (los días 1 al 9 de diciembre de 2010 vienen repetidos en el archivo publicado).
  Es una corrección de cómo se publicó el archivo, no de los datos de la tienda. Evidencia: §1.2,
  celdas 6 y 7. Estado: observada.
- **RO-004**: Los 90 días del cliente A se cortan por fecha en tres tramos: historia (34 días),
  calibración para elegir modelo (28) y evaluación para medir el error (28). Los 7 días
  siguientes quedan guardados para la prueba final. Evidencia: §4, celdas 3, 18 y 19.
  Estado: observada.
- **RO-005**: Cada pronóstico del día *t* usa solo ventas hasta *t − 1* más lo planificado para
  *t* (día de la semana, feriado, promoción y descuento). Evidencia: §4, celda 18.
  Estado: observada.
- **RO-006**: Hay una prueba automática de que ningún modelo mira el futuro: se alteran todos los
  datos desde el día *t* y el pronóstico de *t* no cambia en ninguno de los cinco modelos.
  Evidencia: §7.5, celda 37. Estado: observada.

#### Etapa 1: auditoría

- **RO-007**: Cliente A: se revisan seis problemas (valores vacíos, filas repetidas, ventas
  negativas, venta del día distinta de la suma de sus horas, descuento mayor que 1 y descuento
  igual a 0) y se informan con su conteo y su porcentaje de filas. Evidencia: §3.1, celda 13.
  Estado: observada.
- **RO-008**: Cliente A: con un descuento mayor que 1 o igual a 0, se deja **en blanco solo el
  descuento** y la fila sigue usándose para la venta. **(posible accidente)**: choca con el
  principio IV, que pide no usar las filas con problemas. Evidencia: §3.1, celda 14.
  Estado: observada. Nota (2026-12-06): compatible con la constitución 2.0.0 (principio IV).
- **RO-009**: Cliente B: la auditoría revisa línea por línea siete reglas (boleta anulada,
  cantidad negativa sin anulación, precio cero o negativo, código que no es producto, línea
  repetida exacta, cantidad 100 veces mayor que la normal del producto y producto sin
  descripción). Devuelve una tabla con el conteo, el porcentaje y un ejemplo de cada aviso, y no
  cambia el registro. Evidencia: §3.2, celdas 15 y 16. Estado: observada.
- **RO-010**: Cliente B: toda línea que cae en al menos un aviso queda fuera del cálculo.
  Evidencia: §3.2, celda 17. Estado: observada.
- **RO-011**: Cliente B: también se informan, sin excluir nada, los códigos con más de una
  descripción y los días sin ninguna venta por día de la semana. Un día sin ventas se trata como
  cerrado, no como demanda cero. Evidencia: §3.2, celdas 17 y 18. Estado: observada.

#### Etapa 2: diagnóstico de la demanda

- **RO-012**: Se exige un mínimo de 8 semanas (56 días) de historia para usar modelos con patrón
  semanal. En el cliente A todas las series lo cumplen; en el cliente B, los productos que no lo
  cumplen quedan como «historia insuficiente». Evidencia: §5, celdas 3, 21 y 51.
  Estado: observada.
- **RO-013**: Cada serie se clasifica según Syntetos y Boylan (2005) con ADI (corte 1,32) y CV²
  (corte 0,49) en pareja, errática, intermitente o esporádica, más «sin venta» si tiene menos de
  2 días con venta. Se usan solo días anteriores a la evaluación. Evidencia: §5, celdas 20 y 21.
  Estado: observada.
- **RO-014**: La clasificación se calcula sobre la **venta registrada**, no sobre la demanda
  corregida por quiebres. **(posible accidente)**: los modelos aprenden de la demanda corregida.
  Evidencia: celdas 21 y 48. Estado: observada.

#### Etapa 3: demanda escondida por quiebres de stock (solo cliente A)

- **RO-015**: Un día es «completo» si tuvo stock de 6 a 22 h. Con los días completos anteriores a
  la evaluación se calcula el perfil horario de venta de cada serie. Si la serie tiene menos de 5
  días completos, se usa el perfil de su tienda. Evidencia: §6.1, celdas 22 y 23.
  Estado: observada.
- **RO-016**: En un día con quiebre, la demanda estimada es la venta dividida por la fracción del
  perfil que tuvo stock. Si esa fracción es menor que 30 %, se usa el mayor valor entre la venta
  dividida por 0,3 y la mediana del mismo día de la semana en días completos. Evidencia: §6.1,
  celdas 22 y 23. Estado: observada.
- **RO-017**: La corrección se valida simulando quiebres (entre 12 y 20 h) en días completos de la
  evaluación y comparando lo recuperado con la venta que sí ocurrió. Evidencia: §6.2, celdas 24 y
  25. Estado: observada.
- **RO-018**: El cliente B no trae stock por hora, así que no se le corrige la demanda.
  Evidencia: §12, celda 50. Estado: observada.

#### Etapa 4: modelos candidatos

- **RO-019**: Todos los modelos pronostican un día hacia adelante. Hay cinco: repetir la semana
  pasada (método del dueño y línea base), promedio del mismo día en 4 semanas, Holt-Winters
  semanal sin tendencia (parámetros elegidos por serie con días anteriores), TSB y un modelo
  global único para todas las series. Evidencia: §7, celdas 26 a 35. Estado: observada.
- **RO-020**: El método del dueño usa la venta registrada; los demás modelos aprenden de la
  demanda corregida. Evidencia: §7, celdas 26 y 39. Estado: observada.
- **RO-021**: Los modelos que se prueban dependen del tipo de demanda: pareja y errática →
  promedio de 4 semanas, Holt-Winters y global; intermitente y esporádica → promedio de 4
  semanas, TSB y global; «sin venta» → ninguno. Evidencia: §7, celdas 26 y 27.
  Estado: observada.
- **RO-022**: El modelo global usa ventas recientes (ayer, anteayer, hace 7 y 14 días, promedios
  de 7 días y del mismo día en 4 semanas), la escala de la serie, el día de la semana, la
  categoría y lo planificado para el día (feriado, promoción, descuento y la parte de los últimos
  7 días con quiebre). Aprende la demanda relativa a la escala de 28 días. Evidencia: §7.4,
  celdas 34, 35 y 39. Estado: observada.
- **RO-023**: El modelo global se reentrena cada 7 días con toda la historia anterior en el
  cliente A, y cada 28 días con una ventana de 182 días en el cliente B. **(posible
  accidente)**: no se explica por qué los parámetros cambian entre clientes. Evidencia: celdas
  34, 35 y 52. Estado: observada.

#### Etapa 5: elección del modelo por tipo de demanda

- **RO-024**: El error se mide con WAPE, solo en días completos (sin quiebre). Evidencia: §8,
  celdas 38 y 39. Estado: observada.
- **RO-025**: Para cada tipo de demanda, el motor elige el candidato con menor WAPE sumando todas
  las series de ese tipo en la calibración. Evidencia: §9, celdas 41 y 42. Estado: observada.
- **RO-026**: Si el candidato elegido no tiene un error menor que 98 % del error del dueño (es
  decir, si no mejora al menos 2 %), el tipo se queda con el método del dueño. Evidencia: §9,
  celdas 41 y 42. Estado: observada.
- **RO-027**: Una serie queda marcada «por encargo» si su WAPE de calibración con el modelo elegido
  es ≥ 1 o si su tipo es «sin venta». En las comparaciones de error esas series conservan el
  pronóstico del modelo; el notebook no calcula ninguna cantidad «solo lo encargado».
  Evidencia: §9, celdas 41 y 42. Estado: observada.
- **RO-028**: La elección producto por producto se calcula solo para comparar; no es la regla del
  motor. Evidencia: §9, celdas 41 a 43. Estado: observada.
- **RO-029**: Que se haya elegido el modelo global en todos los tipos es un **resultado de estos
  datos**, no una regla fija. Con otro cliente el agente puede elegir otro modelo. Evidencia:
  celda 43. Estado: observada.
- **RO-030**: En la prueba final, la clasificación usa los 90 días y la elección usa los últimos
  28 días de entrenamiento. Evidencia: §11, celdas 47 y 48. Estado: observada.

#### Etapa 6: cantidad según costos

- **RO-031**: Costo de que falte = margen. Costo de que sobre = (1 − margen) × (1 − recupera).
  Razón crítica = falta / (falta + sobra). Evidencia: §10, celdas 44 y 45. Estado: observada.
- **RO-032**: Cantidad = máximo entre 0 y (pronóstico + cuantil de la razón crítica de los errores
  pasados de la serie). Los errores son venta menos pronóstico, en días completos. Si la serie
  tiene menos de 7 días válidos, el colchón es 0. Evidencia: §10, celda 46.
  Estado: observada.
- **RO-033**: Para comparar, se simulan merma, demanda no atendida y ganancia como porcentaje de la
  ideal, en días completos, para tres políticas: dueño, pronóstico del agente y pronóstico con
  colchón. Evidencia: §10, celda 46. Estado: observada.
- **RO-034**: Las cantidades no se redondean a unidades (las ventas del cliente A vienen en la
  escala del publicador, no en unidades). Evidencia: §2, celdas 8 y 46. Estado: observada.

#### Etapa 7: prueba final y robustez

- **RO-035**: La prueba final pronostica los 7 días guardados, uno por noche, con la elección
  hecha en entrenamiento. Ningún paso anterior usó esos días. Evidencia: §11, celdas 47 a 49.
  Estado: observada.
- **RO-036**: El cliente B no tiene prueba final ni cantidades: solo backtest del pronóstico con
  los 1.000 productos que más se vendieron antes de la evaluación. Evidencia: §12, celdas 50 a
  52. Estado: observada.
- **RO-037**: La significancia de la mejora se mide remuestreando 2.000 veces (por tienda en el
  cliente A, por producto en el cliente B). Evidencia: §13.3, celdas 59 y 60.
  Estado: observada.
- **RO-038**: El clima se probó como variable del modelo global, pero el motor no lo usa.
  Evidencia: §13.2, celdas 56 a 58. Estado: observada.

### Key Entities

- **Serie**: un producto en una tienda (cliente A) o un código de producto (cliente B). Tiene
  venta diaria, tipo de demanda, modelo elegido y la marca «por encargo».
- **Día**: fecha con venta, horas sin stock (cliente A), feriado, promoción, descuento y, en el
  cliente B, si la tienda abrió. Un día es «completo» si tuvo stock de 6 a 22 h.
- **Aviso de auditoría**: regla, conteo, porcentaje y ejemplo localizable.
- **Escenario de costos**: margen y parte del costo que se recupera; de ahí sale la razón crítica.
- **Política**: forma de decidir la cantidad (dueño, pronóstico, pronóstico + colchón).

## Success Criteria *(mandatory)*

### Parte 2 — Resultados observados

Son cifras que ya están en las salidas guardadas. Describen lo que pasó, no metas. El único umbral
que fija la constitución es mejorar al menos 2 % al método del dueño (principio V).

#### Datos (cliente A: celdas 5, 9 y 10; cliente B: celdas 7, 16, 17 y 51)

- **RO-R01**: Cliente A: 2.481 series, 451 productos y 30 categorías. 90 días de entrenamiento
  (2024-03-28 a 2024-06-25) y 7 de prueba final (2024-06-26 a 2024-07-02). `medido`
- **RO-R02**: Cliente B: 1.044.848 líneas. Pasan la auditoría 1.002.999 (96,0 %). 4.878
  productos y 739 días, de los cuales la tienda abrió 604. `medido`
- **RO-R03**: Avisos del cliente A: 6 descuentos mayores que 1 y 662 descuentos iguales a 0
  (0,275 % de las filas). Los otros cuatro avisos: 0. (celda 13) `medido`
- **RO-R04**: Avisos del cliente B (celda 16), en líneas: anuladas 19.165, cantidad negativa
  3.393, precio ≤ 0 6.029, código que no es producto 5.992, repetidas 11.812, cantidad 100 veces
  la normal 266 y sin descripción 4.275. Además, días sin venta: 135 de 739, de ellos 104 en
  sábado (celda 17). `medido`

#### Diagnóstico y demanda escondida

- **RO-R05**: Tipos del cliente A antes de la evaluación: pareja 2.203 (88,8 %), errática 194,
  intermitente 60 y esporádica 24. (celda 21) `medido`
- **RO-R06**: Productos del cliente B: esporádica 3.647 (74,8 %), intermitente 581, historia
  insuficiente 285, errática 221 y sin venta 144. (celda 51) `medido`
- **RO-R07**: El 45,2 % de los días del cliente A tuvo quiebre. La demanda estimada es 27,5 %
  mayor que lo vendido. (celda 23) La cifra de quiebre es `medido`; la de demanda es `estimado`.
- **RO-R08**: Con 39.957 quiebres simulados, el error baja de 32,4 % (venta tal cual) a 19,8 %
  (con corrección), con un sesgo de −3,2 %. (celda 25) `medido` (sobre quiebres simulados)

#### Prueba final del cliente A: 7 días nunca vistos (celda 48)

| Política / modelo | WAPE | Mejora vs dueño | Etiqueta |
|---|---|---|---|
| Agente (modelo elegido por tipo = global) | 0,282 | 27,5 % | medido |
| Elegir producto por producto | 0,301 | 22,8 % | medido |
| Holt-Winters semanal | 0,338 | 13,0 % | medido |
| TSB | 0,339 | 12,9 % | medido |
| Promedio de 4 semanas | 0,367 | 5,8 % | medido |
| Repetir la semana pasada (dueño) | 0,389 | — | medido |

- **RO-R09**: Elección final: modelo global en los cuatro tipos (errática 208, esporádica 32,
  intermitente 39 y pareja 2.202 series). 36 series «por encargo» (1,5 %). (celda 48) `medido`
- **RO-R10**: Intervalo del 95 % de la mejora en la prueba final: 25,8 % a 29,1 %. (celda 60)
  `medido`

#### Cantidad según costos, prueba final del cliente A (celda 49)

Los escenarios de costo son `supuesto` (celda 45). Merma y demanda no atendida son `estimado`
(se simulan contra la venta de días completos). La ganancia es `estimado` sobre costos supuestos.

| Escenario (supuesto) | Razón crítica | Política | Merma | No atendida | Ganancia (% ideal) |
|---|---|---|---|---|---|
| Frutas y verduras, margen 30 %, se bota | 0,30 | Dueño | 19,4 % | 19,6 % | 35,3 % |
| | | Pronóstico del agente | 15,4 % | 12,2 % | 50,4 % |
| | | Pronóstico + colchón | 8,0 % | 24,3 % | 60,3 % |
| Panadería, margen 60 %, se bota | 0,60 | Dueño | 19,4 % | 19,6 % | 67,5 % |
| | | Pronóstico del agente | 15,4 % | 12,2 % | 77,1 % |
| | | Pronóstico + colchón | 15,1 % | 12,4 % | 77,2 % |
| Panadería, margen 60 %, recupera la mitad | 0,75 | Dueño | 19,4 % | 19,6 % | 74,0 % |
| | | Pronóstico del agente | 15,4 % | 12,2 % | 82,4 % |
| | | Pronóstico + colchón | 20,1 % | 8,1 % | 84,2 % |

#### Resultados de apoyo (no son prueba final)

- **RO-R11**: Evaluación del cliente A (28 días): WAPE del dueño 0,421 y del agente 0,314; mejora
  25,4 % (intervalo del 95 %: 24,0 % a 26,7 %). (celdas 42 y 60) `medido`
- **RO-R12**: Evaluación del cliente B (28 días, 1.000 productos): WAPE del dueño 1,098 y del
  agente 0,751; mejora 31,6 % (intervalo del 95 %: 30,2 % a 32,9 %). 425 series «por encargo»
  (42,5 %). (celdas 52 y 60) `medido`
- **RO-R13**: Sin corrección de quiebres, el WAPE de la evaluación es 0,300 (contra 0,314 con
  corrección) y la ganancia queda en 74,0 % contra 74,5 % (panadería, se bota). Esta comparación
  favorece al modelo sin corrección. (celdas 53 y 54) `medido`
- **RO-R14**: Con el clima real del día, el WAPE pasa de 0,3141 a 0,3130. (celda 57) `medido`

## Assumptions

### Parte 3 — Supuestos y limitaciones conocidas

Cada punto sale del notebook (celda indicada). Todos están en estado `observada`.

- **S-01 Costos supuestos**: ninguna fuente trae precios ni costos. Los tres escenarios (márgenes
  de 30 % y 60 %, recuperación de 0 % y 50 %) son `supuesto`. (celdas 44, 45 y 71)
- **S-02 Lo planificado se conoce de antemano**: descuento, promoción y feriado del día *t* se
  tratan como conocidos la noche anterior. Para el descuento es un supuesto: en los datos es el
  valor que hubo ese día. (celdas 18 y 39)
- **S-03 El cliente B no es de perecibles**: es una tienda en línea de regalos del Reino Unido
  con muchos clientes mayoristas. Sirve para probar datos sucios y demanda irregular, no el caso
  de producción diaria. (celdas 2 y 71)
- **S-04 El cliente A tampoco es un negocio chileno**: es un supermercado en línea de frescos de
  China. Falta un piloto con un negocio real. (celdas 2 y 71)
- **S-05 Los días con quiebre no se evalúan**: el error se mide solo en días completos, y la
  corrección de quiebres se valida con quiebres simulados, no con la demanda real. (celdas 38 y
  71)
- **S-06 Fuga menor en la calibración**: el perfil horario usa días anteriores a la evaluación,
  que en la calibración incluyen días posteriores al pronosticado. Afecta solo la elección del
  modelo, no la evaluación ni la prueba final. (celdas 23 y 71)
- **S-07 El dueño está simplificado**: «repetir la semana pasada» no incluye los ajustes a ojo
  que hace un dueño real. (celda 71)
- **S-08 La muestra es acotada**: 40 de 898 tiendas, elegidas al azar, y una prueba final de 7
  días. (celdas 5 y 71)
- **S-09 Escala de las ventas**: las ventas del cliente A no están en unidades enteras; todas las
  comparaciones son relativas. (celda 8)
- **S-10 El clima probado es el que hubo**: no es el pronóstico disponible la noche anterior, así
  que su prueba muestra el máximo que podría aportar. (celda 56)
- **S-11 Datos de terceros**: ambas fuentes tienen licencia CC BY 4.0 y se citan. Online Retail
  II tiene el DOI 10.24432/C5CG6D. (celda 2)

### Parte 4 — Cambios propuestos para el futuro

**No describen el sistema actual.** Ninguno está construido. Cada uno debe entrar por su propia
especificación antes de implementarse (principio VII).

- **P-01 Aprobación humana**: el notebook no tiene un paso en que una persona apruebe o ajuste
  cada cantidad (principio III). Falta especificarlo.
- **P-02 Etiquetas en las cifras que ve el usuario**: solo los costos están rotulados como
  supuestos; las demás salidas no llevan etiqueta (principio VI).
- **P-03 Descuentos anómalos**: decidir si la fila entera queda fuera, como pide el principio IV,
  en vez de dejar en blanco solo el descuento (RO-008).
- **P-04 Clasificar con la misma señal que aprende el modelo**: decidir si el tipo de demanda se
  calcula sobre la venta o sobre la demanda corregida (RO-014).
- **P-05 Parámetros del modelo global por cliente**: definir una regla para la frecuencia de
  reentrenamiento y la ventana, en vez de valores distintos sin justificar (RO-023).
- **P-06 «Por encargo» con cantidad real**: hoy solo se marca; falta definir qué cantidad se
  recomienda y cómo se registra lo encargado (RO-027; celda 71, punto 5 de «Qué significa para
  la app»).
- **P-07 Stock por hora o marca de agotado**: pedir al cliente la hora en que se acabó cada
  producto, o al menos si se acabó (celda 71, punto 2).
- **P-08 Dos preguntas por producto**: pedir el margen y qué pasa con lo que sobra, en
  reemplazo de los escenarios supuestos (celda 71, punto 4).
- **P-09 Unidades y redondeo**: definir cómo convertir la cantidad recomendada en unidades
  enteras de producción (RO-034).
- **P-10 Días de cierre y productos nuevos en el cliente A**: hoy no se tratan; en el cliente B
  los días de cierre se infieren y la app los preguntaría (celda 18).
- **P-11 Piloto con un negocio chileno de perecibles**, con costos reales (S-01, S-03 y S-04).
- **P-12 Clima**: volver a probarlo solo en negocios sensibles al clima y con el pronóstico del
  tiempo de la noche anterior (celda 58).
