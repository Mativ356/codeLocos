"""El frontend armado (`frontend/dist/`), servido por Django en `/` (spec 006, D5).

Así la demo es una sola dirección y la cookie de sesión y la de CSRF son del mismo origen. Toda
ruta que no es de la API ni un archivo del build devuelve `index.html`: la app decide qué
pantalla mostrar con `GET /api/panel`.
"""
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.views.decorators.http import require_GET

SIN_BUILD = (
    "Falta el frontend armado. Desde la raíz del repositorio: "
    "cd frontend && npm install && npm run build"
)


@require_GET
def frontend(request, ruta=""):
    dist = Path(settings.FRONTEND_DIST).resolve()
    if ruta:
        archivo = (dist / ruta).resolve()
        if archivo.is_file() and dist in archivo.parents:
            return FileResponse(open(archivo, "rb"))
    indice = dist / "index.html"
    if not indice.is_file():
        return HttpResponse(SIN_BUILD, status=503, content_type="text/plain; charset=utf-8")
    return FileResponse(open(indice, "rb"), content_type="text/html; charset=utf-8")
