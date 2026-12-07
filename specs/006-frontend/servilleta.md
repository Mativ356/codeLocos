# Servilleta 006 · Conectar las pantallas de Figma a la API

## Qué quiero

Que las pantallas diseñadas en Figma (`Pronóstico Justo/src/App.tsx`) funcionen de verdad contra
la API de las specs 004 y 005: una persona entra al navegador, se registra, sube la demo, confirma
columnas y productos, ve la producción del 26-06-2024, la aprueba, cierra el día con
`dia_2024-06-26.csv` y ve cómo resultó. Sin datos simulados: cada cifra en pantalla sale de la
API, con su etiqueta (principio VI).

El diseño se respeta: mismos colores, tipografía, tarjetas y textos, salvo los que hay que
corregir (abajo). El motor y la API no cambian, salvo lo mínimo para servir el frontend.

## Qué hay hoy en el diseño

- **Cuenta:** registro e inicio de sesión.
- **Empresa:** 2 pasos (negocio y local).
- **Primera vez:** panel vacío, subir, subiendo, columnas, revisando, veredicto (aprobado, con
  observaciones, rechazado, no se lee), productos, «Justo aprendió».
- **Producción:** tabla con sugerencia, semana pasada y «por qué»; filtros, búsqueda, aprobar,
  exportar, detalle de un producto con su gráfico.
- **Cierre del día** (2 pasos) y «Así resultó el día».

Todo con datos fijos en el código y escenarios simulados.

## Decisiones para aprobar

1. **Dónde vive:** `frontend/` dentro del repo, copiado del proyecto de Figma Make. Se quitan los
   plugins de Figma de `vite.config.ts` (solo sirven dentro de Figma) y se agrega un proxy de
   `/api` al Django local, así las cookies de sesión y CSRF funcionan sin CORS. La carpeta
   `Pronóstico Justo/` no se toca.
2. **Cómo se abre la demo:** para desarrollar, `npm run dev` + `runserver`. Para la entrega,
   `npm run build` y Django sirve `frontend/dist/` en `/`: una sola dirección,
   `http://127.0.0.1:8000/`.
3. **Lo que el diseño muestra y la app no hace se quita** (principio VII, cero alcance fantasma):
   - «Continuar con Google», «¿La olvidaste?», la campana, «Equipo» y «Configuración»
     («Ambas cosas» en el modo del negocio se queda: la API lo tiene);
   - los escenarios simulados al subir (en su lugar, «Descargar plantilla»);
   - las cifras inventadas: «18% menos error», «4 min», «100%», «Margen 46%», «Martes 18 de
     junio», «Tu equipo ya puede consultarla». Cada una se reemplaza por la de la API o se quita.
4. **Pantallas que la API tiene y Figma no diseñó**, armadas con las piezas del mismo diseño
   (tarjetas, tablas, botones), sin inventar estilos:
   - **Inicio:** el panel (`/api/panel`);
   - **Resultados:** `/api/resultados`;
   - **Datos de venta:** los archivos subidos, la historia en CSV y borrar la cuenta.
5. **Textos que corregir** (lista de la spec 004 y lo nuevo de la 005):
   - «8 semanas» → 14 días para empezar y 90 para el motor completo;
   - primero se cierra el día y después se aprueba el siguiente, con las fechas de la API
     («Producción del 26-06-2024»), no «mañana» ni «lunes 17»;
   - «Se agotó a las 16:35» → «se agotó»; «corte de luz» no existe; Excel solo `.xlsx`;
   - los 4 pasos de «aprender» se muestran como lo que hace la app, no como avance en vivo;
   - «valor típico» → «valor típico de tu rubro (supuesto)»;
   - la 005: de dónde salió la propuesta de columnas (IA o reglas) y qué se mandó; las columnas
     que parecen datos de personas; la explicación con su marca «escrito por IA»; de dónde salió
     cada duración.
6. **Cómo se prueba:** `npm run build` (TypeScript estricto) tiene que pasar, y una prueba de punta
   a punta con **Playwright** recorre la demo en un navegador real contra el servidor: registrarse,
   subir, confirmar, aprobar, cerrar y ver cómo resultó. Es una dependencia de desarrollo nueva
   (unos 150 MB con el navegador); la alternativa es un recorrido manual anotado, que es más
   barato pero no se repite solo.

## Qué queda fuera

- Celular: el diseño ya es responsivo; no se rediseña.
- Rutas que la API no tiene (equipo, varios usuarios, recuperar contraseña, editar la empresa).
- Cambiar el motor o las reglas de la revisión.

## Tiempo

Unas 2 horas para la app y la prueba, antes de los materiales de entrega (18:00).
