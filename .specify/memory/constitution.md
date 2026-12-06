<!--
Sync Impact Report
- Versión: plantilla sin completar → 1.0.0 (primera ratificación)
- Principios: 5 marcadores de plantilla → 8 principios definidos (I a VIII)
- Secciones añadidas: Alcance y contexto; Flujo de trabajo
- Secciones eliminadas: ninguna
- TODO diferidos: ninguno
-->
# ¿Cuánto producir mañana? (D05 · codeLocos) Constitución

## Core Principles

### I. Simplicidad
Ante dos soluciones que cumplen, se elige la más simple. Es una versión 1: toda complejidad
adicional DEBE justificarse por escrito con un beneficio medido.

### II. Sin mirar el futuro
La recomendación para el día d DEBE usar solo datos anteriores a d. Toda validación DEBE
respetar ese corte; un resultado que lo viole no es válido.

### III. La persona decide
El sistema recomienda; una persona aprueba o ajusta cada cantidad antes de producir.
Ninguna cantidad se aplica sin esa aprobación.

### IV. Los datos del cliente no se corrigen
Los datos del cliente se auditan y los problemas se avisan, nunca se corrigen ni se
rellenan en silencio. Las filas con problemas no se usan y su número se informa.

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

**Version**: 1.0.0 | **Ratified**: 2026-12-06 | **Last Amended**: 2026-12-06
