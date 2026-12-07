"""Cómo resultó el último día cerrado (RF-042 a RF-044, RN-009, RN-010).

Solo lee lo que el cierre ya guardó: el estado, lo que sobró y quién acertó se calcularon al
cerrar (`cierre.armar_borrador`) y no se vuelven a calcular aquí. Las filas salen con la misma
forma que en «deducir», en el mismo orden, más el motivo del cambio y si hubo cambio.
"""
from decimal import Decimal

from jornadas import reglas
from jornadas.cierre import AVISO_MOTOR, ETIQUETAS_CIERRE, Fila, datos_fila
from jornadas.models import Cierre
from justo.api import Conflicto

MENSAJE_SIN_CIERRE = "Todavía no has cerrado ningún día: cuando cierres uno, aquí verás cómo resultó."
CUANTOS_MAS_SOBRARON = 3  # RF-043

# Las cuentas del resumen, por estado (RN-009). `sin_estado`: no se sabe lo producido.
CUENTAS = {
    "quedaron_bien": reglas.QUEDO_BIEN,
    "sobraron": reglas.SOBRO,
    "se_agotaron": reglas.SE_AGOTO,
    "no_se_produjo": reglas.NO_SE_PRODUJO,
    "revisar_datos": reglas.REVISAR_DATOS,
    "sin_estado": None,
}

ETIQUETAS_RESULTADOS = {
    **ETIQUETAS_CIERRE,
    "resumen.*": "medido",
    "destacados.*": "las mismas de productos[]",
}


def ultimo_cierre(empresa):
    """El cierre del último día cerrado; `409 sin_cierre` si todavía no hay ninguno."""
    cierre = (
        Cierre.objects.filter(produccion__empresa=empresa)
        .select_related("produccion")
        .order_by("-produccion__fecha")
        .first()
    )
    if cierre is None:
        raise Conflicto("sin_cierre", MENSAJE_SIN_CIERRE)
    return cierre


def filas_del_cierre(cierre):
    """Las filas guardadas, con la categoría y el orden de «deducir» (RF-024): primero las de la
    producción en su orden, después las que solo venían en el archivo, por nombre."""
    de_la_produccion = {(f.local_id, f.producto_id): f for f in cierre.produccion.filas.all()}
    filas = []
    for fc in cierre.filas.select_related("local", "producto"):
        fp = de_la_produccion.get((fc.local_id, fc.producto_id))
        if fp is not None:
            categoria = (fp.columnas or {}).get("Categoría") or fc.producto.categoria
            orden = (fc.local_id, 0, fp.orden, "")
        else:
            categoria, orden = fc.producto.categoria, (fc.local_id, 1, 0, fc.producto.nombre)
        fila = Fila(
            local=fc.local, nombre=fc.producto.nombre, producto=fc.producto, categoria=categoria,
            tipo=fc.tipo, orden=orden, sugerida=fc.sugerida, aprobada=fc.aprobada,
            producido=fc.producido, vendido=fc.vendido, vendido_origen=fc.vendido_origen,
            producido_corregido=fc.producido_corregido, sobro=fc.sobro,
            estado=fc.estado or None, acerto=fc.acerto or None,
        )
        filas.append((fila, fp))
    return sorted(filas, key=lambda par: par[0].orden)


def cambiada(fila, unidades):
    """RF-044: la persona aprobó otra cantidad que la propuesta, comparadas como en RN-008."""
    return (
        fila.sugerida is not None
        and fila.aprobada is not None
        and reglas.comparable(fila.sugerida, unidades) != reglas.comparable(fila.aprobada, unidades)
    )


def datos_fila_resultado(fila, fp, unidades):
    datos = datos_fila(fila)
    # Al guardar, los productos nuevos ya tienen su `id`: «nuevo» es el que no estaba en la
    # producción y sigue en propuesta (como en `GET /api/productos`).
    datos["nuevo"] = fp is None and not fila.producto.confirmado
    datos["cambiada"] = cambiada(fila, unidades)
    # El motivo es obligatorio al cambiar (RF-028); sin cambio no hay motivo que mostrar.
    datos["motivo"] = (fp.motivo or None) if datos["cambiada"] else None
    return datos


def resumen(filas):
    cuentas = {clave: sum(1 for f in filas if f.estado == estado) for clave, estado in CUENTAS.items()}
    # Cada `sobro` ya viene redondeado como se compara (RN-008): la suma en Decimal es exacta.
    total = sum((reglas.a_decimal(f.sobro) for f in filas if f.sobro is not None), Decimal(0))
    return {**cuentas, "total_sobro": float(total)}


def destacados(filas, datos):
    """RF-043: los 3 que más sobraron (a igual cantidad, por nombre) y los que se agotaron.
    Un producto que sobró 0 no está entre los que más sobraron."""
    def por_nombre(f):
        return (f.nombre, f.local.nombre)

    sobraron = sorted((f for f in filas if f.sobro), key=lambda f: (-f.sobro, *por_nombre(f)))
    agotados = sorted((f for f in filas if f.estado == reglas.SE_AGOTO), key=por_nombre)
    return {
        "mas_sobraron": [datos[id(f)] for f in sobraron[:CUANTOS_MAS_SOBRARON]],
        "se_agotaron": [datos[id(f)] for f in agotados],
    }


def resultados(empresa):
    cierre = ultimo_cierre(empresa)
    unidades = bool(empresa.vende_en_unidades)
    pares = filas_del_cierre(cierre)
    filas = [f for f, _ in pares]
    datos = {id(f): datos_fila_resultado(f, fp, unidades) for f, fp in pares}
    return {
        "fecha": cierre.produccion.fecha.isoformat(),
        "no_abrio": cierre.no_abrio,
        "produjo_lo_aprobado": cierre.produjo_lo_aprobado,
        "dia_raro": cierre.dia_raro or None,
        "resumen": resumen(filas),
        "destacados": destacados(filas, datos),
        "productos": [datos[id(f)] for f in filas],
        "aviso_motor": AVISO_MOTOR,  # RF-042
        "etiquetas": ETIQUETAS_RESULTADOS,
    }
