# Implementation Plan: IA en la revisión del archivo

**Branch**: `005-ia-revision` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/005-ia-revision/spec.md`

## Summary

Una app nueva de Django, `backend/ia/`, con un cliente HTTP para el endpoint compatible con
OpenAI de Model Studio (principal y respaldo) y las tres partes: columnas, duración y explicación.
Cada parte es un módulo que arma lo que se manda, llama al cliente, valida la respuesta y, si no
sirve, devuelve lo de las reglas. Las vistas de la 004 las llaman en dos lugares: al subir el
archivo (columnas) y al revisarlo (duración y explicación, en paralelo y antes de la transacción).
Un filtro local de datos de personas corre siempre. Las pruebas usan un transporte falso que
guarda lo que se mandó; la medición con los modelos reales es un comando aparte.

Por ser una funcionalidad chica sobre la 004, la investigación, el modelo de datos y el contrato
van en este plan, en vez de en archivos separados.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: ninguna nueva. El cliente usa `urllib.request` y `json` de la
biblioteca estándar (D1).

**Storage**: dos campos nuevos (D7). La explicación va en el JSON `ArchivoVentas.revision` que ya
existe.

**Testing**: pruebas de Django en `backend/ia/tests/`, con el transporte falso (D2). Sin red.

**Target Platform**: el mismo backend de la 004.

**Performance Goals**: tiempo máximo de 15 s por llamada (RF-003). La duración y la explicación
se piden a la vez (D6).

**Constraints**:
- **Las pruebas nunca llaman a la red**: con `manage.py test`, la IA queda apagada aunque
  `backend/.env` tenga la clave (D3).
- **Ninguna llamada dentro de una transacción**: con SQLite en modo IMMEDIATE, esperar la red
  dentro de `transaction.atomic()` bloquearía la base para todas las empresas.

## Constitution Check

| Principio | Cómo se cumple |
|---|---|
| I. Simplicidad | Sin dependencias nuevas; cada parte queda encendida solo si la medición muestra que mejora a las reglas (RN-005) |
| II. Sin mirar el futuro | No toca el motor ni las fechas |
| III. La persona decide | Columnas y duraciones quedan como propuesta hasta que la persona confirma |
| IV. Datos no se corrigen | La IA no cambia líneas ni cifras; el veredicto sigue siendo de las reglas |
| V. Le gana al dueño | No cambia el motor |
| VI. Cifras honestas | La explicación pasa la validación de números o se reemplaza por la de reglas (D5) |
| VII. Cero alcance fantasma | Solo las tres partes de la spec |
| VIII. Datos con respeto | Se manda lo mínimo (RF-006); las columnas con RUT, correo o teléfono no salen (D4); se declara qué se manda y a quién |

## Decisiones

- **D1. Cliente con la biblioteca estándar.** El endpoint es compatible con OpenAI, pero el SDK
  de OpenAI sería una dependencia para una sola llamada `POST /chat/completions`. `ia/proveedor.py`
  arma el cuerpo con `model`, `messages`, `temperature: 0` y
  `response_format: {"type": "json_object"}`, y lee `choices[0].message.content`. Así se probó el
  2026-12-07 con los dos modelos.
- **D2. Transporte falso en las pruebas.** Toda llamada sale por `ia.proveedor.enviar(url, clave,
  cuerpo, tiempo)`. Las pruebas la reemplazan con `mock.patch` por un falso que guarda cada cuerpo
  mandado y responde lo que la prueba diga, incluidos errores y tiempos agotados. Así se prueba
  qué se manda (SC-002) sin red.
- **D3. Configuración** en `settings.py`, desde `backend/.env`:
  - `IA_BASE_URL`, `DASHSCOPE_API_KEY`, `IA_MODELO`, `IA_MODELO_RESPALDO`, `IA_EXTRAS` (JSON) e
    `IA_TIMEOUT` (15);
  - `IA_PARTES`: las partes encendidas, separadas por coma. Por omisión, las tres; la medición
    decide cuáles quedan (RN-005);
  - `IA_TANDA`: productos por llamada de duración (40);
  - `IA_ACTIVA`: verdadero si hay clave y no se están corriendo las pruebas (`manage.py test`).
    Las pruebas que usan la IA la encienden con `override_settings`.
- **D4. Datos de personas** (`ia/privacidad.py`, RN-004): para cada columna se miran los primeros
  20 valores con texto. Si más de la mitad parece RUT, correo o teléfono, la columna se marca con
  ese motivo. Corre siempre, con o sin IA (RF-007).
- **D5. Validación de la explicación** (`ia/explicacion.py`, RF-017):
  - los números permitidos son todos los que aparecen en el JSON mandado, separando las fechas en
    sus partes («2024-06-25» permite 2024, 6 y 25);
  - cada número del texto, con los puntos de miles quitados y la coma decimal como punto, tiene
    que estar entre los permitidos;
  - el texto tiene que tener entre 1 y 180 palabras.

  La explicación por reglas junta el veredicto, los textos de los motivos, cada problema con su
  título, su conteo y su explicación, y las observaciones. Son textos que la 004 ya escribe.
- **D6. Duración y explicación a la vez.** Al revisar se piden juntas con
  `concurrent.futures.ThreadPoolExecutor` (biblioteca estándar), antes de abrir la transacción.
  Las tandas de duración también van en paralelo, hasta 4 a la vez. Ninguna de esas tareas toca la
  base.
- **D7. Campos nuevos**:
  - `ArchivoVentas.origen_propuesta`: `ia` o `reglas`, y vacío en los archivos de antes;
  - `ArchivoVentas.columnas_excluidas`: lista JSON de `{columna, motivo}` (D4);
  - `Producto.duracion_origen`: `ia` o `regla`, por omisión `regla`; `persona` si la persona la
    cambia (decisión de T005).

  Van en una migración de `ventas` (0002).
- **D8. Qué pide cada parte** (todas en español y en JSON):
  - **columnas**: `{"encabezados": [...], "ejemplos": {columna: [hasta 5 valores]}}` →
    `{"fecha", "producto", "cantidad", "local", "categoria"}`, con un nombre de columna o `null`;
  - **duración**: `{"rubro": ..., "productos": [{"nombre", "categoria"}]}` →
    `{"duraciones": {nombre: "un_dia" | "varios_dias"}}`;
  - **explicación**: la revisión sin las descargas → `{"texto": ...}`.
- **D9. Jev en la medición.** `medir_ia` también pregunta a Jev, producto por producto, si se vende
  el mismo día en que se hace (`noul`), con un umbral de 0,8: por encima es «1 día», bajo 0,2 es
  «varios días» y entre medio queda sin propuesta. Si mide mejor que qwen, se conecta en una tarea
  aparte; si no, queda fuera (decisión 2).
- **D10. Conjuntos de prueba** en `backend/ia/conjuntos/`, en JSON y marcados `ilustrativo`:
  `encabezados.json` (unos 15 juegos con trampas), `productos.json` (unos 60 con su duración) y
  las revisiones, que se arman al correr con las de la demo y las de los archivos con problemas.

## Contrato (cambios sobre el de la 004)

- **`POST /api/ventas/archivos`** suma:
  ```json
  {"origen_propuesta": "ia",
   "columnas_excluidas": [{"columna": "RUT Cliente", "motivo": "rut"}],
   "ia": {"usada": true, "aviso": "Para proponer las columnas se mandaron los encabezados y hasta 5 valores por columna a Model Studio (Alibaba Cloud). Las columnas que parecen datos de personas no se mandaron."}}
  ```
  `ia` es `{"usada": false, "aviso": null}` sin IA.
- **`GET /api/ventas/archivos/{id}`**, sin revisar, suma `origen_propuesta` y
  `columnas_excluidas`.
- **`POST /api/ventas/archivos/{id}/revision`** y `GET /api/ventas/archivos/{id}` revisado suman:
  ```json
  {"explicacion": {"texto": "...", "origen": "ia", "aviso": "Texto escrito por IA a partir de la revisión; las cifras son las de la revisión."}}
  ```
- **`GET /api/productos`**: cada producto suma `duracion_origen` (`ia` o `regla`).
- **Etiquetas**: la explicación es texto, sin etiqueta; las cifras que nombra son las de la
  revisión, que ya llevan la suya.

## Project Structure

```text
backend/ia/
├── apps.py
├── proveedor.py        # cliente: principal → respaldo, tiempo máximo, JSON (D1, D2)
├── privacidad.py       # RUT, correo y teléfono (D4)
├── columnas.py         # propuesta de columnas (RF-009, RF-010)
├── duracion.py         # duración por tandas (RF-012, RF-013)
├── explicacion.py      # explicación y su validación (RF-016, RF-017)
├── conjuntos/          # conjuntos ilustrativos para medir (D10)
├── management/commands/medir_ia.py
└── tests/
backend/ventas/          # vistas y migración 0002 (D7)
backend/jornadas/views.py  # `duracion_origen` en GET /api/productos
```

## Complexity Tracking

Sin desviaciones. El paralelismo de D6 es de la biblioteca estándar y se justifica por el tiempo:
pedir la duración y la explicación una tras otra sumaría sus tiempos en la misma petición.
