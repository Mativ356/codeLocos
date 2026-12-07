"""Productos y corrida del motor (contracts/api.md, «Productos» y «Aprender»).

Los productos son de `ventas`, pero confirmarlos lanza el motor, así que sus vistas van aquí:
`jornadas` depende de `ventas` y no al revés.
"""
from django.db import transaction
from django.db.models import Sum
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from empresas.panel import ultima_fecha
from empresas.serializers import costos
from jornadas import motor
from jornadas.models import Corrida, Produccion
from jornadas.reglas import redondear
from justo.api import Conflicto, NoExiste, cifra, empresa_de
from produccion.nucleo import CLAVES_ESCENARIO
from ventas.models import Producto, Venta

MENSAJE_CONFIRMADO = (
    "Estos productos ya están confirmados y no se pueden cambiar: {nombres}."
)
MENSAJE_SIN_PRODUCTOS_MOTOR = (
    "Ningún producto entraría al motor: todos duran varios días o ya no se venden. Deja al menos "
    "uno de un día que se siga vendiendo."
)
MENSAJE_SIN_CORRIDA = "Todavía no hay nada que aprender: primero confirma tus productos."
MENSAJE_CORRIDA_ACTIVA = "Justo ya está aprendiendo de tus ventas. Espera a que termine."
MENSAJE_SIN_DIAGNOSTICO = "Todavía no hay diagnóstico: Justo no ha terminado de aprender de tus ventas."
MENSAJE_NADA_QUE_REINTENTAR = "La última vez que Justo aprendió terminó bien: no hay nada que reintentar."

ETIQUETAS_PRODUCTOS = {
    "productos[].venta_media": "medido",
    **{f"conteo.{campo}": "medido" for campo in ("todos", "varios_dias", "no_se_venden", "propuestas")},
}


# ---------------------------------------------------------------------------------------------
# Productos (RF-017, RF-018, RF-041)
# ---------------------------------------------------------------------------------------------

def venta_media(producto, total, ultima):
    """RF-017: lo vendido en todos los locales dividido por los días desde su primera venta hasta
    la última fecha de la historia. Sin venta mayor que 0, es 0."""
    if producto.primera_fecha is None or ultima is None:
        return 0.0
    dias = (ultima - producto.primera_fecha).days + 1
    return redondear(total / dias, False)


def lista_productos(empresa):
    productos = list(Producto.objects.filter(empresa=empresa))
    totales = dict(
        Venta.objects.filter(empresa=empresa)
        .values_list("producto_id")
        .annotate(total=Sum("cantidad"))
        .values_list("producto_id", "total")
    )
    ultima = ultima_fecha(empresa)
    hay_confirmados = any(p.confirmado for p in productos)
    propuestas = sum(not p.confirmado for p in productos)
    return {
        "productos": [
            {
                "id": p.id,
                "nombre": p.nombre,
                "categoria": p.categoria or None,
                "venta_media": cifra(venta_media(p, totales.get(p.id, 0.0), ultima), "medido"),
                "duracion": p.duracion,
                "duracion_propuesta": not p.confirmado,
                "se_vende": p.se_vende,
                # RF-041: los que llegan en un cierre, después de la primera confirmación.
                "nuevo": hay_confirmados and not p.confirmado,
            }
            for p in productos
        ],
        "conteo": {
            "todos": len(productos),
            "varios_dias": sum(p.duracion == Producto.Duracion.VARIOS_DIAS for p in productos),
            "no_se_venden": sum(not p.se_vende for p in productos),
            "propuestas": propuestas,
        },
        "confirmados": bool(productos) and propuestas == 0,
        "etiquetas": ETIQUETAS_PRODUCTOS,
    }


class CambioProductosSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, required=False)
    categoria = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    duracion = serializers.ChoiceField(choices=Producto.Duracion.choices, required=False)
    se_vende = serializers.BooleanField(required=False)

    def validate(self, datos):
        if ("ids" in datos) == ("categoria" in datos):
            raise serializers.ValidationError(
                {"ids": ["Indica los productos con «ids» o con «categoria», uno de los dos."]}
            )
        if "duracion" not in datos and "se_vende" not in datos:
            raise serializers.ValidationError(
                {"duracion": ["Indica qué cambiar: «duracion», «se_vende» o los dos."]}
            )
        return datos


def confirmados_409(productos):
    return Conflicto(
        "producto_confirmado",
        MENSAJE_CONFIRMADO.format(nombres=", ".join(p.nombre for p in productos)),
        productos=[{"id": p.id, "nombre": p.nombre} for p in productos],
    )


class ProductosVista(APIView):
    """`GET /api/productos` y `PATCH /api/productos` (RF-017, RF-018)."""

    def get(self, request):
        return Response(lista_productos(empresa_de(request)))

    def patch(self, request):
        empresa = empresa_de(request)
        datos = CambioProductosSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        datos = datos.validated_data

        with transaction.atomic():
            if "ids" in datos:
                ids = set(datos["ids"])
                elegidos = list(Producto.objects.filter(empresa=empresa, id__in=ids))
                if len(elegidos) != len(ids):  # alguno es de otra empresa o no existe (RF-047)
                    raise NoExiste()
                confirmados = [p for p in elegidos if p.confirmado]
                if confirmados:
                    raise confirmados_409(confirmados)
            else:
                # Por categoría se cambian sus propuestas; si no le queda ninguna, es un 409.
                de_la_categoria = list(Producto.objects.filter(empresa=empresa, categoria=datos["categoria"]))
                if not de_la_categoria:
                    raise serializers.ValidationError(
                        {"categoria": ["No hay productos con esa categoría."]}
                    )
                elegidos = [p for p in de_la_categoria if not p.confirmado]
                if not elegidos:
                    raise confirmados_409(de_la_categoria)

            cambios = {campo: datos[campo] for campo in ("duracion", "se_vende") if campo in datos}
            Producto.objects.filter(id__in=[p.id for p in elegidos]).update(**cambios)
        return Response(lista_productos(empresa))


class ConfirmarProductosVista(APIView):
    """`POST /api/productos/confirmar` (RF-018, RF-020).

    Confirma todas las propuestas. Si la empresa todavía no tiene producción, lanza la corrida;
    si ya hay una activa, devuelve esa.
    """

    def post(self, request):
        empresa = empresa_de(request)
        with transaction.atomic():
            entrarian = Producto.objects.filter(
                empresa=empresa, duracion=Producto.Duracion.UN_DIA, se_vende=True
            )
            if not entrarian.exists():
                raise Conflicto("sin_productos_motor", MENSAJE_SIN_PRODUCTOS_MOTOR)
            Producto.objects.filter(empresa=empresa, confirmado=False).update(confirmado=True)
            if Produccion.objects.filter(empresa=empresa).exists():
                corrida, nueva = Corrida.objects.filter(empresa=empresa).first(), False
            else:
                corrida, nueva = motor.lanzar(empresa, Corrida.Motivo.PRODUCTOS_CONFIRMADOS)
        codigo = status.HTTP_202_ACCEPTED if nueva else status.HTTP_200_OK
        return Response({"corrida": motor.datos_corrida(corrida)}, status=codigo)


# ---------------------------------------------------------------------------------------------
# Corrida (RF-020, RF-021)
# ---------------------------------------------------------------------------------------------

def ultima_corrida(empresa):
    """La corrida más reciente, después de marcar `fallo` las que quedaron a medias (D10)."""
    motor.marcar_a_medias(empresa)
    return Corrida.objects.filter(empresa=empresa).first()


class CorridaVista(APIView):
    """`GET /api/corrida`: la última corrida con la descripción de los pasos."""

    def get(self, request):
        corrida = ultima_corrida(empresa_de(request))
        if corrida is None:
            raise Conflicto("sin_corrida", MENSAJE_SIN_CORRIDA)
        return Response(motor.datos_corrida(corrida))


class ReintentarVista(APIView):
    """`POST /api/corrida/reintentar`: solo si la última corrida falló (RF-021)."""

    def post(self, request):
        empresa = empresa_de(request)
        with transaction.atomic():
            corrida = ultima_corrida(empresa)
            if corrida is None:
                raise Conflicto("sin_corrida", MENSAJE_SIN_CORRIDA)
            if corrida.activa:
                raise Conflicto("corrida_activa", MENSAJE_CORRIDA_ACTIVA)
            if corrida.estado != Corrida.Estado.FALLO:
                raise Conflicto("nada_que_reintentar", MENSAJE_NADA_QUE_REINTENTAR)
            corrida, nueva = motor.lanzar(empresa, Corrida.Motivo.REINTENTO)
        if not nueva:
            raise Conflicto("corrida_activa", MENSAJE_CORRIDA_ACTIVA)
        return Response({"corrida": motor.datos_corrida(corrida)}, status=status.HTTP_202_ACCEPTED)


# ---------------------------------------------------------------------------------------------
# ¿Me sirve? (RF-022, RF-023)
# ---------------------------------------------------------------------------------------------

ETIQUETAS_DIAGNOSTICO = {
    "dias_historia": "medido",
    "semanas_faltantes": "medido",
    **{f"diagnostico.{campo}": "medido" for campo in ("mejora", "wape_agente", "wape_dueno")},
    **{f"diagnostico.por_tipo[].{campo}": "medido" for campo in ("series", "wape_agente", "wape_dueno")},
    "conteo.*": "medido",
    "costos": "supuesto",
}


class DiagnosticoVista(APIView):
    """`GET /api/diagnostico`: el diagnóstico de la spec 003 desde la última corrida lista.

    Con 90 días o más trae la mejora, los errores, los períodos y el detalle por tipo de demanda
    (RF-022); con 14 a 89 días, `diagnostico` es `null` y `semanas_faltantes` dice cuántas
    semanas faltan para 90 días. Las cifras son las del motor, sin cambiarlas.
    """

    def get(self, request):
        empresa = empresa_de(request)
        corrida = Corrida.objects.filter(empresa=empresa, estado=Corrida.Estado.LISTO).first()
        if corrida is None:
            raise Conflicto("sin_diagnostico", MENSAJE_SIN_DIAGNOSTICO)
        resultado = corrida.resultado
        return Response(
            {
                "franja": resultado["franja"],
                "dias_historia": resultado["dias_historia"],
                "semanas_faltantes": resultado["semanas_faltantes"],
                "manana": resultado["manana"],
                "diagnostico": resultado["diagnostico"],
                "conteo": resultado["conteo"],
                # El escenario con que corrió el motor (RN-004): el rubro ya no cambia.
                "costos": {**costos(empresa), "escenario": CLAVES_ESCENARIO[resultado["escenario"]]},
                "supuestos": resultado["supuestos"],
                "avisos": resultado["avisos"],
                "corrida": corrida.id,
                "etiquetas": ETIQUETAS_DIAGNOSTICO,
            }
        )
