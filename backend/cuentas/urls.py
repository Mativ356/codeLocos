from django.urls import path

from cuentas import views

urlpatterns = [
    path("cuenta/registro", views.RegistroVista.as_view()),
    path("cuenta/sesion", views.SesionVista.as_view()),
    path("cuenta", views.CuentaVista.as_view()),
    path("cuenta/borrar", views.BorrarCuentaVista.as_view()),
]
