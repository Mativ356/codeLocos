# Contrato: módulo `produccion/generico.py`

```text
sugerir(tabla, escenario, manana=None) -> Resultado
```

| Argumento | Qué es |
|---|---|
| `tabla` | tabla de ventas ([tabla-ventas.md](tabla-ventas.md)) |
| `escenario` | `frutas`, `panaderia` o `panaderia-recupera` |
| `manana` | opcional: lo planificado para mañana por local y producto |

**Devuelve** el resultado descrito en [data-model.md](../data-model.md).

**Errores** (sin resultado parcial):
- falta `fecha`, `producto` o `cantidad`;
- cantidades negativas o no numéricas, o filas repetidas para el mismo local, producto y día;
- escenario desconocido.

**Garantías**:
- No cambia la tabla que recibe.
- No lee ni escribe archivos, no usa la red ni credenciales.
- Con la misma entrada, devuelve el mismo resultado.
