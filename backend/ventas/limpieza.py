"""Borrado de originales abandonados (RF-048, D8, SC-005)."""
import logging
from datetime import timedelta

from django.utils import timezone

from ventas.models import ArchivoVentas

VIDA_ORIGINAL = timedelta(hours=24)

log = logging.getLogger("justo.ventas")


def borrar_originales_vencidos(empresa=None, ahora=None) -> int:
    """Borra los originales de más de 24 horas que nadie revisó. Devuelve cuántos borró.

    Sin `empresa`, revisa todas las empresas.
    """
    ahora = ahora or timezone.now()
    vencidos = ArchivoVentas.objects.filter(subido__lt=ahora - VIDA_ORIGINAL).exclude(original="")
    if empresa is not None:
        vencidos = vencidos.filter(empresa=empresa)
    borrados = 0
    for archivo in vencidos:
        archivo.borrar_original()
        archivo.save(update_fields=["original"])
        borrados += 1
    if borrados:
        log.info("Originales de más de 24 horas borrados: %s.", borrados)
    return borrados
