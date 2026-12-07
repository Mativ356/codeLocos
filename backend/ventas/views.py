"""Archivo de historia: subir, ver, revisar, descargar problemas, la plantilla y la historia
(contracts/api.md).

La lectura y la revisión son módulos puros (`lectura`, `columnas`, `revision`); aquí solo se
guarda y se responde.
"""
from concurrent.futures import ThreadPoolExecutor

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from ia import columnas as ia_columnas
from ia import duracion as ia_duracion
from ia import explicacion as ia_explicacion
from justo.api import Conflicto, ErrorApi, NoExiste, buscar, empresa_de
from justo.descargas import numero_exacto, respuesta_csv
from ventas import columnas as col
from ventas.historia import descartar_historia, hay_productos_confirmados
from ventas.lectura import ErrorLectura, LIMITE_BYTES, leer
from ventas.models import ArchivoVentas, LineaProblema, Producto, Venta
from ventas.revision import revisar, vista_previa

AVISO_DATOS_PERSONALES = (
    "El producto, el local y la categoría no deben traer nombres ni datos de clientes."
)
MENSAJE_CONFIRMADOS = (
    "Ya confirmaste tus productos: la historia de ventas no se puede reemplazar desde aquí."
)
MENSAJE_VENCIDO = (
    "El archivo se borró porque pasaron más de 24 horas sin revisarlo. Súbelo de nuevo."
)
MENSAJE_YA_REVISADO = "Este archivo ya se revisó. Si quieres cambiar algo, sube el archivo de nuevo."

# Etiquetas de la revisión (contrato, «Etiquetas»).
ETIQUETAS_REVISION = {
    **{f"resumen.{campo}": "medido" for campo in (
        "dias", "semanas", "productos", "locales", "dias_sin_venta",
        "lineas", "lineas_usadas", "lineas_sumadas",
    )},
    "problemas[].lineas": "medido",
    "observaciones[].dias": "supuesto",
}


def leer_archivo(archivo: ArchivoVentas):
    """Vuelve a leer el original del disco; `409 original_vencido` si ya no está."""
    if not archivo.original:
        raise Conflicto("original_vencido", MENSAJE_VENCIDO)
    try:
        with archivo.original.open("rb") as f:
            contenido = f.read()
    except FileNotFoundError:
        raise Conflicto("original_vencido", MENSAJE_VENCIDO) from None
    return leer(contenido, f"archivo{archivo.extension}")


def error_lectura(error: ErrorLectura):
    return ErrorApi(error.codigo, error.mensaje, status_code=400, que_hacer=error.que_hacer)


def recibir_archivo(request):
    """El archivo subido en `archivo` (multipart): (contenido, extensión)."""
    subido = request.FILES.get("archivo")
    if subido is None:
        raise serializers.ValidationError({"archivo": ["Elige un archivo para subir."]})
    try:
        if subido.size > LIMITE_BYTES:
            leer(b"", subido.name, tamano=subido.size)
        contenido = subido.read()
        tabla = leer(contenido, subido.name)
    except ErrorLectura as error:
        raise error_lectura(error) from None
    return contenido, tabla


def asignacion_de(request, archivo):
    asignacion = request.data.get("asignacion")
    errores = col.errores_asignacion(asignacion, archivo.columnas)
    if errores:
        raise serializers.ValidationError(errores)
    return col.completa(asignacion)


def nombres_locales(empresa):
    return [local.nombre for local in empresa.locales.all()]


def archivo_de_historia(request, id):
    empresa = empresa_de(request)
    archivo = buscar(ArchivoVentas, empresa, id)
    if archivo.tipo != ArchivoVentas.Tipo.HISTORIA:
        raise NoExiste()
    return empresa, archivo


class ArchivosVista(APIView):
    """`POST /api/ventas/archivos` sube un archivo de historia; `GET` lista los subidos."""

    def post(self, request):
        empresa = empresa_de(request)
        if hay_productos_confirmados(empresa):
            raise Conflicto("productos_confirmados", MENSAJE_CONFIRMADOS)
        contenido, tabla = recibir_archivo(request)
        # Antes de la transacción: la IA puede tardar y SQLite bloquea al escribir (D6).
        propuesta = ia_columnas.proponer(tabla.columnas, tabla.filas)
        with transaction.atomic():
            # El anterior sin confirmar queda reemplazado, con sus ventas y líneas (RF-016).
            descartar_historia(empresa)
            archivo = ArchivoVentas(
                empresa=empresa,
                tipo=ArchivoVentas.Tipo.HISTORIA,
                extension=tabla.extension,
                columnas=tabla.columnas,
                asignacion=propuesta.asignacion,
                origen_propuesta=propuesta.origen,
                columnas_excluidas=propuesta.excluidas,
            )
            archivo.original.save(f"x{tabla.extension}", ContentFile(contenido), save=False)
            archivo.save()
        return Response(
            {
                "id": archivo.id,
                "columnas": tabla.columnas,
                "columnas_propuestas": propuesta.asignacion,
                "origen_propuesta": propuesta.origen,
                "columnas_excluidas": propuesta.excluidas,
                "ia": propuesta.ia,
                "aviso_datos_personales": AVISO_DATOS_PERSONALES,
            },
            status=status.HTTP_201_CREATED,
        )

    def get(self, request):
        empresa = empresa_de(request)
        archivos = ArchivoVentas.objects.filter(empresa=empresa)
        return Response(
            {
                "archivos": [
                    {
                        "id": a.id,
                        "tipo": a.tipo,
                        "subido": timezone.localtime(a.subido).isoformat(),
                        "estado": a.estado,
                        "veredicto": a.veredicto or None,
                        "resumen": (a.revision or {}).get("resumen"),
                    }
                    for a in archivos
                ],
                "etiquetas": {"archivos[].resumen.*": "medido"},
            }
        )


class VistaPreviaVista(APIView):
    """`POST /api/ventas/archivos/{id}/vista`: las primeras 10 filas leídas (RF-009)."""

    def post(self, request, id):
        empresa, archivo = archivo_de_historia(request, id)
        if archivo.estado != ArchivoVentas.Estado.SUBIDO:
            raise Conflicto("ya_revisado", MENSAJE_YA_REVISADO)
        asignacion = asignacion_de(request, archivo)
        try:
            tabla = leer_archivo(archivo)
        except ErrorLectura as error:
            raise error_lectura(error) from None
        filas = vista_previa(tabla, asignacion, nombres_locales(empresa), timezone.localdate())
        return Response({"filas": filas, "etiquetas": {"filas[].cantidad": "medido"}})


def revision_a_dict(revision) -> dict:
    """Lo que la revisión dice, sin descargas: lo que se explica (spec 005, RF-006)."""
    return {
        "veredicto": revision.veredicto,
        "motivos": revision.motivos,
        "resumen": revision.resumen,
        "problemas": revision.problemas,
        "observaciones": revision.observaciones,
    }


def pedir_a_la_ia(empresa, revision):
    """`(duraciones, explicacion)`, pedidas a la vez y antes de la transacción (spec 005, D6):
    la IA puede tardar, y con SQLite esperar dentro de una transacción bloquea a todos."""
    productos = [{"nombre": nombre, "categoria": datos["categoria"]}
                 for nombre, datos in sorted(revision.productos.items())] if revision.aprobado else []
    with ThreadPoolExecutor(max_workers=2) as hilos:
        duraciones = hilos.submit(ia_duracion.proponer, empresa.rubro, productos)
        explicacion = hilos.submit(ia_explicacion.explicar, revision_a_dict(revision))
        return duraciones.result(), explicacion.result()


def cuerpo_revision(archivo, revision, explicacion):
    """La respuesta de la revisión; también es lo que se guarda en `archivo.revision`."""
    problemas = []
    for problema in revision.problemas:
        problema = dict(problema)
        if revision.aprobado:
            problema["descarga"] = f"/api/ventas/archivos/{archivo.id}/problemas/{problema['codigo']}.csv"
        problemas.append(problema)
    return {
        "id": archivo.id,
        "veredicto": revision.veredicto,
        "motivos": revision.motivos,
        "resumen": revision.resumen,
        "problemas": problemas,
        "observaciones": revision.observaciones,
        # Texto, sin etiqueta: las cifras que nombra son las de arriba (spec 005, RN-003).
        "explicacion": ia_explicacion.publica(explicacion),
        "siguiente": "revisar_productos" if revision.aprobado else "subir_ventas",
    }


class RevisionVista(APIView):
    """`POST /api/ventas/archivos/{id}/revision`: revisa, da el veredicto y borra el original
    (RF-012 a RF-015, RF-048)."""

    def post(self, request, id):
        empresa, archivo = archivo_de_historia(request, id)
        if archivo.estado != ArchivoVentas.Estado.SUBIDO:
            raise Conflicto("ya_revisado", MENSAJE_YA_REVISADO)
        if hay_productos_confirmados(empresa):
            raise Conflicto("productos_confirmados", MENSAJE_CONFIRMADOS)
        asignacion = asignacion_de(request, archivo)
        try:
            tabla = leer_archivo(archivo)
        except ErrorLectura as error:
            raise error_lectura(error) from None
        revision = revisar(tabla, asignacion, nombres_locales(empresa), timezone.localdate())
        duraciones, explicacion = pedir_a_la_ia(empresa, revision)
        with transaction.atomic():
            if revision.aprobado:
                guardar_historia(empresa, archivo, revision, duraciones.propuestas)
            archivo.asignacion = asignacion
            # Solo quedan los encabezados asignados (RF-048).
            archivo.columnas = [c for c in tabla.columnas if c in asignacion.values()]
            archivo.columnas_excluidas = [
                e for e in archivo.columnas_excluidas if e["columna"] in archivo.columnas
            ]
            archivo.estado = ArchivoVentas.Estado.REVISADO
            archivo.veredicto = revision.veredicto
            archivo.revision = cuerpo_revision(archivo, revision, explicacion)
            archivo.borrar_original()
            archivo.save()
        cuerpo = dict(archivo.revision)
        cuerpo["etiquetas"] = ETIQUETAS_REVISION
        return Response(cuerpo)


def guardar_historia(empresa, archivo, revision, duraciones=None):
    """Guarda productos, ventas sumadas y líneas con problemas de un archivo aprobado (D9).

    `duraciones`: las que propuso la IA (spec 005); el resto queda en «1 día» por la regla.
    """
    duraciones = duraciones or {}
    locales = {local.nombre: local for local in empresa.locales.all()}
    productos = Producto.objects.bulk_create(
        [
            Producto(
                empresa=empresa,
                nombre=nombre,
                categoria=datos["categoria"],
                primera_fecha=datos["primera_fecha"],
                duracion=duraciones.get(nombre, Producto.Duracion.UN_DIA),
                duracion_origen="ia" if nombre in duraciones else "regla",
            )
            for nombre, datos in sorted(revision.productos.items())
        ]
    )
    por_nombre = {producto.nombre: producto for producto in productos}
    Venta.objects.bulk_create(
        [
            Venta(
                empresa=empresa,
                local=locales[venta["local"]],
                producto=por_nombre[venta["producto"]],
                fecha=venta["fecha"],
                cantidad=venta["cantidad"],
            )
            for venta in revision.ventas
        ],
        batch_size=2000,
    )
    LineaProblema.objects.bulk_create(
        [LineaProblema(archivo=archivo, **linea) for linea in revision.lineas_problema],
        batch_size=2000,
    )
    empresa.vende_en_unidades = revision.todas_enteras
    empresa.save(update_fields=["vende_en_unidades"])


class ArchivoVista(APIView):
    """`GET /api/ventas/archivos/{id}`: la revisión guardada, o el archivo sin revisar."""

    def get(self, request, id):
        empresa = empresa_de(request)
        archivo = buscar(ArchivoVentas, empresa, id)
        if archivo.revision:
            cuerpo = dict(archivo.revision)
            cuerpo["etiquetas"] = ETIQUETAS_REVISION
            return Response(cuerpo)
        return Response(
            {
                "id": archivo.id,
                "estado": archivo.estado,
                "columnas": archivo.columnas,
                "columnas_propuestas": archivo.asignacion,
                "origen_propuesta": archivo.origen_propuesta or None,
                "columnas_excluidas": archivo.columnas_excluidas,
                "original_disponible": bool(archivo.original),
            }
        )


class ProblemasCsvVista(APIView):
    """`GET /api/ventas/archivos/{id}/problemas/{codigo}.csv`: `fila` más las columnas
    asignadas, como venían (RF-013). Un archivo rechazado no tiene descarga (RF-048)."""

    def get(self, request, id, codigo):
        empresa = empresa_de(request)
        archivo = buscar(ArchivoVentas, empresa, id)
        if not archivo.aprobado:
            raise NoExiste()
        asignados = [(dato, columna) for dato, columna in col.completa(archivo.asignacion).items() if columna]
        lineas = LineaProblema.objects.filter(archivo=archivo, problema=codigo)
        filas = ([linea.fila] + [linea.valores.get(dato, "") for dato, _ in asignados] for linea in lineas)
        return respuesta_csv(
            f"lineas_{codigo}.csv", ["fila"] + [columna for _, columna in asignados], filas
        )


class PlantillaVista(APIView):
    """`GET /api/ventas/plantilla.csv` (RF-007): 3 filas de ejemplo, marcadas como ilustrativas."""

    permission_classes = [AllowAny]

    def get(self, request):
        filas = [
            ["25-06-2024", "Providencia", "Hallulla (ejemplo)", "Pan", 132.0],
            ["25-06-2024", "Providencia", "Marraqueta (ejemplo)", "Pan", 98.5],
            ["26-06-2024", "Providencia", "Hallulla (ejemplo)", "Pan", 120.0],
        ]
        return respuesta_csv("plantilla_ventas.csv", list(col.PLANTILLA), filas)


COLUMNAS_HISTORIA = ["fecha", "local", "producto", "categoria", "cantidad", "origen"]  # D15


class HistoriaCsvVista(APIView):
    """`GET /api/ventas/historia.csv` (RF-045): toda la historia de ventas de la empresa, con las
    ventas de los cierres. La cantidad va con todos sus decimales, como se guardó, así el archivo
    se puede volver a subir sin perder nada."""

    def get(self, request):
        empresa = empresa_de(request)
        ventas = (
            Venta.objects.filter(empresa=empresa)
            .select_related("local", "producto")
            .order_by("fecha", "local__nombre", "producto__nombre")
        )
        filas = (
            [v.fecha.isoformat(), v.local.nombre, v.producto.nombre, v.producto.categoria,
             numero_exacto(v.cantidad), v.origen]
            for v in ventas
        )
        return respuesta_csv("historia_ventas.csv", COLUMNAS_HISTORIA, filas)
