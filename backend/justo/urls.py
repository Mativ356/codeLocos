"""Rutas del backend: todas bajo `/api/` (contracts/api.md)."""
from django.urls import include, path

urlpatterns = [
    path("api/", include("cuentas.urls")),
    path("api/", include("empresas.urls")),
    path("api/", include("ventas.urls")),
    path("api/", include("jornadas.urls")),
]
