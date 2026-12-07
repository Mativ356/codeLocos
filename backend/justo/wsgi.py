"""Punto de entrada WSGI del backend."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "justo.settings")

application = get_wsgi_application()
