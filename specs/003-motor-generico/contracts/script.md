# Contrato: script `preparar_ejemplo.py`

```text
python preparar_ejemplo.py [--datos <carpeta>] [--salida <carpeta>]
```

| Argumento | Obligatorio | Valores |
|---|---|---|
| `--datos` | no | carpeta con `train.parquet` y `eval.parquet`; por defecto, la raíz del repositorio |
| `--salida` | no | por defecto `salida/ejemplo/` |

**Salida exitosa**: código 0. Escribe los archivos de [tabla-ventas.md](tabla-ventas.md) e
imprime la mejora mínima, mediana y máxima de las 40 tiendas y cuál es la tienda de la demo.

**Error**: si falta un archivo de datos, código distinto de 0, ningún archivo escrito y un mensaje
con la ruta que falta.

**Garantías**: no modifica los datos ni el notebook; no usa la red.
