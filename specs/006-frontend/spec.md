# Feature Specification: Frontend conectado a la API

**Feature Branch**: `006-frontend`

**Created**: 2026-12-07

**Status**: Implementada

**Input**: [servilleta.md](servilleta.md), aprobada el 2026-12-07 con sus 6 decisiones.

## Resumen

Las pantallas diseñadas en Figma, conectadas a la API de las specs 004 y 005. Cada dato que se
ve sale de la API, con su etiqueta; lo que el diseño muestra y la app no hace se quita. Cubre el
recorrido de la demo de la spec 004 (SC-001) en un navegador.

## Historias

### Historia A - Entrar y configurar la empresa (P1)

La persona se registra o inicia sesión, define su empresa en 2 pasos y llega a su panel. Al volver,
la app la lleva al paso en que quedó (`GET /api/panel`).

1. **Given** una cuenta nueva, **When** completa los 2 pasos, **Then** ve el panel con «subir
   ventas» disponible y lo demás bloqueado.
2. **Given** un correo ya registrado o una contraseña mal escrita, **When** envía el formulario,
   **Then** ve el mensaje de la API junto al campo.

### Historia B - Subir y revisar la historia (P1)

Sube su archivo, confirma las columnas con la vista previa, ve el veredicto con la explicación y
los problemas, y confirma la duración de sus productos.

1. **Given** la demo, **When** la sube, **Then** ve las columnas propuestas, de dónde salió la
   propuesta (IA o reglas) y, si las hay, las columnas que parecen datos de personas.
2. **Given** un archivo rechazado o que no se lee, **When** termina la revisión, **Then** ve los
   motivos y qué hacer con los textos de la API.
3. **Given** el veredicto, **When** lo lee, **Then** ve la explicación con su marca («escrito
   por IA» o no) y cada problema con su conteo y su descarga.
4. **Given** sus productos, **When** cambia duraciones o marca «no lo vendo» y confirma, **Then**
   la app aprende y avisa cuando termina.

### Historia C - Aprobar la producción (P1)

Ve la producción del día que dice la API, con la franja de «¿me sirve?», cambia cantidades con su
motivo, escribe un número en las filas sin sugerencia, aprueba y descarga la planilla.

1. **Given** la producción del 26-06-2024, **When** la abre, **Then** ve la fecha, las pestañas
   con sus conteos y cada cifra con su etiqueta.
2. **Given** un cambio sin motivo, **When** lo guarda, **Then** la app pide el motivo.
3. **Given** el detalle de un producto, **When** lo abre, **Then** ve su serie real.

### Historia D - Cerrar el día y ver cómo resultó (P1)

Sube las ventas del día aprobado, responde si produjo lo aprobado, revisa lo deducido, marca si
fue un día fuera de lo normal, guarda y ve cómo resultó. Después ve la producción del día
siguiente.

### Historia E - Resultados y mis datos (P2)

Ve el último día cerrado en «Resultados»; en «Datos de venta», sus archivos, la historia en CSV,
y puede borrar su cuenta con su contraseña.

## Requisitos

- **RF-001**: Ninguna cifra en pantalla puede estar escrita en el código: todas vienen de la API.
  Las que la API marca como **estimado** o **supuesto** se muestran con esa marca.
- **RF-002**: Los textos para la persona que la API entrega (mensajes de error, motivos,
  explicaciones, avisos) se muestran tal cual.
- **RF-003**: Se quita del diseño lo que la app no hace (servilleta, decisión 3).
- **RF-004**: Se corrigen los textos de la lista de la spec 004 y se muestran los campos de la 005
  (servilleta, decisión 5).
- **RF-005**: La sesión y el CSRF funcionan igual en desarrollo (proxy de Vite) y en la entrega
  (Django sirve `frontend/dist/`).
- **RF-006**: Mientras la app aprende, la pantalla consulta el estado cada pocos segundos y no
  muestra un avance inventado.
- **RF-007**: Si la API responde un error, la pantalla lo muestra y la persona puede reintentar;
  nunca queda en blanco.

## Success Criteria

- **SC-001**: Una prueba de Playwright recorre la demo en un navegador contra el servidor: crea la
  cuenta y la empresa, sube `tienda_demo.csv`, confirma, aprende, ve la producción del
  26-06-2024, cambia una cantidad con motivo, aprueba, cierra con `dia_2024-06-26.csv`, ve cómo
  resultó y la producción del 27-06-2024.
- **SC-002**: `npm run build` pasa con TypeScript estricto.
- **SC-003**: Las suites del backend y de la raíz siguen pasando.
- **SC-004**: En el código del frontend no queda ninguna de las cifras inventadas del diseño
  (se revisa con una búsqueda en la prueba).

## Assumptions

- Un local por empresa en la demo; con varios locales la producción se muestra por local, como
  la entrega la API.
- La prueba de punta a punta corre sin IA (sin red y repetible); la IA se probó en la spec 005.
