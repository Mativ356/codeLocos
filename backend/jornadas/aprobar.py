"""La producción del día: verla, cambiarla, aprobarla y reabrirla (RF-024 a RF-031).

En `FilaProduccion`:
- `aprobada` es la cantidad que eligió la persona: la que escribió (un cambio, o un número en una
  fila sin propuesta) o, al aprobar sin escribir nada, la propuesta;
- la fila está aprobada cuando tiene `aprobada_en` (quién y a qué hora, RF-029).

Así un cambio guardado con `PATCH` no se pierde antes de aprobar, y reabrir el día (RF-030)
quita las aprobaciones sin borrar lo que la persona escribió.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers

from empresas.panel import aviso_dia_incompleto, ultima_fecha
from empresas.serializers import costos
from jornadas.models import Corrida, FilaProduccion, MotivoCambio, Produccion, TipoFila
from jornadas.motor import TEXTO_VARIOS_DIAS, marca
from justo.api import Conflicto, cifra
from produccion.nucleo import CLAVES_ESCENARIO
from ventas.models import Venta

SUGERIDA = "Cantidad sugerida (estimado)"
DUENO = "Lo que haría el dueño (medido)"

MENSAJE_SIN_PRODUCCION = "Todavía no hay producción: Justo no ha terminado de aprender de tus ventas."
MENSAJE_FILA_APROBADA = "Este producto ya está aprobado. Para cambiarlo, reabre el día."
MENSAJE_DIA_CERRADO = "Este día ya se cerró: no se puede cambiar ni reabrir."
MENSAJE_VARIOS_DIAS = "Este producto dura varios días: por ahora no lleva cantidad ni aprobación."
MENSAJE_NECESITA_NUMERO = "Este producto no tiene cantidad propuesta: escribe cuánto producir (puede ser 0)."
MENSAJE_FALTAN_NUMEROS = "Faltan cantidades: escribe cuánto producir en los productos marcados (puede ser 0)."
MENSAJE_YA_APROBADA = "El día ya está aprobado."

ETIQUETAS_PRODUCCION = {
    f"locales[].filas[].columnas.{SUGERIDA}": "la de `etiqueta_sugerida` de su fila",
    f"locales[].filas[].columnas.{DUENO}": "medido",
    "locales[].filas[].vendido_semana_pasada": "medido",
    "locales[].filas[].lineas_descartadas": "medido",
    "locales[].filas[].dias_descartados": "medido",
    "locales[].filas[].cantidad": "medido",
    "locales[].filas[].aprobada": "medido",
    "locales[].filas[].redondeo": "supuesto",
    "pestanas.*": "medido",
    "costos": "supuesto",
}
# Las mismas, para la respuesta de una sola fila (`PATCH` y aprobar una fila).
ETIQUETAS_FILA = {
    clave.removeprefix("locales[].filas[]."): valor
    for clave, valor in ETIQUETAS_PRODUCCION.items()
    if clave.startswith("locales[].filas[].")
}
TEXTO_ETIQUETA_SUGERIDA = (
    "La cantidad sugerida es «estimado» si su origen es el motor y «medido» en los demás orígenes "
    "(spec 002, RN-008); cada fila trae la suya en `etiqueta_sugerida`."
)


def etiqueta_sugerida(columnas):
    return "estimado" if columnas.get("Origen de la sugerencia") == "motor" else "medido"


def ultima_produccion(empresa):
    produccion = Produccion.objects.filter(empresa=empresa).select_related("corrida").first()
    if produccion is None:
        raise Conflicto("sin_produccion", MENSAJE_SIN_PRODUCCION)
    return produccion


# ---------------------------------------------------------------------------------------------
# Cómo se muestra (RF-024 a RF-026)
# ---------------------------------------------------------------------------------------------

def pestana(fila):
    """RF-025: la pestaña de la fila; `None` si solo aparece en «Todos»."""
    if fila.tipo == TipoFila.VARIOS_DIAS:
        return "varios_dias"
    if (fila.columnas or {}).get("Problema de datos") or fila.lineas_descartadas > 0:
        return "revisar"
    if (fila.columnas or {}).get("Por encargo"):
        return "por_encargo"
    return None


def necesita_numero(fila):
    return (
        fila.tipo == TipoFila.UN_DIA
        and fila.aprobada_en is None
        and fila.propuesta is None
        and fila.aprobada is None
    )


def cambiada(fila):
    """Hay un cambio si la persona eligió otra cantidad que la propuesta (RF-028)."""
    return fila.propuesta is not None and fila.aprobada is not None and fila.aprobada != fila.propuesta


def datos_fila(fila, unidades):
    base = {
        "id": fila.id,
        "tipo": fila.tipo,
        "producto": {"id": fila.producto_id, "nombre": fila.producto.nombre},
        "lineas_descartadas": fila.lineas_descartadas,
        "dias_descartados": fila.dias_descartados,
        "pestana": pestana(fila),
    }
    if fila.tipo == TipoFila.VARIOS_DIAS:
        return {
            **base,
            "categoria": fila.producto.categoria or None,
            "columnas": None,
            "texto": TEXTO_VARIOS_DIAS,
            "vendido_semana_pasada": (
                None if fila.vendido_semana_pasada is None else cifra(fila.vendido_semana_pasada, "medido")
            ),
        }
    etiqueta = etiqueta_sugerida(fila.columnas)
    aprobada = fila.aprobada_en is not None
    return {
        **base,
        "categoria": fila.columnas.get("Categoría"),
        "columnas": fila.columnas,
        "etiqueta_sugerida": etiqueta,
        "propuesta": None if fila.propuesta is None else cifra(fila.propuesta, etiqueta),
        # A la unidad según el escenario (RN-003): el redondeo es un supuesto.
        "redondeo": "a la unidad" if unidades and fila.propuesta is not None else None,
        # Lo que escribió la persona y todavía no aprueba; al aprobar pasa a `aprobada`.
        "cantidad": None if aprobada or fila.aprobada is None else fila.aprobada,
        "motivo": fila.motivo or None,
        "aprobada": cifra(fila.aprobada, "medido") if aprobada else None,
        "aprobada_por": fila.aprobada_por.nombre if aprobada and fila.aprobada_por else None,
        "aprobada_en": marca(fila.aprobada_en),
        "necesita_numero": necesita_numero(fila),
        "cambiada": cambiada(fila),
    }


def filas_de(produccion):
    return list(
        produccion.filas.select_related("producto", "local", "aprobada_por").order_by("local_id", "orden", "id")
    )


def datos_produccion(produccion):
    empresa = produccion.empresa
    unidades = bool(empresa.vende_en_unidades)
    filas = filas_de(produccion)
    locales = {}
    for fila in filas:
        local = locales.setdefault(
            fila.local_id, {"local": {"id": fila.local_id, "nombre": fila.local.nombre}, "filas": []}
        )
        local["filas"].append(datos_fila(fila, unidades))
    pestanas = [pestana(f) for f in filas]
    resultado = produccion.corrida.resultado if produccion.corrida and produccion.corrida.resultado else {}
    aviso = aviso_dia_incompleto(empresa)  # RN-001: se calcula al leer, no se guarda
    escenario = resultado.get("escenario", empresa.escenario)
    return {
        "id": produccion.id,
        "fecha": produccion.fecha.isoformat(),
        "estado": produccion.estado,
        "aviso_dia_incompleto": aviso is not None,
        "avisos": ([aviso] if aviso else []) + list(resultado.get("avisos", [])),
        "vende_en_unidades": unidades,
        "locales": list(locales.values()),
        "pestanas": {
            "todos": len(filas),
            "revisar": pestanas.count("revisar"),
            "por_encargo": pestanas.count("por_encargo"),
            "varios_dias": pestanas.count("varios_dias"),
        },
        "faltan_numeros": [f.id for f in filas if necesita_numero(f)],
        "supuestos": list(resultado.get("supuestos", [])),
        "costos": {**costos(empresa), "escenario": CLAVES_ESCENARIO[escenario]},
        "etiquetas": ETIQUETAS_PRODUCCION,
        "texto_etiquetas": TEXTO_ETIQUETA_SUGERIDA,
    }


# ---------------------------------------------------------------------------------------------
# Cambiar y aprobar (RF-028 a RF-030)
# ---------------------------------------------------------------------------------------------

class CambioSerializer(serializers.Serializer):
    """`{"cantidad": 6, "motivo": "evento"}`. `cantidad: null` borra lo escrito."""

    cantidad = serializers.FloatField(allow_null=True, min_value=0)
    motivo = serializers.ChoiceField(choices=MotivoCambio.choices, required=False, allow_null=True, allow_blank=True)

    def __init__(self, *args, fila=None, unidades=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fila, self.unidades = fila, unidades

    def validate_cantidad(self, valor):
        if valor is None:
            return None
        decimales = -Decimal(repr(float(valor))).normalize().as_tuple().exponent
        if self.unidades and decimales > 0:
            raise serializers.ValidationError("Tu empresa vende en unidades: escribe un número entero.")
        if not self.unidades and decimales > 1:
            raise serializers.ValidationError("Escribe la cantidad con 1 decimal como máximo.")
        return float(valor)

    def validate(self, datos):
        cantidad, motivo = datos.get("cantidad"), datos.get("motivo") or ""
        propuesta = self.fila.propuesta
        if cantidad is None or propuesta is None or cantidad == propuesta:
            motivo = ""  # sin propuesta o sin cambio, no hay motivo (RF-028)
        elif not motivo:
            raise serializers.ValidationError(
                {"motivo": ["Elige por qué cambias la cantidad: pedido grande, evento, clima u otro."]}
            )
        return {"cantidad": cantidad, "motivo": motivo}


def revisar_editable(fila):
    if fila.produccion.estado == Produccion.Estado.CERRADA:
        raise Conflicto("dia_cerrado", MENSAJE_DIA_CERRADO)
    if fila.tipo == TipoFila.VARIOS_DIAS:
        raise Conflicto("fila_varios_dias", MENSAJE_VARIOS_DIAS)
    if fila.aprobada_en is not None:
        raise Conflicto("fila_aprobada", MENSAJE_FILA_APROBADA)


def cambiar(fila, datos):
    """Guarda lo que escribió la persona, sin aprobar (RF-028)."""
    revisar_editable(fila)
    cambio = CambioSerializer(data=datos, fila=fila, unidades=bool(fila.produccion.empresa.vende_en_unidades))
    cambio.is_valid(raise_exception=True)
    fila.aprobada = cambio.validated_data["cantidad"]
    fila.motivo = cambio.validated_data["motivo"]
    fila.save(update_fields=["aprobada", "motivo"])
    return fila


def marcar_aprobada(fila, usuario, ahora):
    if fila.aprobada is None:
        fila.aprobada, fila.motivo = fila.propuesta, ""
    fila.aprobada_por, fila.aprobada_en = usuario, ahora


def cerrar_si_completa(produccion):
    """RF-030: el día queda aprobado cuando todas sus filas con aprobación lo están."""
    pendientes = produccion.filas.filter(tipo=TipoFila.UN_DIA, aprobada_en__isnull=True).exists()
    if not pendientes and produccion.estado == Produccion.Estado.PENDIENTE:
        produccion.estado = Produccion.Estado.APROBADA
        produccion.save(update_fields=["estado"])


def aprobar_fila(fila, usuario, datos):
    """RF-029: con `cantidad` la guarda primero; sin ella aprueba lo escrito o la propuesta."""
    with transaction.atomic():
        revisar_editable(fila)
        if datos and "cantidad" in datos:
            cambiar(fila, datos)
        if fila.aprobada is None and fila.propuesta is None:
            raise Conflicto("necesita_numero", MENSAJE_NECESITA_NUMERO)
        marcar_aprobada(fila, usuario, timezone.now())
        fila.save(update_fields=["aprobada", "motivo", "aprobada_por", "aprobada_en"])
        cerrar_si_completa(fila.produccion)
    return fila


def aprobar_todo(produccion, usuario):
    """RF-029: todo o nada; si falta algún número, dice cuáles."""
    with transaction.atomic():
        if produccion.estado == Produccion.Estado.CERRADA:
            raise Conflicto("dia_cerrado", MENSAJE_DIA_CERRADO)
        if produccion.estado == Produccion.Estado.APROBADA:
            return produccion
        pendientes = list(produccion.filas.filter(tipo=TipoFila.UN_DIA, aprobada_en__isnull=True))
        faltan = [f.id for f in pendientes if necesita_numero(f)]
        if faltan:
            raise Conflicto("faltan_numeros", MENSAJE_FALTAN_NUMEROS, filas=faltan)
        ahora = timezone.now()
        for fila in pendientes:
            marcar_aprobada(fila, usuario, ahora)
        FilaProduccion.objects.bulk_update(pendientes, ["aprobada", "motivo", "aprobada_por", "aprobada_en"])
        produccion.estado = Produccion.Estado.APROBADA
        produccion.save(update_fields=["estado"])
    return produccion


def reabrir(produccion):
    """RF-030: vuelve a `pendiente` y quita las aprobaciones; lo que escribió la persona queda."""
    with transaction.atomic():
        if produccion.estado == Produccion.Estado.CERRADA:
            raise Conflicto("dia_cerrado", MENSAJE_DIA_CERRADO)
        produccion.filas.update(aprobada_por=None, aprobada_en=None)
        # Lo aprobado igual a la propuesta vuelve a ser solo la propuesta; lo demás que escribió
        # la persona (un cambio o un número en una fila sin propuesta) se conserva.
        produccion.filas.filter(aprobada=F("propuesta")).update(aprobada=None, motivo="")
        produccion.estado = Produccion.Estado.PENDIENTE
        produccion.save(update_fields=["estado"])
    return produccion



# ---------------------------------------------------------------------------------------------
# La serie de un producto (RF-027)
# ---------------------------------------------------------------------------------------------

SEMANAS_SIN_MOTOR = 8


def serie(empresa, producto, local):
    """La serie de la spec 003 si el producto pasó por el motor completo; si no, la venta de las
    últimas 8 semanas, sin pronósticos."""
    corrida = Corrida.objects.filter(empresa=empresa, estado=Corrida.Estado.LISTO).first()
    resultado = corrida.resultado if corrida else None
    escenario = (resultado or {}).get("escenario", empresa.escenario)
    comun = {
        "producto": producto.nombre,
        "local": local.nombre,
        "costos": {**costos(empresa), "escenario": CLAVES_ESCENARIO[escenario]},
    }
    if resultado and resultado.get("franja") == "motor":
        for s in resultado.get("series", []):
            if s["local"] == local.nombre and s["producto"] == producto.nombre:
                return {
                    **comun,
                    "fechas": s["fechas"],
                    "venta": s["venta"],
                    "agente": s["agente"],
                    "dueno": s["dueno"],
                    "etiquetas": s["etiquetas"],
                    "con_pronosticos": True,
                }

    hasta = ultima_fecha(empresa)
    ventas = Venta.objects.filter(empresa=empresa, producto=producto, local=local)
    if hasta is None or not ventas.exists():
        return None
    desde_historia = Venta.objects.filter(empresa=empresa).order_by("fecha").values_list("fecha", flat=True).first()
    dias = SEMANAS_SIN_MOTOR * 7
    fechas = [hasta - timedelta(days=dias - 1 - i) for i in range(dias)]
    por_fecha = dict(ventas.filter(fecha__gte=fechas[0]).values_list("fecha", "cantidad"))
    venta = [por_fecha.get(f, 0.0) if f >= desde_historia else None for f in fechas]
    sin_linea = sum(1 for f in fechas if f >= desde_historia and f not in por_fecha)
    return {
        **comun,
        "fechas": [f.isoformat() for f in fechas],
        "venta": venta,
        "etiquetas": {"venta": "medido"},
        "supuestos": (
            [f"{sin_linea} días sin línea se tomaron como venta 0 (supuesto)."] if sin_linea else []
        ),
        "con_pronosticos": False,
    }
