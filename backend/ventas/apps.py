from django.apps import AppConfig


class VentasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ventas"

    def ready(self):
        from ventas import signals  # noqa: F401  (registra las señales)
