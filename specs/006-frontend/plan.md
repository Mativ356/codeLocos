# Implementation Plan: Frontend conectado a la API

**Branch**: `006-frontend` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

## Summary

`frontend/` es el proyecto de Figma Make sin sus plugins, partido en módulos: un cliente de la
API, las piezas del diseño y una pantalla por paso. El estado de la app sale de `GET /api/panel`.
Django sirve el build en `/`. Una prueba de Playwright recorre la demo contra un servidor con una
base de datos aparte.

## Technical Context

- **Frontend**: React 19, TypeScript 5.7 estricto, Vite 8, Tailwind 4 (las del diseño). Sin
  librerías nuevas de interfaz ni de rutas.
- **Pruebas**: `@playwright/test` con Chromium (dependencia de desarrollo).
- **Backend**: solo dos cambios: servir `frontend/dist/` y poder apuntar la base, los archivos y
  la IA a otro lugar con variables de entorno, para la prueba.

## Decisiones

- **D1. Proyecto**: `frontend/` con `package.json`, `vite.config.ts` (React, Tailwind y un proxy
  de `/api` a `http://127.0.0.1:8000`), `index.html`, `src/`. npm, no pnpm (no está instalado).
- **D2. Cliente** (`src/api.ts`): `pedir(metodo, ruta, cuerpo?)` con `credentials:
  "same-origin"`, la cabecera `X-CSRFToken` leída de la cookie (pide `GET /api/csrf` la primera
  vez) y JSON o `FormData`. Un error de la API se levanta como `ErrorApi` con `status`, `error`,
  `mensaje` y `campos`.
- **D3. Navegación**: sin librería de rutas. `App` pregunta `GET /api/cuenta` (sin sesión →
  entrar) y `GET /api/panel`; `paso` decide la pantalla: `subir_ventas` y `confirmar_columnas` →
  primera vez, `revisar_productos` → productos, `aprendiendo` → aprender, `aprobar` y
  `cerrar_dia` → producción, `fallo` → aprender con reintentar. El menú lateral (Inicio,
  Producción, Resultados, Datos de venta) se habilita con `panel.disponible`.
- **D4. Piezas** (`src/ui.tsx`): `Icon` y `Brand` del diseño; `Etiqueta` (medido, estimado,
  supuesto); `Cifra` (valor con su etiqueta, formato chileno); `Boton`, `Tarjeta`, `Cargando`,
  `ErrorCaja`. Mismas clases de Tailwind que el diseño.
- **D5. Servir el build**: `justo/frontend.py` con una vista que entrega `index.html` y los
  archivos de `frontend/dist/` para toda ruta que no empieza con `/api/`; si no hay build, un
  mensaje que dice cómo generarlo.
- **D6. Variables para la prueba**: `settings.py` lee del entorno, además de `backend/.env`,
  `JUSTO_BD` (ruta de la base), `JUSTO_MEDIA` (carpeta de archivos) y `JUSTO_IA=0` (apaga la IA).
  Sin ellas, todo queda como hoy.
- **D7. Prueba de punta a punta**: `frontend/e2e/demo.spec.ts`. El `webServer` de Playwright
  migra una base temporal y levanta `runserver` en el puerto 8766 sirviendo el build. El recorrido
  es el de SC-001 y espera el aprendizaje hasta 90 s.
- **D8. Cifras inventadas**: la prueba también busca en `src/` las cifras del diseño («18%»,
  «4 min», «46%», «16:35», «18 de junio», «8 semanas») y falla si alguna sigue ahí (SC-004).

## Project Structure

```text
frontend/
├── package.json, vite.config.ts, tsconfig.json, index.html, playwright.config.ts
├── src/
│   ├── main.tsx, index.css, App.tsx
│   ├── api.ts, ui.tsx, formato.ts
│   └── pantallas/  Cuenta, Empresa, PrimeraVez, Productos, Aprender, Produccion, Cierre,
│                   Resultados, Datos, Inicio
└── e2e/demo.spec.ts
backend/justo/frontend.py, settings.py, urls.py
```

## Complexity Tracking

Playwright es la única dependencia nueva (de desarrollo), aprobada en la servilleta (decisión 6).
