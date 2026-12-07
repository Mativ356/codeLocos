# Tasks: Frontend conectado a la API

**Input**: [spec.md](spec.md) y [plan.md](plan.md).

**Tests**: `npm run build` y la prueba de Playwright (`npm run e2e`). Un commit por fase.

## Phase 1: Setup

- [x] T001 `frontend/` desde el proyecto de Figma Make (D1): sin plugins de Figma, con proxy de
  `/api`, `npm install` y `npm run build` vacío pasando.
  - **Resultado**: hecho con npm (React 19, Vite 8, Tailwind 4, TypeScript estricto con
    `noUnusedLocals`). `npm run build` corre `tsc --noEmit` antes de `vite build`, así que un
    campo mal escrito de la API no llega a la app. `frontend/.gitignore` deja fuera
    `node_modules`, `dist`, `test-results` y `playwright-report`.
- [x] T002 [P] Backend (D5, D6): `justo/frontend.py`, la ruta en `urls.py`, las variables de
  entorno en `settings.py` y sus pruebas.
  - **Resultado**: 5 pruebas en `justo/tests/test_frontend.py` (index y archivos, sin salir de
    `dist`, `/api/...` inexistente sigue en JSON, 503 sin build, POST da 405). `JUSTO_BD`,
    `JUSTO_MEDIA` y `JUSTO_IA=0` solo los usa la prueba de punta a punta; sin ellas todo queda
    como antes.

## Phase 2: Foundational

- [x] T003 `src/api.ts` (D2), `src/formato.ts` (números y fechas en formato chileno) y
  `src/ui.tsx` (D4).
  - **Resultado**: `ErrorApi` lleva `status`, `error`, `campos` y el mensaje de la API; sin red da
    `sin_conexion`. `ui.tsx` agrega `Etiqueta` y `Cifra` (toda cifra con su etiqueta), `Aviso`,
    `ErrorCaja` y `Campo`, con los colores del diseño.
- [x] T004 `App.tsx` con la navegación por `paso` (D3) y el menú lateral.
  - **Resultado**: sin sesión → Cuenta; sin empresa → Empresa; sin producción → la primera vez;
    después, el panel con Inicio, Producción, Resultados y Datos de venta, cada uno habilitado por
    `panel.disponible`. Sin Equipo, Configuración ni campana.

## Phase 3: Historia A — Entrar y configurar (P1)

- [x] T005 [A] `Cuenta.tsx` (registro e inicio de sesión) y `Empresa.tsx` (2 pasos, con
  `/api/opciones`), sin «Google» ni «¿La olvidaste?».
  - **Resultado**: las 3 cifras de marketing del panel izquierdo se cambiaron por «Medido», «Tú
    decides» y «Privado». Con `correo_existe` pasa a iniciar sesión. El local se pide «como
    aparece en tu archivo de ventas»: la demo usa «768».

## Phase 4: Historia B — Subir y revisar (P1)

- [x] T006 [B] `PrimeraVez.tsx`: panel vacío con los requisitos de la API, subir, columnas con la
  vista previa y la propuesta de la 005, revisando, veredicto (aprobado, con observaciones,
  rechazado, no se lee) con la explicación y las descargas.
  - **Resultado**: la vista previa se pide de nuevo al cambiar cada columna. Muestra si la
    propuesta vino de la IA o del nombre, el aviso de qué se mandó y las columnas que parecen datos
    de personas. Con `paso=confirmar_columnas` retoma el archivo subido. El stepper es el del
    diseño, sin los escenarios simulados.
- [x] T007 [B] `Productos.tsx` (duración con su origen, «no lo vendo», cambiar varios por
  categoría, confirmar) y `Aprender.tsx` (consulta la corrida; los pasos como descripción;
  reintentar si falla).
  - **Resultado**: «18 % menos error» del diseño se reemplazó por la mejora del diagnóstico con
    sus fechas y su etiqueta (en la demo, 20,1 % medido del 29-05-2024 al 25-06-2024). Con 14 a 89
    días dice cuántas semanas faltan. `Aprender` se usa también después de cada cierre.

## Phase 5: Historia C — Producción (P1)

- [x] T008 [C] `Produccion.tsx`: fecha de la API, franja de «¿me sirve?» con el diagnóstico,
  pestañas, búsqueda, cambiar con motivo, filas sin sugerencia, aprobar por fila y todo, reabrir,
  descargar la planilla, y el detalle con la serie.
  - **Resultado**: el motivo se pide solo si la cantidad es distinta de la propuesta, como la API.
    Las cantidades se escriben con coma. «Aprobada por» y la hora salen de la fila aprobada (sin
    «Tu equipo ya puede consultarla»). El detalle grafica la venta (medido) y, con el motor
    completo, lo que habría sugerido el motor y repetir la semana pasada (estimado), día por día
    con la fecha al pasar el mouse; el costo es el escenario de la empresa (supuesto), sin
    «Margen 46 %». La prueba de punta a punta encontró un texto que seguía pidiendo un número ya
    escrito; se corrigió.

## Phase 6: Historia D — Cierre (P1)

- [x] T009 [D] `Cierre.tsx`: subir el archivo del día (y asignar columnas si faltan), «no abrió»,
  «¿produjiste lo aprobado?», lo deducido con sus estados, día fuera de lo normal, guardar y ver
  cómo resultó.
  - **Resultado**: con «No, hubo cambios», el paso 2 deja escribir lo producido por producto y
    volver a calcular con `deducir`; nada se calcula en la pantalla. Los motivos de día raro vienen
    de `/api/opciones`. Al guardar va a Resultados y el panel pasa a «aprendiendo».

## Phase 7: Historia E — Resultados y mis datos (P2)

- [x] T010 [P] [E] `Resultados.tsx`, `Datos.tsx` (archivos, historia CSV, borrar cuenta) e
  `Inicio.tsx` (el panel).
  - **Resultado**: Resultados lee `GET /api/resultados` sin recalcular: los conteos, el total que
    sobró, los que más sobraron, los agotados (estimado) y el aviso del motor; sin «se agotó a las
    …», porque el archivo no trae la hora. Inicio dice «lo que sigue» según `paso` y su fecha.

## Phase 8: Prueba y cierre

- [x] T011 `frontend/e2e/demo.spec.ts` y `playwright.config.ts` (D7, D8): el recorrido de SC-001.
  - **Resultado**: 2 pruebas pasan en cerca de 1 minuto. `e2e/servidor.mjs` construye, migra una
    base temporal y corre Django en el 8766 con `JUSTO_IA=0`. La demo completa: registro → empresa
    (local 768) → `tienda_demo.csv` → veredicto con explicación → productos → aprender (unos 20 s,
    mejora 20,1 %) → producción del 26-06-2024 → cambio con motivo «evento» → número en la fila
    sin sugerencia → aprobar → cierre con `dia_2024-06-26.csv` → resultados → producción del
    27-06-2024. La segunda (SC-004) busca en `src/` las cifras y funciones inventadas del diseño.
    Con `JUSTO_CAPTURAS=<carpeta>` guarda 16 capturas; se revisaron todas y salieron 5 arreglos
    (fechas en formato chileno, coma decimal, el conteo de filas sin número, plurales y el periodo
    de los archivos de cierre).
- [x] T012 README (cómo abrir la app), las dos suites, marcar 006 «Hecha» y la spec
  «Implementada».
  - **Resultado**: sección «La app: cómo abrirla» en el README. Backend: 347 pruebas OK (342 + 5
    del frontend). Raíz: 76 OK. Playwright: 2 de 2. La suite del backend encontró que la ruta
    nueva de las pantallas no estaba en la lista de rutas revisadas de la prueba de privacidad;
    se agregó como `ESTATICAS`, con el motivo: solo sirve archivos de `frontend/dist`, sin datos
    de ninguna empresa.
