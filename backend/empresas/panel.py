"""El panel: en qué paso está la empresa y qué puede hacer (RF-006, RF-007, RN-001).

Los pasos se agregan con sus historias:
- `subir_ventas` (A): no hay archivo, el último se rechazó o su original venció;
- `confirmar_columnas` (B): hay un archivo subido sin revisar;
- `revisar_productos` (B): el archivo se aprobó y faltan confirmar los productos;
- `aprendiendo` (C): hay una corrida en cola o aprendiendo;
- `fallo` (C): la última corrida falló o quedó a medias; se puede reintentar;
- `aprobar` (C): hay una producción pendiente para su fecha (`fecha`);
- `cerrar_dia` (E): la última producción está aprobada; se cierra ese día (`fecha`).
"""
from django.db.models import Max
from django.utils import timezone

from produccion.generico import DIAS_MINIMOS, DIAS_MOTOR
from jornadas.models import Corrida, Produccion
from ventas.historia import hay_productos_confirmados
from ventas.models import ArchivoVentas, Venta

AVISO_ORIGINAL_VENCIDO = (
    "El archivo que subiste se borró porque pasaron más de 24 horas sin revisarlo. Súbelo de nuevo."
)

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


def archivo_vigente(empresa):
    """El último archivo de historia que no fue reemplazado, o `None`."""
    return (
        ArchivoVentas.objects.filter(empresa=empresa, tipo=ArchivoVentas.Tipo.HISTORIA)
        .exclude(estado=ArchivoVentas.Estado.REEMPLAZADO)
        .order_by("-subido", "-id")
        .first()
    )


def datos_archivo(archivo):
    if archivo is None:
        return None
    return {"id": archivo.id, "estado": archivo.estado, "veredicto": archivo.veredicto or None}


def datos_produccion(produccion):
    if produccion is None:
        return None
    return {"id": produccion.id, "fecha": produccion.fecha.isoformat(), "estado": produccion.estado}


def datos_ultimo_cierre(empresa):
    """El último día cerrado y si todavía se puede volver a cerrar (RF-040)."""
    from jornadas.cierre import dia_que_se_puede_cerrar
    from jornadas.models import Cierre

    ultimo = Cierre.objects.filter(produccion__empresa=empresa).select_related("produccion").order_by(
        "-produccion__fecha"
    ).first()
    if ultimo is None:
        return None
    se_puede = dia_que_se_puede_cerrar(empresa)
    return {
        "id": ultimo.id,
        "fecha": ultimo.produccion.fecha.isoformat(),
        "no_abrio": ultimo.no_abrio,
        "se_puede_volver_a_cerrar": bool(se_puede and se_puede[1] and se_puede[0] == ultimo.produccion),
    }


def armar_panel(empresa, ahora=None):
    from jornadas.motor import datos_corrida, marcar_a_medias  # el motor importa sklearn

    disponible = {"subir_ventas": True, "produccion": False, "resultados": False, "datos": False}
    avisos = []
    archivo = archivo_vigente(empresa)
    paso, fecha, corrida, produccion, ultimo_cierre = "subir_ventas", None, None, None, None
    if archivo is not None and archivo.estado == ArchivoVentas.Estado.SUBIDO:
        if archivo.original:
            paso = "confirmar_columnas"
        else:
            avisos.append(AVISO_ORIGINAL_VENCIDO)
    elif archivo is not None and archivo.aprobado:
        disponible["datos"] = True
        paso = "revisar_productos"
        if hay_productos_confirmados(empresa):
            marcar_a_medias(empresa, ahora)
            corrida = Corrida.objects.filter(empresa=empresa).first()
            produccion = Produccion.objects.filter(empresa=empresa).first()
            disponible["produccion"] = produccion is not None
            ultimo_cierre = datos_ultimo_cierre(empresa)
            disponible["resultados"] = ultimo_cierre is not None
            if corrida is not None and corrida.activa:
                paso = "aprendiendo"
            elif corrida is not None and corrida.estado == Corrida.Estado.FALLO:
                paso = "fallo"
            elif produccion is not None and produccion.estado == Produccion.Estado.APROBADA:
                paso, fecha = "cerrar_dia", produccion.fecha.isoformat()
            elif produccion is not None and produccion.estado == Produccion.Estado.PENDIENTE:
                paso, fecha = "aprobar", produccion.fecha.isoformat()
            # Sin corrida ni producción, confirmar de nuevo la lanza: queda en revisar_productos.
    aviso = aviso_dia_incompleto(empresa, ahora)
    if aviso:
        avisos.append(aviso)
    return {
        "paso": paso,
        "fecha": fecha,
        "disponible": disponible,
        "archivo": datos_archivo(archivo),
        "corrida": datos_corrida(corrida),
        "produccion": datos_produccion(produccion),
        "ultimo_cierre": ultimo_cierre,
        "requisitos": requisitos(empresa),
        "avisos": avisos,
        "etiquetas": {"requisitos.dias_minimos": "supuesto", "requisitos.dias_motor": "supuesto"},
    }
