"""El panel: en qué paso está la empresa y qué puede hacer (RF-006, RF-007, RN-001).

Los pasos se agregan con sus historias: en la Historia A solo existe `subir_ventas`.
"""
from django.db.models import Max
from django.utils import timezone

from produccion.generico import DIAS_MINIMOS, DIAS_MOTOR
from ventas.models import Venta

TEXTO_REQUISITOS = (
    f"Con {DIAS_MOTOR} días o más se usa el motor completo; desde {DIAS_MINIMOS} días, lo mismo que "
    "la semana pasada."
)


def requisitos(empresa):
    """Lo que la app pide del archivo (RF-007). Los umbrales de días son supuestos del motor."""
    return {
        "columnas": ["fecha", "producto", "cantidad"],
        "columnas_opcionales": ["local", "categoria"],
        "local_obligatorio": empresa.locales.count() > 1,
        "dias_minimos": DIAS_MINIMOS,
        "dias_motor": DIAS_MOTOR,
        "texto": TEXTO_REQUISITOS,
    }


def ultima_fecha(empresa):
    """La última fecha de la historia de ventas de la empresa, o `None`."""
    return Venta.objects.filter(empresa=empresa).aggregate(ultima=Max("fecha"))["ultima"]


def aviso_dia_incompleto(empresa, ahora=None):
    """RN-001: si la historia llega hasta hoy (hora de Chile) y algún local que atiende hoy
    todavía no cierra, ese día puede estar incompleto. Se calcula al leer; no se guarda.
    """
    ultima = ultima_fecha(empresa)
    if ultima is None:
        return None
    ahora = timezone.localtime(ahora or timezone.now())
    if ultima != ahora.date():
        return None
    abiertos = [
        local.nombre
        for local in empresa.locales.all()
        if ahora.weekday() in local.dias and ahora.time() < local.cierra
    ]
    if not abiertos:
        return None
    if len(abiertos) == 1:
        quien = f"el local {abiertos[0]} todavía no cierra"
    else:
        quien = "los locales " + ", ".join(abiertos[:-1]) + f" y {abiertos[-1]} todavía no cierran"
    return f"Tus ventas llegan hasta hoy y {quien}: el día puede estar incompleto."


def armar_panel(empresa, ahora=None):
    paso = "subir_ventas"
    disponible = {"subir_ventas": True, "produccion": False, "resultados": False, "datos": False}
    avisos = []
    aviso = aviso_dia_incompleto(empresa, ahora)
    if aviso:
        avisos.append(aviso)
    return {
        "paso": paso,
        "disponible": disponible,
        "archivo": None,
        "corrida": None,
        "produccion": None,
        "ultimo_cierre": None,
        "requisitos": requisitos(empresa),
        "avisos": avisos,
        "etiquetas": {"requisitos.dias_minimos": "supuesto", "requisitos.dias_motor": "supuesto"},
    }
