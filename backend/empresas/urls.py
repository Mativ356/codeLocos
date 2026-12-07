from django.urls import path

from empresas import views

urlpatterns = [
    path("opciones", views.OpcionesVista.as_view()),
    path("empresa", views.EmpresaVista.as_view()),
    path("panel", views.PanelVista.as_view()),
]
