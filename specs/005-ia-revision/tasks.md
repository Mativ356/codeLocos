# Tasks: IA en la revisión del archivo

**Input**: [spec.md](spec.md) y [plan.md](plan.md) de `specs/005-ia-revision/`.

**Tests**: pruebas de Django en `backend/ia/tests/`, sin red (D2). La medición con los modelos
reales es manual (`manage.py medir_ia`) y se anota aquí.

**Formato**: `[P]` se puede hacer en paralelo; `[A]`, `[B]` y `[C]` son las historias.

---

## Phase 1: Setup

- [x] T001 App `backend/ia/` registrada en `INSTALLED_APPS`, con la configuración de D3 en
  `backend/justo/settings.py` (`IA_ACTIVA` apagada con `manage.py test`). `backend/.env.example`
  ya tiene las variables.
  - **Resultado**: hecho. En las pruebas, el registro `justo.ia` solo muestra errores (las fallas
    a propósito se revisan con `assertLogs`). `.gitignore` ya ignora `backend/.env`; solo se sube
    `.env.example`, sin claves.
- [x] T002 [P] Conjuntos ilustrativos en `backend/ia/conjuntos/` (D10):
  - `encabezados.json`: unos 15 juegos de encabezados con 3 filas de ejemplo y su asignación
    correcta, con encabezados que las reglas no reconocen y trampas («Nombre Cliente», «Monto
    Total», «Código»);
  - `productos.json`: unos 60 productos de los 5 rubros con su duración.
  - **Resultado**: 16 juegos de encabezados (dos con columnas de personas) y 60 productos, 12 por
    rubro, mitad «1 día» y mitad «varios días», así dejar todo en «1 día» acierta 30. Las reglas
    aciertan 57 de 80 datos de columnas. `test_conjuntos.py` revisa su forma.

## Phase 2: Foundational

- [x] T003 `backend/ia/proveedor.py` (D1, D2): `enviar` y `pedir_json(sistema, usuario)`:
  - principal y, si falla, respaldo (RF-002);
  - `IA_EXTRAS` solo al principal (RF-004);
  - tiempo máximo (RF-003);
  - devuelve el JSON leído y qué modelo respondió, o `None`.
- [x] T004 [P] `backend/ia/privacidad.py` (D4, RN-004): qué columnas parecen RUT, correo o
  teléfono.
- [x] T005 Migración `ventas/0002` con los campos de D7.
  - **Decisión**: `Producto.duracion_origen` también vale `persona` cuando la persona cambia la
    duración con `PATCH`: así la app no muestra «propuesto por la IA» sobre algo que ella eligió.
- [x] T006 [P] Pruebas en `backend/ia/tests/test_proveedor.py` y `test_privacidad.py`:
  - el respaldo responde si el principal falla, da error o se pasa del tiempo;
  - los extras no van al respaldo;
  - sin clave o con la IA apagada no se llama a nadie;
  - RUT con y sin puntos, correos y teléfonos chilenos; una columna de precios o de cantidades no
    se marca.
  - **Resultado**: `ia/tests/falso.py` reemplaza `ia.proveedor.enviar`, guarda cada cuerpo y
    responde en orden (contenido, respuesta rota, excepción o función del cuerpo). 16 pruebas del
    cliente y 9 del filtro.

**Checkpoint**: el cliente y el filtro, probados sin red.

## Phase 3: Historia A — Columnas (P1)

- [x] T007 [A] `backend/ia/columnas.py`: `proponer(tabla)` → `(asignacion, origen, excluidas)`:
  - excluye las columnas de D4 de lo que se manda y de las reglas;
  - pide a la IA lo de D8 y valida RF-010;
  - si no sirve, las reglas de la 004.
  - **Decisiones**: `proponer(columnas, filas)`; los ejemplos son hasta 5 valores **distintos**,
    de hasta 60 caracteres. El filtro de personas también se aplica a las reglas del archivo del
    cierre (`por_reglas`, sin IA, RF-011). Una columna que se llama exactamente como un dato es ese
    dato y la IA no la cambia; si el archivo trae los 5 nombres (la plantilla o la historia
    descargada) no se pregunta. Lo motivó T021: con la demo, cuyos productos son códigos, qwen
    llegó a dejar «producto» sin asignar y la revisión salió rechazada.
- [x] T008 [A] `POST /api/ventas/archivos` y `GET /api/ventas/archivos/{id}` con
  `origen_propuesta`, `columnas_excluidas` e `ia` (contrato del plan).
- [x] T009 [P] [A] Pruebas en `backend/ia/tests/test_columnas.py`:
  - la IA asigna «Fec. Emisión; Glosa; Cant. Vendida; Bodega; Rubro» y dice `ia`;
  - la columna «RUT Cliente» no se manda ni se propone, y se avisa; sin IA tampoco se propone;
  - respuestas que no sirven (no es JSON, columna que no existe, columna repetida, columna
    excluida) → reglas;
  - lo mandado son solo los encabezados y hasta 5 valores por columna (SC-002).
  - **Resultado**: 15 pruebas. `ia.usada` es verdadero si se mandó algo, aunque al final
    propongan las reglas (el aviso dice igual qué se mandó). Al revisar, `columnas_excluidas` se
    queda solo con las asignadas (RF-048 de la 004).

## Phase 4: Historia B — Duración (P1)

- [x] T010 [B] `backend/ia/duracion.py`: `proponer(rubro, productos)` → `{nombre: duración}` por
  tandas en paralelo (D6), solo con nombres exactos.
- [x] T011 [B] La revisión de un archivo aprobado crea los productos con la duración propuesta y
  `duracion_origen`; `GET /api/productos` devuelve `duracion_origen`.
- [x] T012 [P] [B] Pruebas en `backend/ia/tests/test_duracion.py`:
  - una panadería con «Marraqueta», «Hallulla» y «Torta de mil hojas»;
  - una tanda que falla deja esos productos en «1 día» `regla` y las demás valen;
  - un nombre que la IA devuelve distinto no se usa;
  - lo propuesto queda en propuesta y confirmar sigue igual que en la 004.
  - **Resultado**: 11 pruebas. Una respuesta sirve si trae al menos un nombre exacto de la tanda;
    los demás quedan en regla. **Decisión** de T021: un nombre sin letras («116») no se manda y
    queda en «1 día» por la regla; con los códigos de la demo la IA marcaba 11 de 33 como «varios
    días» adivinando, y los sacaba del motor.

## Phase 5: Historia C — Explicación (P1)

- [x] T013 [C] `backend/ia/explicacion.py`: `explicar(revision)` → `{texto, origen, aviso}` con la
  validación de D5 y la explicación por reglas.
- [x] T014 [C] La revisión pide la duración y la explicación a la vez, antes de la transacción
  (D6), y guarda la explicación en `ArchivoVentas.revision`.
- [x] T015 [P] [C] Pruebas en `backend/ia/tests/test_explicacion.py`:
  - un texto con los números de la revisión pasa; uno con un número inventado, una fecha que no
    está, vacío o muy largo se reemplaza por el de reglas (SC-003);
  - las fechas escritas de otra forma («25 de junio de 2024») se validan por sus partes;
  - un archivo rechazado también trae su explicación;
  - lo mandado no trae las descargas ni datos de la cuenta.
  - **Resultado**: 17 pruebas. Una de ellas responde a través de una barrera de 2 hilos: si la
    duración y la explicación se pidieran una tras otra, la barrera se agotaría.
  - **Decisiones**: además de D5, el texto tiene que nombrar el conteo de cada problema (un texto
    que se salta uno también engaña). Se validan los meses y los números escritos con palabras;
    «un», «una» y «uno» cuentan como 1 solo para nombrar un conteo, y los números con palabras de
    la revisión («tu empresa tiene uno») también valen. La explicación va **sin respaldo** (T017).

**Checkpoint**: las tres partes funcionan con el transporte falso y las pruebas de la 004 pasan.

## Phase 6: Medición

- [x] T016 `backend/ia/management/commands/medir_ia.py` (RF-019): con los conjuntos de T002 y las
  revisiones de la demo y de los archivos con problemas de la 004, mide las tres partes contra
  las reglas. Informa aciertos, tiempo y fichas por modelo, y la duración con Jev (D9).
- [x] T017 Correr la medición con los modelos reales, anotar aquí los resultados y dejar en
  `IA_PARTES` por omisión solo las partes que mejoran (RN-005).
  - **Resultado** (2026-12-07, **medido** sobre conjuntos **ilustrativos**; cada modelo solo, sin
    respaldo):

    | | Columnas (80) | Duración (60) | Explicación (6) | Mediana por llamada | Fichas entrada + salida |
    |---|---|---|---|---|---|
    | Reglas | 57 | 30 | — | — | — |
    | qwen4-35b-a3b | 79 | 57 | 6 | 1,6 / 2,3 / 2,2 s | 12.314 + 2.368 |
    | glm-5.4 | 80 | 54 (1 tanda se pasó de 15 s) | 0 (las 6 se pasaron de 15 s) | 5,0 / 10,7 s / — | 8.328 + 5.467 |

  - qwen falla «Línea» (el número de fila) como categoría, «Torta de mil hojas» y «Brazo de reina»
    como «1 día» y «Choclo» como «varios días». Con temperatura 0 igual varía: en una corrida
    anterior hizo 78 y 59.
  - En la primera corrida la explicación pasó 4 de 6: el validador no reconocía «una» línea ni
    «tiene uno» de la revisión. Corregido, 6 de 6. Al leer los textos se ajustaron las
    instrucciones (tuteo con «tú» y no prometer resultados) y se volvió a medir: 6 de 6.
  - **Decisión**: las tres partes mejoran a las reglas y quedan encendidas por omisión. La
    explicación va sin respaldo: glm-5.4 solo agregaba 15 s de espera antes de caer a reglas.
    Columnas y duración mantienen glm-5.4 de respaldo.
- [x] T018 Si Jev mide mejor que qwen en la duración, conectarlo como primer paso (decisión 2).
  Si no, anotar por qué queda fuera.
  - **Resultado**: Jev acierta 48 de 60 (antes 47) en 0,2 s por rubro, con una pregunta `noul`
    por producto en una sola llamada. Con el umbral de 0,8 queda sin respuesta clara en 42 de 60
    (noul entre 0,2 y 0,8): no se juega por «varios días» (0,2 a 0,4 en tortas, envasados y
    embutidos). **Queda fuera**: qwen acierta 57.

## Phase 7: Polish

- [x] T019 [P] El contrato de la 004 (`specs/004-api-web/contracts/api.md`) con los campos nuevos
  del plan.
- [x] T020 [P] `README.md`: en «App web (API)», qué hace la IA, cómo configurarla y **qué se manda
  y a quién** (RF-008). En la declaración, los modelos y proveedores.
- [x] T021 Recorrido de la demo con la IA real, contra el servidor: tiempos y fichas de subir y
  revisar (SC-005, SC-006).
  - **Resultado**: cuenta desechable contra `runserver`, borrada al final (204). El cliente
    registra las fichas y el tiempo de cada llamada, nunca lo mandado.
    - Primera vuelta: subir 2,0 s (491 fichas), revisar 4,1 s (duración y explicación a la vez,
      1.694 fichas), pero 11 de 33 códigos quedaban en «varios días».
    - Segunda vuelta: qwen dejó «producto» y «categoría» sin asignar y la revisión salió rechazada.
    - Con las dos correcciones (T007, T010): subir 0,04 s sin IA, revisar 2,8 s, aprobada, los 33
      productos en «1 día» por la regla y 496 fichas en total (SC-006). Ninguna llamada pasa de
      15 s (SC-005).
- [x] T022 Correr las dos suites (SC-001), marcar 005 «Hecha» en `specs/README.md` y la spec
  «Implementada».
  - **Resultado**: raíz 76 OK (546 s); backend 342 OK (331 s), 70 de ellas de `ia`, sin red.
    SC-006 de la 004: la demo aprendió en 26,5 s (límite 60 s).

---

## Dependencies

- Setup → Foundational → A, B y C (independientes entre sí, pero B y C tocan la misma vista en
  T011 y T014) → Medición → Polish.
- **Un commit por fase**, con las pruebas pasando antes de cada uno.
