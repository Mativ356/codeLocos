# Quickstart: API web

Cómo levantar el backend y comprobar el recorrido de la demo. Las rutas y respuestas están en
[contracts/api.md](contracts/api.md).

## Requisitos

- Python 3.12 y las dependencias de `requirements.txt` (`pip install -r requirements.txt`).
- Los datos de ejemplo de la spec 003: `python preparar_ejemplo.py` (necesita `train.parquet` y
  `eval.parquet`; ver «Datos» en el README). Deja `salida/ejemplo/tienda_demo.csv` y
  `salida/ejemplo/dia_2024-06-26.csv`.

## Levantar el backend

```bash
cp backend/.env.example backend/.env     # y poner una clave propia en DJANGO_SECRET_KEY
cd backend
python manage.py migrate
python manage.py runserver
```

`backend/.env`, `backend/db.sqlite3` y `backend/media/` no se suben (RN-013).

## Recorrido de la demo (SC-001)

Con una sesión del navegador o con `curl` y un archivo de cookies:

1. `GET /api/csrf`, luego `POST /api/cuenta/registro` → `siguiente: "empresa"`.
2. `PUT /api/empresa` con rubro `panaderia_pasteleria` y un local → `GET /api/panel` da `paso:
   "subir_ventas"`.
3. `POST /api/ventas/archivos` con `tienda_demo.csv` → la propuesta asigna `fecha`, `producto`,
   `cantidad`, `local` y `categoria`.
4. `POST /api/ventas/archivos/{id}/revision` con esa asignación → `aprobado`, del 28-03-2024 al
   25-06-2024, 90 días, 33 productos y 1 local.
5. `POST /api/productos/confirmar` → corrida `en_cola`; `GET /api/corrida` hasta `listo` (menos de
   60 s, SC-006).
6. `GET /api/diagnostico` → mejora 0,201 (`medido`), igual que la tienda 768 en
   `docs/mejora-por-tienda.md`.
7. `GET /api/produccion` → fecha 2024-06-26, 33 filas, 1 «sin sugerencia».
8. `PATCH /api/produccion/filas/{id}` en una fila con motivo `evento`; escribir un número en la
   fila «sin sugerencia»; `POST /api/produccion/aprobar` → `aprobada`;
   `GET /api/produccion/planilla.csv` trae solo filas aprobadas.
9. `POST /api/cierre/archivo` con `dia_2024-06-26.csv` → 33 líneas del día;
   `POST /api/cierre/deducir` con `produjo_lo_aprobado: true`; `POST /api/cierre`.
10. `GET /api/resultados` → estado y quién acertó en la fila cambiada; `GET /api/corrida` hasta
    `listo`; `GET /api/produccion` → fecha 2024-06-27.

## Pruebas

```bash
python -m unittest                       # las 76 de antes (SC-007), desde la raíz
cd backend && python manage.py test      # las de esta spec
```

Si falta `salida/ejemplo/`, las pruebas que la usan fallan con el mensaje de cómo generarla.
