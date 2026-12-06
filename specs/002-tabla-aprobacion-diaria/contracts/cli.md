# Contrato: script `generar_tabla.py`

```text
python generar_tabla.py --tienda <id> --dia <AAAA-MM-DD> --escenario <clave> [--datos <carpeta>] [--salida <carpeta>]
```

| Argumento | Obligatorio | Valores |
|---|---|---|
| `--tienda` | sí | id de una de las 40 tiendas de la muestra |
| `--dia` | sí | del 2024-06-26 al 2024-07-02 |
| `--escenario` | sí | `frutas` · `panaderia` · `panaderia-recupera` |
| `--datos` | no | carpeta con `train.parquet` y `eval.parquet`; por defecto, la raíz del repositorio |
| `--salida` | no | carpeta donde se escribe la tabla; por defecto `salida/` |

**Salida exitosa**: código 0. Escribe `<salida>/tabla_<tienda>_<dia>.csv` e imprime la ruta, el
número de filas y cuántas filas están «por encargo», con problema de datos y con historia
insuficiente.

**Pedido imposible** (RF-012): código distinto de 0, **ningún archivo escrito** y un mensaje que
dice qué falta: tienda fuera de la muestra, día fuera de rango, escenario desconocido o archivo de
datos no encontrado.

**Garantías**:
- No modifica `notebook/main.ipynb` ni los archivos de datos.
- No hace conexiones de red ni usa credenciales.
