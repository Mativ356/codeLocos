# Implementation Plan: Motor genérico

**Branch**: `003-motor-generico` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-motor-generico/spec.md`

## Summary

Un módulo nuevo, `produccion/generico.py`, arma las matrices del motor a partir de una tabla de
ventas cualquiera y repite la secuencia de `cliente_a.correr_motor` más el diagnóstico de la
celda 42, sin cambiar ninguna función existente. Para mañana agrega una columna vacía y llama a
los mismos modelos. Un script, `preparar_ejemplo.py`, genera desde FreshRetailNet la empresa de
ejemplo, la medición de las 40 tiendas, la tienda mediana y los 7 archivos diarios. La puerta es
una prueba de igualdad con el cliente A.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1, pyarrow 26.0.1 (las de
`requirements.txt`; no se agrega ninguna)

**Storage**: archivos; lee `train.parquet` y `eval.parquet`, escribe los CSV en `salida/ejemplo/`
(ignorada por git) y la mejora de las 40 tiendas en `docs/mejora-por-tienda.md` (sí se sube)

**Testing**: `unittest`, como el resto del repositorio

**Target Platform**: Windows y Linux, sin red

**Project Type**: librería (módulo de Python) más un script

**Performance Goals**: una tienda (unos 60 productos, 90 días) en menos de 30 segundos (SC-004)

**Constraints**: no cambiar `nucleo.py`, `cliente_a.py`, `tabla.py` ni `exportar.py`

**Scale/Scope**: hasta 2.481 series × 91 columnas: 90 días más mañana (la empresa de ejemplo)

## Constitution Check

*GATE: pasa antes de la Fase 0 y se revisó de nuevo después de la Fase 1.*

| Principio | Cómo lo cumple el diseño | Cómo se verifica |
|---|---|---|
| I. Simplicidad | Un módulo y un script; sin dependencias nuevas; reutiliza `nucleo.py` y `armar_filas` | `requirements.txt` no cambia; revisión de la estructura de abajo |
| II. Sin mirar el futuro | Mañana usa lo registrado hasta hoy, la categoría, el calendario y lo planificado para mañana, que llega aparte y se declara en `supuestos` (D1, D3) | Prueba de alterar los días desde mañana (SC-002); columna vacía que daría NaN si se leyera; prueba de `supuestos` |
| III. La persona decide | Solo se sugiere; la decisión la toma la app (spec 004) | La salida no tiene ningún campo de aprobación |
| IV. Los datos no se corrigen | No se rellena ni cambia ninguna venta; el descuento anómalo se deja de usar como campo (RO-008); sin columnas de stock no se corrigen quiebres y se avisa; «sin fila = venta 0» es una regla declarada (RN-005) y se cuenta en `ceros_asumidos` | Prueba «sin columnas de stock»; prueba de `ceros_asumidos` |
| V. Le gana al dueño o no se usa | Elección por tipo con margen de 2 % (RO-026); con menos de 90 días, todo con el dueño (D4, D7) | Pruebas de las franjas; igualdad con el cliente A |
| VI. Cifras honestas | Diagnóstico `medido`, pronóstico y cantidad `estimado`, escenario `supuesto`; texto propio para la franja del dueño (D7) | Revisión del contrato de salida |
| VII. Cero alcance fantasma | Sin pantallas, cuentas, IA ni lectura de archivos subidos (specs 004 y 005); sin cambiar reglas del motor | Revisión: solo los archivos de abajo |
| VIII. Datos con respeto | La tabla no trae personas; datos de terceros con licencia y cita, fuera del repositorio | `git status` sin `.parquet` ni `.csv` |

**Resultado**: pasa. No hay violaciones que justificar.

## Decisiones (resumen; el detalle está en [research.md](research.md))

1. **Entrada**: tabla larga y lo planificado para mañana aparte (D1).
2. **Matrices iguales a las del cliente A**, con venta 0 donde no hay fila (D2).
3. **Mañana con una columna vacía (NaN)**: ningún modelo la lee (D3).
4. **Franjas**: menos de 14 días no alcanza; 14 a 89, dueño; desde 90, motor (D4). 90 es lo que midió el notebook.
5. **Misma secuencia que `correr_motor` más el diagnóstico de la celda 42** (D5).
6. **La igualdad se prueba en el primer día** de la prueba final (D6).
7. **Texto propio para la franja del dueño** (D7).
8. **Historia del producto desde su primera venta**, sin cambiar lo que ven los modelos (D8).
9. **Script de ejemplo** en la raíz, con salida en `salida/ejemplo/` (D9).
10. **Pruebas solo con datos reales**; sin datos, fallan (D10).

## Project Structure

### Documentation (this feature)

```text
specs/003-motor-generico/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── tabla-ventas.md      # entrada y archivos de ejemplo
│   ├── modulo.md            # función pública y su salida
│   └── script.md            # preparar_ejemplo.py
└── tasks.md                 # lo crea /speckit-tasks
```

### Source Code (repository root)

```text
produccion/
├── nucleo.py, cliente_a.py, tabla.py, exportar.py   # sin cambios
└── generico.py                                       # nuevo
preparar_ejemplo.py                                   # nuevo, junto a generar_tabla.py
docs/
└── mejora-por-tienda.md                              # nuevo, lo escribe preparar_ejemplo.py
tests/
└── test_generico.py                                  # nuevo
```

**Structure Decision**: se sigue la estructura de la spec 002: lógica en `produccion/`, scripts en
la raíz y pruebas en `tests/`.

## Complexity Tracking

Sin violaciones.
