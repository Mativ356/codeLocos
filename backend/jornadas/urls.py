from django.urls import path

from jornadas import views

urlpatterns = [
    path("productos", views.ProductosVista.as_view()),
    path("productos/confirmar", views.ConfirmarProductosVista.as_view()),
    path("corrida", views.CorridaVista.as_view()),
    path("corrida/reintentar", views.ReintentarVista.as_view()),
    path("diagnostico", views.DiagnosticoVista.as_view()),
    path("productos/<int:id>/serie", views.SerieVista.as_view()),
    path("produccion", views.ProduccionVista.as_view()),
    path("produccion/aprobar", views.AprobarTodoVista.as_view()),
    path("produccion/reabrir", views.ReabrirVista.as_view()),
    path("produccion/planilla.csv", views.PlanillaVista.as_view()),
    path("produccion/filas/<int:id>", views.FilaVista.as_view()),
    path("produccion/filas/<int:id>/aprobar", views.AprobarFilaVista.as_view()),
    path("cierre", views.CierreVista.as_view()),
    path("cierre/archivo", views.CierreArchivoVista.as_view()),
    path("cierre/archivo/<int:id>/asignacion", views.CierreAsignacionVista.as_view()),
    path("cierre/deducir", views.DeducirVista.as_view()),
    path("resultados", views.ResultadosVista.as_view()),
]
