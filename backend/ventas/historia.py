"""Operaciones sobre la historia de ventas de una empresa que usan otras apps."""
from ventas.models import ArchivoVentas, LineaProblema, Producto, Venta


def descartar_historia(empresa) -> bool:
    """Descarta el archivo de historia vigente con sus ventas, líneas y productos (RF-005, RF-016).

    Solo se usa antes de confirmar productos: las ventas y los productos que hay salieron de ese
    archivo. Devuelve si había un archivo aprobado.
    """
    vigentes = list(
        ArchivoVentas.objects.filter(empresa=empresa, tipo=ArchivoVentas.Tipo.HISTORIA).exclude(
            estado=ArchivoVentas.Estado.REEMPLAZADO
        )
    )
    habia_aprobado = any(archivo.aprobado for archivo in vigentes)
    for archivo in vigentes:
        archivo.borrar_original()
        archivo.estado = ArchivoVentas.Estado.REEMPLAZADO
        archivo.save(update_fields=["original", "estado"])
    LineaProblema.objects.filter(archivo__in=vigentes).delete()
    Venta.objects.filter(empresa=empresa).delete()
    Producto.objects.filter(empresa=empresa, confirmado=False).delete()
    if habia_aprobado:
        empresa.vende_en_unidades = None
        empresa.save(update_fields=["vende_en_unidades"])
    return habia_aprobado


def hay_productos_confirmados(empresa) -> bool:
    return Producto.objects.filter(empresa=empresa, confirmado=True).exists()


def archivo_aprobado(empresa):
    """El archivo de historia aprobado y vigente, o `None`."""
    return (
        ArchivoVentas.objects.filter(
            empresa=empresa,
            tipo=ArchivoVentas.Tipo.HISTORIA,
            estado=ArchivoVentas.Estado.REVISADO,
            veredicto__in=[ArchivoVentas.Veredicto.APROBADO, ArchivoVentas.Veredicto.CON_OBSERVACIONES],
        )
        .order_by("-subido", "-id")
        .first()
    )
