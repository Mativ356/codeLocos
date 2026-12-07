"""`python manage.py borrar_originales`: borra los originales de más de 24 horas (RF-048, D8).

Para correrlo a mano o programado cuando el servidor no recibe peticiones.
"""
from django.core.management.base import BaseCommand

from ventas.limpieza import borrar_originales_vencidos


class Command(BaseCommand):
    help = "Borra los archivos originales de más de 24 horas que nadie revisó."

    def handle(self, *args, **opciones):
        borrados = borrar_originales_vencidos()
        self.stdout.write(f"Originales borrados: {borrados}.")
