# Specification Quality Checklist: API web

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-07
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- La spec nombra formatos de archivo (CSV, `.xlsx`), el hash de la contraseña y los archivos de
  la demo porque son requisitos que ve la persona o que fija la constitución, no decisiones de
  implementación. Django, la base de datos, las rutas de la API y el hilo del motor van en el plan.
- Las historias de esta spec van con letras (A a H) para no confundirlas con HU-01 a HU-66 de
  `docs/historias-de-usuario.md`.
- La regla «quién acertó» (RN-010) generaliza la de la servilleta para cuando lo producido no es
  lo aprobado; con lo producido igual a lo aprobado da lo mismo que la servilleta.
- RF-039 agrega algo que la servilleta no decía: el día cerrado queda en la historia con venta 0
  para los productos sin líneas; sin eso, cerrar un día sin ventas no avanzaría la fecha.
- SC-006 (60 segundos) es una meta: la spec 003 midió 17 a 24,5 s para el motor con 90 días.

## Revisión independiente (2026-12-07)

Un revisor que no escribió la spec encontró 0 críticos, 3 altos, 11 medios y 5 bajos. Se
corrigieron todos:

- **Altos**: volver a cerrar un día chocaba con «solo el día de la última producción» (RF-032);
  el motor toma el rango de fechas de la tabla que recibe, así que quitar productos podía mover la
  fecha sugerida (nueva RN-015, verificado en `generico.armar_matrices`); un archivo del cierre sin
  líneas de ese día se aceptaba en silencio (ahora se rechaza, RF-034).
- **Medios**: estados de la corrida que el motor sí permite observar (RF-020); el 2 % se aplica
  por tipo de demanda (D3, verificado en `elegir_por_tipo`); orden de los estados de «cómo
  resultó» y filas sin sugerencia (RN-009, RN-010, RF-028); volver a cerrar con una corrida en
  curso; lo producido de los productos de varios días (RF-035); productos confirmados después
  (RF-019); días que se saltan y cierre «el local no abrió»; tabla de cobertura completada (HU-14
  y HU-17 pasan a «en parte», se agregan las rutas 4 a 8 y HU-63 a HU-66); nombres con datos de
  clientes (RN-012); separador decimal (RF-011); columnas para detectar repetidas (RF-012).
- **Bajos**: etiquetas de la cantidad aprobada y de «quién acertó» (RN-011); redondeo desde el
  valor con 1 decimal y la mitad hacia arriba (RN-003, RN-008); series sin motor (RF-027); la fila
  «sin sugerencia» de la demo en SC-001; desempate de «los 3 que más sobraron» (RF-043).

## Análisis de consistencia (2026-12-07)

`/speckit-analyze` sobre spec, plan y tareas encontró 1 crítico, 5 altos, 12 medios y 15 bajos.
Se corrigieron todos en los documentos antes de implementar:

- **Crítico**: el contrato devolvía cifras sin etiqueta; ahora cada respuesta trae `etiquetas` y
  el contrato cierra con la tabla «Etiquetas» por ruta (RN-011, T026, T057).
- **Altos**: las cantidades se guardan como número de punto flotante, sin redondear (RF-011);
  RF-040 dice lo mismo que RF-032 sobre volver a cerrar; la aceptación 3 de la Historia D separa
  el detalle por tipo del conteo por origen; las correcciones del cierre van por local y producto;
  la limpieza de originales corre como máximo una vez por hora para todas las empresas (SC-005,
  D8).
- **Medios y bajos**: corridas a medias detectadas por el proceso del servidor (D10); filas en 0
  en los extremos del rango con su supuesto corregido (D9); `409 sin_empresa`,
  `producto_confirmado`, `sin_productos_motor`, `fila_aprobada` y `original_vencido`; no se guarda
  el nombre del archivo ni los encabezados sin asignar (RF-048); pestañas de la producción
  (RF-025); el aviso de día incompleto se calcula al leer; orden de la Fase 5 para que
  `reglas.propuesta` exista antes de `armar_filas`; pruebas con dos locales, reasignación de
  columnas, `dia_raro`, `historia.csv` y la igualdad también contra `tienda_demo.csv` leído
  directo.
