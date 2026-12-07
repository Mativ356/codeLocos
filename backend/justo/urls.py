"""Rutas del backend: todas bajo `/api/` (contracts/api.md)."""
from django.urls import include, path

from justo.api import CsrfVista

urlpatterns = [
    path("api/csrf", CsrfVista.as_view()),
    path("api/", include("cuentas.urls")),
    path("api/", include("empresas.urls")),
    path("api/", include("ventas.urls")),
    path("api/", include("jornadas.urls")),
]

handler404 = "justo.api.no_existe_404"
handler500 = "justo.api.error_500"
