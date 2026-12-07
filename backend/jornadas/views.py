"""El día a día (contracts/api.md): productos, aprender, diagnóstico, producción, cierre y
resultados. Las reglas viven en `motor`, `aprobar`, `cierre` y `resultados`; aquí solo las vistas.

Los productos son de `ventas`, pero confirmarlos lanza el motor, así que sus vistas van aquí:
`jornadas` depende de `ventas` y no al revés.
"""
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from empresas.models import Local
from empresas.panel import ultima_fecha
from empresas.serializers import costos
from jornadas import aprobar, cierre, motor, resultados
from jornadas.models import Corrida, FilaProduccion, MotivoCambio, Produccion
from jornadas.reglas import redondear
from justo.api import Conflicto, NoExiste, buscar, cifra, empresa_de
from justo.descargas import respuesta_csv
from produccion.nucleo import CLAVES_ESCENARIO
from ia import columnas as ia_columnas
from ventas.lectura import ErrorLectura
from ventas.models import ArchivoVentas, Producto, Venta
from ventas.views import MENSAJE_YA_REVISADO, asignacion_de, error_lectura, leer_archivo, recibir_archivo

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
                "duracion_origen": p.duracion_origen,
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
            if "duracion" in cambios:
                cambios["duracion_origen"] = "persona"  # ya no es una propuesta de la IA (spec 005)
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


# ---------------------------------------------------------------------------------------------
# Producción (RF-024 a RF-031)
# ---------------------------------------------------------------------------------------------

def fila_de(request, id):
    empresa = empresa_de(request)
    consulta = FilaProduccion.objects.select_related("produccion__empresa", "producto", "local", "aprobada_por")
    return buscar(FilaProduccion, empresa, id, campo_empresa="produccion__empresa", consulta=consulta)


def respuesta_fila(fila):
    fila.refresh_from_db()
    datos = aprobar.datos_fila(fila, bool(fila.produccion.empresa.vende_en_unidades))
    return Response({**datos, "etiquetas": aprobar.ETIQUETAS_FILA})


class ProduccionVista(APIView):
    """`GET /api/produccion`: la última producción de la empresa, por local."""

    def get(self, request):
        return Response(aprobar.datos_produccion(aprobar.ultima_produccion(empresa_de(request))))


class FilaVista(APIView):
    """`PATCH /api/produccion/filas/{id}`: cambia la cantidad, sin aprobar (RF-028)."""

    def patch(self, request, id):
        fila = fila_de(request, id)
        with transaction.atomic():
            aprobar.cambiar(fila, request.data)
        return respuesta_fila(fila)


class AprobarFilaVista(APIView):
    """`POST /api/produccion/filas/{id}/aprobar` (RF-029)."""

    def post(self, request, id):
        fila = fila_de(request, id)
        aprobar.aprobar_fila(fila, request.user, request.data)
        return respuesta_fila(fila)


class AprobarTodoVista(APIView):
    """`POST /api/produccion/aprobar`: todo o nada (RF-029, RF-030)."""

    def post(self, request):
        produccion = aprobar.ultima_produccion(empresa_de(request))
        aprobar.aprobar_todo(produccion, request.user)
        return Response(aprobar.datos_produccion(produccion))


class ReabrirVista(APIView):
    """`POST /api/produccion/reabrir` (RF-030)."""

    def post(self, request):
        produccion = aprobar.ultima_produccion(empresa_de(request))
        aprobar.reabrir(produccion)
        return Response(aprobar.datos_produccion(produccion))


COLUMNAS_PLANILLA = [
    "Local", "Producto", "Categoría", "Cantidad aprobada", "Cantidad sugerida (estimado)",
    "Motivo del cambio", "Aprobada por", "Aprobada a las",
]


class PlanillaVista(APIView):
    """`GET /api/produccion/planilla.csv`: solo las filas aprobadas, en el formato de D15 (RF-031)."""

    def get(self, request):
        produccion = aprobar.ultima_produccion(empresa_de(request))
        filas = [f for f in aprobar.filas_de(produccion) if f.aprobada_en is not None]
        return respuesta_csv(
            f"produccion_{produccion.fecha.isoformat()}.csv",
            COLUMNAS_PLANILLA,
            (
                [
                    f.local.nombre,
                    f.producto.nombre,
                    f.columnas.get("Categoría") if f.columnas else f.producto.categoria,
                    f.aprobada,
                    f.sugerida,
                    MotivoCambio(f.motivo).label if f.motivo else None,
                    f.aprobada_por.nombre if f.aprobada_por else None,
                    timezone.localtime(f.aprobada_en).strftime("%Y-%m-%d %H:%M"),
                ]
                for f in filas
            ),
        )


class SerieVista(APIView):
    """`GET /api/productos/{id}/serie?local={local_id}` (RF-027)."""

    def get(self, request, id):
        empresa = empresa_de(request)
        producto = buscar(Producto, empresa, id)
        id_local = request.query_params.get("local")
        if id_local is None:
            locales = list(empresa.locales.all()[:2])
            if len(locales) != 1:
                raise serializers.ValidationError({"local": ["Indica el local: tu empresa tiene varios."]})
            local = locales[0]
        else:
            local = buscar(Local, empresa, id_local)
        datos = aprobar.serie(empresa, producto, local)
        if datos is None:
            raise NoExiste()
        return Response(datos)


# ---------------------------------------------------------------------------------------------
# Cerrar el día (RF-032 a RF-042)
# ---------------------------------------------------------------------------------------------

class CierreArchivoVista(APIView):
    """`POST /api/cierre/archivo` (multipart: `archivo`): sube y revisa el archivo del día.

    Con las columnas del archivo aprobado lo revisa al tiro y borra el original; si faltan,
    guarda el original y pide la asignación (RF-033).
    """

    def post(self, request):
        empresa = empresa_de(request)
        produccion, _ = cierre.produccion_a_cerrar(empresa)
        contenido, tabla = recibir_archivo(request)
        asignacion = cierre.asignacion_de_la_historia(empresa)
        if cierre.faltan_columnas(asignacion, tabla.columnas):
            # Sin IA (RF-011), pero sin proponer columnas de personas (RF-007).
            propuesta = ia_columnas.por_reglas(tabla.columnas, tabla.filas)
            with transaction.atomic():
                cierre.descartar_sin_usar(empresa)
                archivo = ArchivoVentas(
                    empresa=empresa, tipo=ArchivoVentas.Tipo.CIERRE, extension=tabla.extension,
                    columnas=tabla.columnas, asignacion=propuesta.asignacion,
                    origen_propuesta=propuesta.origen, columnas_excluidas=propuesta.excluidas,
                )
                archivo.original.save(f"x{tabla.extension}", ContentFile(contenido), save=False)
                archivo.save()
            return Response(
                {
                    "id": archivo.id,
                    "fecha": produccion.fecha.isoformat(),
                    "faltan_columnas": True,
                    "mensaje": cierre.MENSAJE_FALTAN_COLUMNAS,
                    "columnas": tabla.columnas,
                    "asignacion": archivo.asignacion,
                },
                status=status.HTTP_201_CREATED,
            )
        revision, cuerpo = cierre.revisar_archivo(empresa, tabla, asignacion, produccion.fecha)
        with transaction.atomic():
            cierre.descartar_sin_usar(empresa)
            archivo = ArchivoVentas.objects.create(
                empresa=empresa, tipo=ArchivoVentas.Tipo.CIERRE, extension=tabla.extension,
                columnas=tabla.columnas,
            )
            cierre.guardar_revision(archivo, tabla, asignacion, revision, cuerpo)
        return Response(cierre.respuesta_archivo(archivo), status=status.HTTP_201_CREATED)


class CierreAsignacionVista(APIView):
    """`POST /api/cierre/archivo/{id}/asignacion` `{"asignacion"}`: responde como la subida."""

    def post(self, request, id):
        empresa = empresa_de(request)
        archivo = buscar(ArchivoVentas, empresa, id)
        if archivo.tipo != ArchivoVentas.Tipo.CIERRE:
            raise NoExiste()
        if archivo.estado != ArchivoVentas.Estado.SUBIDO:
            raise Conflicto("ya_revisado", MENSAJE_YA_REVISADO)
        produccion, _ = cierre.produccion_a_cerrar(empresa)
        asignacion = asignacion_de(request, archivo)
        try:
            tabla = leer_archivo(archivo)
        except ErrorLectura as error:
            raise error_lectura(error) from None
        try:
            revision, cuerpo = cierre.revisar_archivo(empresa, tabla, asignacion, produccion.fecha)
        except Conflicto:
            # Rechazado también es un veredicto: el original se borra (RF-048).
            archivo.borrar_original()
            archivo.estado = ArchivoVentas.Estado.REVISADO
            archivo.veredicto = ArchivoVentas.Veredicto.RECHAZADO
            archivo.columnas = [c for c in tabla.columnas if c in asignacion.values()]
            archivo.asignacion = asignacion
            archivo.save()
            raise
        with transaction.atomic():
            cierre.guardar_revision(archivo, tabla, asignacion, revision, cuerpo)
        return Response(cierre.respuesta_archivo(archivo), status=status.HTTP_201_CREATED)


def datos_del_cierre(request):
    datos = cierre.CierreSerializer(data=request.data)
    datos.is_valid(raise_exception=True)
    return datos.validated_data


class DeducirVista(APIView):
    """`POST /api/cierre/deducir`: lo que deduce la app, sin guardar (RF-035 a RF-037)."""

    def post(self, request):
        empresa = empresa_de(request)
        return Response(cierre.respuesta_borrador(cierre.armar_borrador(empresa, datos_del_cierre(request))))


class CierreVista(APIView):
    """`POST /api/cierre`: guarda el cierre y vuelve a aprender (RF-038 a RF-041)."""

    def post(self, request):
        empresa = empresa_de(request)
        guardado, corrida, borrador = cierre.guardar(empresa, request.user, datos_del_cierre(request))
        return Response(
            {
                "cierre": cierre.datos_cierre(guardado),
                "corrida": motor.datos_corrida(corrida),
                "productos_nuevos": borrador.productos_nuevos,
                "avisos": borrador.avisos,
            },
            status=status.HTTP_201_CREATED,
        )


class ResultadosVista(APIView):
    """`GET /api/resultados`: cómo resultó el último día cerrado (RF-042 a RF-044)."""

    def get(self, request):
        return Response(resultados.resultados(empresa_de(request)))
