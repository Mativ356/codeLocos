"""Rutas del backend: todas bajo `/api/` (contracts/api.md)."""
from django.urls import include, path, re_path

from justo.api import CsrfVista
from justo.frontend import frontend

urlpatterns = [
    path("api/csrf", CsrfVista.as_view()),
    path("api/", include("cuentas.urls")),
    path("api/", include("empresas.urls")),
    path("api/", include("ventas.urls")),
    path("api/", include("jornadas.urls")),
    # Todo lo demás es el frontend armado (spec 006, D5); `/api/...` que no existe sigue siendo 404.
    re_path(r"^(?!api/)(?P<ruta>.*)$", frontend),
]

handler404 = "justo.api.no_existe_404"
handler500 = "justo.api.error_500"
