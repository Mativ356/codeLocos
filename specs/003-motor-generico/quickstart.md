# Quickstart: Motor genérico

## Requisitos

- Entorno con `requirements.txt` instalado.
- `train.parquet` y `eval.parquet` en la raíz del repositorio (ver README, sección «Datos»).

## 1. Las pruebas

```bash
python -m unittest
```

Esperado: pasan las 36 pruebas existentes y las nuevas de `tests/test_generico.py`, entre ellas:
- igualdad con el cliente A en las 2.481 series (RN-002, SC-001);
- alterar los días desde mañana no cambia la sugerencia (SC-002);
- las tres franjas de historia, en sus bordes (13, 14, 42, 89 y 90 días).

## 2. Los datos de ejemplo

```bash
python preparar_ejemplo.py
```

Esperado: los archivos de [contracts/tabla-ventas.md](contracts/tabla-ventas.md) en
`salida/ejemplo/`, la tabla de las 40 tiendas en `docs/mejora-por-tienda.md`, y en pantalla la mejora mínima, mediana y máxima de las 40 tiendas y la tienda
de la demo.

## 3. Una sugerencia a mano

Con la tabla de la tienda de la demo y el escenario `panaderia`, `sugerir` debe devolver:
- franja `motor` y mañana = 2024-06-26;
- una fila por producto con las columnas de la spec 002 más `Local`;
- un diagnóstico con WAPE del agente y del dueño, marcado `medido`;
- `quiebres_corregidos` en falso, porque la tabla no trae columnas de stock, y ese aviso en `avisos`;
- `supuestos` con el escenario elegido;
- todo en menos de 30 segundos (SC-004).
