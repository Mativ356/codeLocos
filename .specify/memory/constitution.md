<!--
Sync Impact Report
- Versión: 3.0.0 → 3.0.1 (PARCHE)
- Motivo del salto: precisión del principio II sin cambio de intención. La regla sigue siendo «solo
  lo que se sabía la noche anterior»; la enumeración ahora incluye todo lo que el motor usa: lo
  registrado hasta d−1 (ventas y stock por hora), los datos fijos del producto (categoría), el
  calendario (día de la semana de d) y lo planificado para d. El calendario se agregó a pedido
  del equipo durante esta enmienda (RO-022).
- Principios modificados: II. Sin mirar el futuro (mismo título; precisión). Se conserva la frase
  sobre validación.
- Secciones añadidas: ninguna (nueva entrada en «Registro de enmiendas»)
- Secciones eliminadas: ninguna
- Origen: hallazgo C4 de la spec 002 (spec 001, RO-015, RO-016 y RO-022)
- Artefactos que revisar: specs/002 (spec.md RN-001 y caso «ya hay datos del día d»; plan.md,
  fila del principio II)
- TODO diferidos: ninguno
-->

# ¿Cuánto producir mañana? (D05 · codeLocos) Constitución

## Core Principles

### I. Simplicidad
Ante dos soluciones que cumplen, se elige la más simple. Es una versión 1: toda complejidad
adicional DEBE justificarse por escrito con un beneficio medido.

### II. Sin mirar el futuro
La recomendación del día d DEBE usar solo lo que se sabía la noche anterior: lo registrado hasta
d−1 (ventas y stock por hora), los datos fijos del producto (categoría), el calendario (día de la
semana de d) y lo planificado para d (feriado, promoción y descuento). Que lo planificado se
conozca de antemano es un supuesto y se declara cada vez que se usa. Toda validación DEBE
respetar ese corte; un resultado que lo viole no es válido.

### III. La persona decide
El sistema recomienda; una persona aprueba o ajusta cada cantidad antes de producir.
Ninguna cantidad se aplica sin esa aprobación.

### IV. Los datos del cliente no se corrigen
Los datos del cliente se auditan y los problemas se avisan; nunca se corrigen ni se rellenan
en silencio. Los valores con problemas no se usan: si el problema está en la venta, la fila se
descarta; si está en otro campo (por ejemplo, un descuento anómalo), solo se deja de usar ese
campo. Siempre se informa cuántos valores se descartaron.

### V. Le gana al método del dueño o no se usa
La recomendación DEBE mejorar al menos 2 % al método actual del dueño, medido con los mismos
datos y la misma métrica. Si no lo logra, se queda el método del dueño.

### VI. Cifras honestas
Cada número publicado DEBE llevar una etiqueta: medido, estimado, supuesto o ilustrativo.
Un número sin etiqueta no se publica.

### VII. Cero alcance fantasma
No se construye nada que no esté en la Especificación. Una idea nueva entra primero a la
Especificación o no entra.

### VIII. Datos con respeto
Sin datos personales. Los datos de terceros se usan con su licencia y se citan. Ningún
secreto (claves, contraseñas, credenciales) queda en el código.

## Alcance y contexto

Motor que recomienda cuánto producir mañana de cada producto perecible (panaderías, frescos,
cocinas). Se valida con datos públicos: FreshRetailNet-50K y Online Retail II. Primer
Hackathon del Comercio 2026, desafío D05.

## Flujo de trabajo

Especificación → plan → tareas → implementación. Cada plan y cada revisión DEBEN verificar
los ocho principios; una violación se corrige o se justifica por escrito antes de avanzar.

## Governance

Esta constitución prevalece sobre cualquier otra práctica del proyecto. Una enmienda requiere
acuerdo del equipo, quedar escrita aquí y actualizar la versión: MAYOR si quita o redefine un
principio, MENOR si agrega uno o amplía su alcance, PARCHE si solo aclara redacción.

**Registro de enmiendas**

- 2.0.0 (2026-12-06): principio IV redefinido; se descartan valores, no filas enteras, salvo
  que el problema esté en la venta. Motivo: análisis C1 de la spec 002 y comportamiento medido
  del motor (spec 001, RO-008).
- 3.0.0 (2026-12-06): principio II redefinido; además de las ventas hasta d−1 se puede usar lo
  planificado para d (feriado, promoción y descuento), declarado como supuesto cada vez que se
  usa. Motivo: hallazgo C3 de la spec 002, comportamiento medido del motor (spec 001, RO-005) y
  supuesto S-02.
- 3.0.1 (2026-12-06): precisión del principio II sin cambio de intención; la lista de lo que se
  sabía la noche anterior incluye el stock por hora hasta d−1, la categoría del producto y el día
  de la semana de d. Motivo: hallazgo C4 de la spec 002 (spec 001, RO-015, RO-016 y RO-022).

**Version**: 3.0.1 | **Ratified**: 2026-12-06 | **Last Amended**: 2026-12-06
