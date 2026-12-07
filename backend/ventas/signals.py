"""El original en disco se borra junto con su `ArchivoVentas` (RF-046, RF-048, SC-005).

Django no borra los archivos de un `FileField` al borrar la fila, tampoco en cascada (al borrar
la cuenta). El archivo se borra después de confirmar la transacción: si se deshace, el original
sigue donde estaba.
"""
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from ventas.models import ArchivoVentas


@receiver(post_delete, sender=ArchivoVentas)
def borrar_original_del_disco(sender, instance, **kwargs):
    if instance.original:
        almacen, nombre = instance.original.storage, instance.original.name
        transaction.on_commit(lambda: almacen.delete(nombre))
