# Implementation Plan: API web

**Branch**: `004-api-web` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-api-web/spec.md`

## Summary

Un backend en Django y Django REST Framework, en `backend/`, con cuatro apps: cuentas, empresas,
ventas y jornadas. La API recorre las rutas 1 y 2 de las historias: cuenta, empresa, archivo de
ventas con su revisión, productos, motor en segundo plano, producción con aprobación, cierre del
día y cómo resultó. El motor es el de la spec 003 (`produccion/generico.py`), sin cambios. La
lectura de archivos, la revisión y las reglas del cierre son módulos sin Django, probados aparte.
La puerta es la prueba del recorrido completo de la demo y la igualdad con `generico.sugerir`.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**:
- **Nuevas**: Django 6.1.4 y djangorestframework 3.18.3, con versión fija (D2).
- **Ya estaban**: pandas, numpy, scikit-learn y openpyxl.

**Storage**:
- SQLite en `backend/db.sqlite3`, con WAL (D11).
- Los archivos subidos van a `backend/media/originales/` y se borran según RF-048 (D8).
- Ninguno de los dos se sube al repositorio.

**Testing**:
- Pruebas de Django (`python manage.py test`, desde `backend/`).
- Las 76 de antes siguen con `python -m unittest` desde la raíz. `backend/` no lleva
  `__init__.py`, para que esa búsqueda no entre en él.

**Target Platform**: Windows y Linux, servidor de desarrollo de Django; sin red.

**Project Type**: servicio web (API JSON) que consume el frontend de la spec 006.

**Performance Goals**: aprender con la tienda de la demo en menos de 60 s (SC-006); las demás
respuestas, en menos de 2 s con la demo.

**Constraints**:
- No cambiar `produccion/` ni el notebook.
- Sin Celery, Redis ni CORS (D3, D10).
- Secretos en `backend/.env` (RN-013).

**Scale/Scope**:
- Una empresa con hasta unos 100 productos, 1 a 5 locales y un año de historia (unas 36.000
  ventas).
- Archivos de hasta 50 MB.

## Constitution Check

*GATE: pasa antes de la Fase 0 y se revisó de nuevo después de la Fase 1.*

| Principio | Cómo lo cumple el diseño | Cómo se verifica |
|---|---|---|
| I. Simplicidad | Django con sus cuentas y sesiones; DRF para validar; SQLite; el motor en un hilo con una restricción única en vez de Celery (D10); módulos puros para lo que tiene más casos | `requirements.txt` agrega solo 2 dependencias; revisión de la estructura |
| II. Sin mirar el futuro | La producción es para el día siguiente a la última fecha de la historia; primero se cierra *d* y después se aprueba *d* + 1 (RN-001, RN-002); el motor no cambia | Prueba del recorrido: la producción del 27-06 sale después de cerrar el 26-06; prueba de igualdad con `generico.sugerir` |
| III. La persona decide | Ninguna fila queda aprobada sin una acción de la persona; la planilla trae solo lo aprobado; «aprobar todo» no aprueba si falta un número | Pruebas de RF-029 a RF-031 |
| IV. Los datos no se corrigen | Las líneas con problemas no se usan, se cuentan y se descargan; solo la persona corrige al cerrar y queda marcado | Pruebas de cada problema por línea (RF-013) y de `corregida` |
| V. Le gana al dueño o no se usa | El origen de cada fila y el diagnóstico vienen del motor sin cambios; con menos de 90 días no se dan cifras de mejora | Prueba de igualdad; prueba de 60 días |
| VI. Cifras honestas | Cada cifra va con su etiqueta en la respuesta (RN-011); los textos de costos dicen «valor típico de tu rubro (supuesto)» | Prueba que revisa las etiquetas de cada ruta del recorrido |
| VII. Cero alcance fantasma | Solo lo de la spec y su tabla de cobertura; sin IA, correos ni pantallas | Revisión: solo los archivos de abajo |
| VIII. Datos con respeto (4.0.0) | La cuenta guarda nombre, correo y hash; el original se borra; solo columnas confirmadas; sin texto libre; cada consulta filtra por la empresa de la sesión | Pruebas de privacidad entre dos cuentas, de borrar la cuenta y del borrado del original (SC-004, SC-005) |

**Resultado**: pasa. No hay violaciones que justificar.

## Decisiones (resumen; el detalle está en [research.md](research.md))

1. **Estructura**: `backend/` con cuatro apps; el motor se importa desde `produccion/` (D1).
2. **Versiones**: Django 6.1.4 y DRF 3.18.3, fijas (D2).
3. **Sesión**: cookie con CSRF, sin CORS; el frontend pasa por el proxy de Vite (D3).
4. **Usuario**: modelo propio, con el correo como identificador (D4).
5. **Lectura**: módulo puro con formatos de Chile explícitos; nunca `pd.to_datetime` sin formato
   (D5).
6. **Columnas**: propuesta por nombre (D6).
7. **Revisión**: módulo puro; el mismo para la historia y el cierre (D7).
8. **Originales**: se borran al revisar, al reemplazar o a las 24 horas; un middleware limpia los
   de todas las empresas como máximo una vez por hora, y un comando cubre el servidor apagado (D8).
9. **Historia**: en `Venta`; al motor se le pasa el rango completo de fechas (D9). Leer los
   códigos como texto no cambia el resultado (comprobado).
10. **Motor**: en un hilo, con una corrida activa por empresa garantizada por la base; una corrida
    de otro proceso del servidor o de más de 10 minutos pasa a `fallo` (D10).
11. **Base de datos**: SQLite con WAL (D11).
12. **Unidades**: redondeo por la razón crítica del escenario; la mitad hacia arriba (D12).
13. **Reglas del cierre**: en un módulo puro (D13).
14. **Producción**: guarda las 9 columnas del motor tal cual (D14).
15. **Planilla**: CSV con el formato de la spec 002 (D15).
16. **Pruebas**: con datos reales, y los archivos chilenos generados en la prueba (D16).

## Project Structure

### Documentation (this feature)

```text
specs/004-api-web/
├── servilleta.md
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── api.md               # rutas y respuestas, pantalla por pantalla
├── checklists/
│   └── requirements.md
└── tasks.md                 # lo crea /speckit-tasks
```

### Source Code (repository root)

```text
backend/                      # sin __init__.py (no lo recorre `python -m unittest` de la raíz)
├── manage.py                 # agrega la raíz del repositorio al path para importar produccion/
├── .env.example              # DJANGO_SECRET_KEY, DJANGO_DEBUG
├── justo/
│   ├── settings.py           # lee backend/.env; SQLite con WAL; America/Santiago; DRF
│   ├── api.py                # errores del contrato, empresa de la sesión, buscar por empresa, etiquetas
│   └── urls.py               # /api/...
├── cuentas/                  # Usuario, registro, sesión, borrar cuenta
├── empresas/                 # Empresa, Local, panel, opciones
├── ventas/
│   ├── lectura.py            # puro: leer CSV y Excel, fechas y cantidades de Chile (D5)
│   ├── columnas.py           # puro: propuesta por nombre (D6)
│   ├── revision.py           # puro: problemas, resumen y veredicto (D7)
│   ├── middleware.py         # limpieza de originales vencidos, como máximo una vez por hora (D8)
│   ├── management/commands/borrar_originales.py
│   └── models.py, views.py, serializers.py, urls.py, tests/
└── jornadas/
    ├── reglas.py             # puro: propuesta, estado, quién acertó (D12, D13)
    ├── motor.py              # arma la tabla, llama a generico.sugerir, guarda la producción (D9, D10)
    └── models.py, views.py, serializers.py, urls.py, tests/
produccion/                   # sin cambios
requirements.txt              # + django==6.1.4, djangorestframework==3.18.3
.gitignore                    # + backend/db.sqlite3, backend/media/
```

**Structure Decision**: el backend vive aparte en `backend/` y usa el motor como librería. Las
pruebas de cada app van en su carpeta `tests/`. Los módulos puros no importan Django, así que se
prueban sin base de datos.

## Complexity Tracking

Sin violaciones.
