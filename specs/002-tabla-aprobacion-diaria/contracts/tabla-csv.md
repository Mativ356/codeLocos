# Contrato: archivo exportado `tabla_<tienda>_<dia>.csv`

- **Codificación**: UTF-8 con BOM.
- **Separador**: `;`. **Decimal**: coma, siempre un decimal (`0,0`, `12,3`).
- **Estructura**:

```text
Tienda;57
Día a producir;2024-06-26
Ventas usadas hasta;2024-06-25
Modelo entrenado con datos hasta;2024-06-25
Supuesto;El feriado, la promoción y el descuento del día se conocen de antemano.
Escenario de costos (supuesto);Panadería: margen 60 %, lo que sobra se bota
Generada el;2026-12-07 18:05
Unidades;escala de los datos de origen, no unidades enteras
Cómo decidir;escriba «ok» para aprobar o un número para producir otra cantidad

Producto;Categoría;Por encargo;Problema de datos;Origen de la sugerencia;Cantidad sugerida (estimado);Lo que haría el dueño (medido);Explicación;Decisión
768;5;;Descuento anómalo en 2 días (medido);motor;1,4;1,1;Venta esperada 1,2 (estimado), sugerida 1,4 (estimado): en este producto el pronóstico suele quedarse corto; cuesta más que falte. Revisar datos.;
...
```

*Las filas de ejemplo son `ilustrativo`, no salidas reales.*

- **Valores permitidos**:
  - Por encargo: `sí` o vacío.
  - Origen: `motor`, `método del dueño`, `sin sugerencia` o `historia insuficiente`.
  - Decisión: siempre vacío.
- **Campos con `;` o comillas**: se encierran entre comillas dobles (regla estándar del formato).
- Cada criterio CA-01 a CA-17 de la spec se comprueba sobre este archivo (ver quickstart.md).
