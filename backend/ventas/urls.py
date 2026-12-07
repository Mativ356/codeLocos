from django.urls import path

from ventas import views

urlpatterns = [
    path("ventas/archivos", views.ArchivosVista.as_view()),
    path("ventas/archivos/<int:id>", views.ArchivoVista.as_view()),
    path("ventas/archivos/<int:id>/vista", views.VistaPreviaVista.as_view()),
    path("ventas/archivos/<int:id>/revision", views.RevisionVista.as_view()),
    path("ventas/archivos/<int:id>/problemas/<slug:codigo>.csv", views.ProblemasCsvVista.as_view()),
    path("ventas/plantilla.csv", views.PlantillaVista.as_view()),
    path("ventas/historia.csv", views.HistoriaCsvVista.as_view()),
]
