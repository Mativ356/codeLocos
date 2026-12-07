from django.urls import path

from jornadas import views

urlpatterns = [
    path("productos", views.ProductosVista.as_view()),
    path("productos/confirmar", views.ConfirmarProductosVista.as_view()),
    path("corrida", views.CorridaVista.as_view()),
    path("corrida/reintentar", views.ReintentarVista.as_view()),
    path("diagnostico", views.DiagnosticoVista.as_view()),
]
