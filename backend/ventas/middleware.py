"""Limpieza de originales vencidos desde las peticiones, como máximo una vez por hora (D8, SC-005).

Guarda en memoria la hora de la última limpieza: con el servidor recibiendo peticiones, ningún
original abandonado dura más de 25 horas. Con el servidor apagado, lo cubre el comando
`python manage.py borrar_originales`.
"""
import logging
import threading
from datetime import timedelta

from django.utils import timezone

from ventas.limpieza import borrar_originales_vencidos

CADA = timedelta(hours=1)

log = logging.getLogger("justo.ventas")


class LimpiezaOriginales:
    _candado = threading.Lock()
    _ultima = None

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        self.limpiar_si_toca()
        return self.get_response(request)

    @classmethod
    def limpiar_si_toca(cls, ahora=None) -> bool:
        """Limpia si pasó una hora desde la última vez. Devuelve si limpió."""
        ahora = ahora or timezone.now()
        with cls._candado:
            if cls._ultima is not None and ahora - cls._ultima < CADA:
                return False
            cls._ultima = ahora
        try:
            borrar_originales_vencidos(ahora=ahora)
        except Exception:  # la limpieza nunca debe tumbar una petición
            log.exception("Falló la limpieza de originales vencidos.")
        return True

    @classmethod
    def reiniciar(cls):
        """Para las pruebas: olvida la última limpieza."""
        with cls._candado:
            cls._ultima = None
