# Tasks: Frontend conectado a la API

**Input**: [spec.md](spec.md) y [plan.md](plan.md).

**Tests**: `npm run build` y la prueba de Playwright (`npm run e2e`). Un commit por fase.

## Phase 1: Setup

- [ ] T001 `frontend/` desde el proyecto de Figma Make (D1): sin plugins de Figma, con proxy de
  `/api`, `npm install` y `npm run build` vacío pasando.
- [ ] T002 [P] Backend (D5, D6): `justo/frontend.py`, la ruta en `urls.py`, las variables de
  entorno en `settings.py` y sus pruebas.

## Phase 2: Foundational

- [ ] T003 `src/api.ts` (D2), `src/formato.ts` (números y fechas en formato chileno) y
  `src/ui.tsx` (D4).
- [ ] T004 `App.tsx` con la navegación por `paso` (D3) y el menú lateral.

## Phase 3: Historia A — Entrar y configurar (P1)

- [ ] T005 [A] `Cuenta.tsx` (registro e inicio de sesión) y `Empresa.tsx` (2 pasos, con
  `/api/opciones`), sin «Google» ni «¿La olvidaste?».

## Phase 4: Historia B — Subir y revisar (P1)

- [ ] T006 [B] `PrimeraVez.tsx`: panel vacío con los requisitos de la API, subir, columnas con la
  vista previa y la propuesta de la 005, revisando, veredicto (aprobado, con observaciones,
  rechazado, no se lee) con la explicación y las descargas.
- [ ] T007 [B] `Productos.tsx` (duración con su origen, «no lo vendo», cambiar varios por
  categoría, confirmar) y `Aprender.tsx` (consulta la corrida; los pasos como descripción;
  reintentar si falla).

## Phase 5: Historia C — Producción (P1)

- [ ] T008 [C] `Produccion.tsx`: fecha de la API, franja de «¿me sirve?» con el diagnóstico,
  pestañas, búsqueda, cambiar con motivo, filas sin sugerencia, aprobar por fila y todo, reabrir,
  descargar la planilla, y el detalle con la serie.

## Phase 6: Historia D — Cierre (P1)

- [ ] T009 [D] `Cierre.tsx`: subir el archivo del día (y asignar columnas si faltan), «no abrió»,
  «¿produjiste lo aprobado?», lo deducido con sus estados, día fuera de lo normal, guardar y ver
  cómo resultó.

## Phase 7: Historia E — Resultados y mis datos (P2)

- [ ] T010 [P] [E] `Resultados.tsx`, `Datos.tsx` (archivos, historia CSV, borrar cuenta) e
  `Inicio.tsx` (el panel).

## Phase 8: Prueba y cierre

- [ ] T011 `frontend/e2e/demo.spec.ts` y `playwright.config.ts` (D7, D8): el recorrido de SC-001.
- [ ] T012 README (cómo abrir la app), las dos suites, marcar 006 «Hecha» y la spec
  «Implementada».
