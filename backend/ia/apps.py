from django.apps import AppConfig


class IaConfig(AppConfig):
    """La IA de la revisión del archivo (spec 005). No tiene modelos propios."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "ia"
