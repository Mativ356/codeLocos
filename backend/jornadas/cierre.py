"""Cerrar el día (RF-032 a RF-042).

1. **Qué día**: lo decide el servidor (RF-032): el de la última producción aprobada, o el último
   cerrado mientras se pueda volver a cerrar (RF-040).
2. **Archivo del día**: se lee con las reglas y la asignación del archivo aprobado (RF-033) y se
   revisa en modo cierre (RF-034). El original se borra al revisarlo (RF-048); quedan solo las
   ventas del día ya sumadas y las líneas con problemas, con las columnas asignadas.
3. **Borrador** (`deducir`): lo producido, lo vendido, lo que sobró, el estado y quién acertó,
   sin guardar (RF-035 a RF-037).
4. **Guardar**: el cierre, sus filas y las ventas del día en la historia; los productos nuevos
   como propuesta; la producción pasa a `cerrada` y se vuelve a aprender (RF-038 a RF-041).
"""
from dataclasses import dataclass
from datetime import date
from typing import Optional

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from jornadas import motor, reglas
from jornadas.models import Cierre, Corrida, FilaCierre, MotivoDiaRaro, Produccion, TipoFila
from justo.api import Conflicto, NoExiste, cifra
from ventas import columnas as col
from ventas.historia import archivo_aprobado
from ventas.models import ArchivoVentas, LineaProblema, Producto, Venta
from ventas.revision import revisar

MENSAJE_NADA_QUE_CERRAR = "Todavía no hay una producción que cerrar: Justo no ha terminado de aprender."
MENSAJE_PRIMERO_APROBAR = "Primero aprueba la producción del {fecha}; después puedes cerrar ese día."
MENSAJE_CORRIDA_ACTIVA = "Justo está aprendiendo de tus ventas. Espera a que termine para cerrar el día."
MENSAJE_SIGUIENTE_APROBADO = (
    "Ya aprobaste productos del {fecha}: el día anterior ya no se puede volver a cerrar."
)
MENSAJE_SIN_LINEAS = "El archivo no trae ventas del {fecha}, el día que se cierra. Trae ventas de: {fechas}."
MENSAJE_SIN_FECHAS = "El archivo no trae ventas del {fecha}, el día que se cierra, ni fechas que se puedan leer."
MENSAJE_SIN_LINEAS_USABLES = (
    "Ninguna línea del {fecha} se puede usar: revisa los problemas y sube el archivo de nuevo."
)
MENSAJE_FALTAN_COLUMNAS = (
    "Este archivo no trae las mismas columnas que el de tu historia: indica qué columna es cada dato."
)
MENSAJE_ARCHIVO_NO_SIRVE = "Este archivo no es el del día que se cierra. Súbelo de nuevo."
MENSAJE_FALTA_ARCHIVO = "Sube el archivo de ventas del día, o marca que el local no abrió."

AVISO_SIN_LINEAS = "{n} {productos} no {tuvo} líneas en el archivo: se tomó como venta 0 (supuesto)."
AVISO_NUEVOS = (
    "{n} {productos} {nuevo} en el archivo del día: {queda} en Productos para que confirmes su "
    "duración y no {entra} al motor hasta entonces."
)
AVISO_NO_ABRIO = "El local no abrió: lo producido y lo vendido quedan en 0 (supuesto) y no se compara nada."
AVISO_REVISAR = "{n} {productos} {vendio} más de lo producido: revisa esos datos."
AVISO_DIA_RARO = "El día fuera de lo normal se guarda, pero el motor todavía no lo usa."
AVISO_MOTOR = (
    "Lo producido y lo agotado se guardan, pero el motor todavía no los usa: sin la hora del "
    "agotado no se sabe cuánto faltó."
)

ETIQUETAS_CIERRE = {
    "productos[].vendido": "medido",
    "productos[].vendido (origen sin_lineas)": "supuesto",
    "productos[].producido": "medido",
    "productos[].sobro": "medido",
    "productos[].aprobada": "medido",
    "productos[].sugerida": "la de la sugerida de su fila en la producción",
    "productos[].estado = se_agoto": "estimado",
    "productos[].acerto": "medido",
    "productos[].acerto (se agotó)": "estimado",
    "umbral_quedo_bien": "supuesto",
}
ETIQUETAS_ARCHIVO_CIERRE = {
    "lineas_del_dia": "medido",
    "otras_fechas.lineas": "medido",
    "problemas[].lineas": "medido",
    "resumen.*": "medido",
}


def plural(n, uno, varios):
    return uno if n == 1 else varios


# ---------------------------------------------------------------------------------------------
# Qué día se cierra (RF-032, RF-040, T050)
# ---------------------------------------------------------------------------------------------

def produccion_a_cerrar(empresa):
    """La producción del día que se puede cerrar y si es volver a cerrarlo: `(produccion, otra_vez)`.

    - La última producción, si está aprobada.
    - El último día cerrado (RF-040), si no hay una corrida en curso y ningún producto del día
      siguiente está aprobado.
    """
    motor.marcar_a_medias(empresa)
    if motor.corrida_activa(empresa) is not None:
        raise Conflicto("corrida_activa", MENSAJE_CORRIDA_ACTIVA)
    ultima = Produccion.objects.filter(empresa=empresa).first()
    if ultima is None:
        raise Conflicto("nada_que_cerrar", MENSAJE_NADA_QUE_CERRAR)
    if ultima.estado == Produccion.Estado.APROBADA:
        return ultima, False
    if ultima.estado == Produccion.Estado.CERRADA:
        return ultima, True
    anterior = Produccion.objects.filter(
        empresa=empresa, estado=Produccion.Estado.CERRADA, fecha__lt=ultima.fecha
    ).first()
    if anterior is None:
        raise Conflicto("nada_que_cerrar", MENSAJE_PRIMERO_APROBAR.format(fecha=fecha_texto(ultima.fecha)))
    if ultima.filas.filter(aprobada_en__isnull=False).exists():
        raise Conflicto("siguiente_aprobado", MENSAJE_SIGUIENTE_APROBADO.format(fecha=fecha_texto(ultima.fecha)))
    return anterior, True


def dia_que_se_puede_cerrar(empresa):
    """Para el panel: `(produccion, otra_vez)` o `None`, sin errores."""
    try:
        return produccion_a_cerrar(empresa)
    except Conflicto:
        return None


def fecha_texto(fecha: date) -> str:
    return fecha.strftime("%d-%m-%Y")


# ---------------------------------------------------------------------------------------------
# El archivo del día (T047, RF-033, RF-034)
# ---------------------------------------------------------------------------------------------

def asignacion_de_la_historia(empresa):
    historia = archivo_aprobado(empresa)
    return col.completa(historia.asignacion) if historia else None


def faltan_columnas(asignacion, columnas):
    """RF-033: la asignación del archivo aprobado sirve si el archivo del día trae sus columnas."""
    if asignacion is None:
        return True
    return not {c for c in asignacion.values() if c} <= set(columnas)


def revisar_archivo(empresa, tabla, asignacion, fecha):
    """Revisa el archivo del día (RF-034). Devuelve `(revision, cuerpo)` o un `409`."""
    locales = [local.nombre for local in empresa.locales.all()]
    revision = revisar(tabla, asignacion, locales, timezone.localdate(), modo="cierre", fecha_cierre=fecha)
    if revision.motivos:  # faltan columnas obligatorias o los locales no calzan (RN-006)
        raise Conflicto(
            "archivo_rechazado", revision.motivos[0]["texto"], motivos=revision.motivos
        )
    if revision.lineas_del_dia == 0:
        fechas = [f.isoformat() for f in revision.otras_fechas]
        if fechas:
            mensaje = MENSAJE_SIN_LINEAS.format(
                fecha=fecha_texto(fecha), fechas=", ".join(fecha_texto(f) for f in revision.otras_fechas)
            )
        else:
            mensaje = MENSAJE_SIN_FECHAS.format(fecha=fecha_texto(fecha))
        raise Conflicto("sin_lineas_del_dia", mensaje, fechas=fechas)
    if not revision.aprobado:
        raise Conflicto(
            "archivo_rechazado", MENSAJE_SIN_LINEAS_USABLES.format(fecha=fecha_texto(fecha)),
            problemas=revision.problemas,
        )
    existentes = set(Producto.objects.filter(empresa=empresa).values_list("nombre", flat=True))
    nuevos = sorted(set(revision.productos) - existentes)
    otra_fecha = next((p["lineas"] for p in revision.problemas if p["codigo"] == "otra_fecha"), 0)
    cuerpo = {
        "fecha": fecha.isoformat(),
        "asignacion": asignacion,
        "faltan_columnas": False,
        "lineas_del_dia": revision.lineas_del_dia,
        "otras_fechas": {"lineas": otra_fecha, "fechas": [f.isoformat() for f in revision.otras_fechas]},
        "problemas": [p for p in revision.problemas if p["codigo"] != "otra_fecha"],
        "productos_nuevos": nuevos,
        "resumen": revision.resumen,
    }
    return revision, cuerpo


def guardar_revision(archivo, tabla, asignacion, revision, cuerpo):
    """Guarda lo que hace falta para cerrar y borra el original (RF-048): las ventas del día ya
    sumadas, la categoría de los productos nuevos y las líneas con problemas (solo las columnas
    asignadas)."""
    archivo.asignacion = asignacion
    archivo.columnas = [c for c in tabla.columnas if c in asignacion.values()]
    archivo.estado = ArchivoVentas.Estado.REVISADO
    archivo.veredicto = revision.veredicto
    archivo.revision = {
        **cuerpo,
        "id": archivo.id,
        "ventas": [
            {"local": v["local"], "producto": v["producto"], "cantidad": v["cantidad"]} for v in revision.ventas
        ],
        "categorias": {n: revision.productos[n]["categoria"] for n in cuerpo["productos_nuevos"]},
        "lineas_problema": [
            {**linea, "fecha": linea["fecha"].isoformat() if linea["fecha"] else None}
            for linea in revision.lineas_problema
        ],
    }
    archivo.borrar_original()
    archivo.save()


def respuesta_archivo(archivo):
    guardado = archivo.revision
    claves = ("fecha", "asignacion", "faltan_columnas", "lineas_del_dia", "otras_fechas", "problemas",
              "productos_nuevos", "resumen")
    return {"id": archivo.id, **{k: guardado[k] for k in claves}, "etiquetas": ETIQUETAS_ARCHIVO_CIERRE}


def descartar_sin_usar(empresa):
    """Los archivos del cierre subidos antes y que ningún cierre usa quedan reemplazados."""
    usados = Cierre.objects.filter(produccion__empresa=empresa).values_list("archivo_id", flat=True)
    sin_usar = (
        ArchivoVentas.objects.filter(empresa=empresa, tipo=ArchivoVentas.Tipo.CIERRE)
        .exclude(estado=ArchivoVentas.Estado.REEMPLAZADO)
        .exclude(id__in=[i for i in usados if i])
    )
    for archivo in sin_usar:
        archivo.borrar_original()
        archivo.estado = ArchivoVentas.Estado.REEMPLAZADO
        archivo.save(update_fields=["original", "estado"])


# ---------------------------------------------------------------------------------------------
# El borrador (T048, RF-035 a RF-037)
# ---------------------------------------------------------------------------------------------

class CorreccionSerializer(serializers.Serializer):
    local = serializers.IntegerField()
    # El id del producto; un producto nuevo del archivo del día va por su nombre.
    producto = serializers.JSONField()
    producido = serializers.FloatField(min_value=0, required=False, allow_null=True)
    vendido = serializers.FloatField(min_value=0, required=False, allow_null=True)

    def validate_producto(self, valor):
        if isinstance(valor, bool) or not isinstance(valor, (int, str)) or valor == "":
            raise serializers.ValidationError("Indica el producto por su id, o por su nombre si es nuevo.")
        return valor

    def validate(self, datos):
        if datos.get("producido") is None and datos.get("vendido") is None:
            raise serializers.ValidationError("Cada corrección trae lo producido, lo vendido o los dos.")
        return datos


class CierreSerializer(serializers.Serializer):
    archivo = serializers.IntegerField(required=False, allow_null=True)
    no_abrio = serializers.BooleanField(default=False)
    produjo_lo_aprobado = serializers.BooleanField(required=False, allow_null=True)
    correcciones = CorreccionSerializer(many=True, required=False)
    dia_raro = serializers.ChoiceField(
        choices=MotivoDiaRaro.choices, required=False, allow_null=True, allow_blank=True
    )

    def validate(self, datos):
        if datos["no_abrio"]:
            # RF-033: no se pregunta nada.
            datos.update(archivo=None, produjo_lo_aprobado=None, correcciones=[])
            return datos
        if datos.get("archivo") is None:
            raise serializers.ValidationError({"archivo": [MENSAJE_FALTA_ARCHIVO]})
        if datos.get("produjo_lo_aprobado") is None:
            raise serializers.ValidationError(
                {"produjo_lo_aprobado": ["Responde si produjiste lo que aprobaste."]}
            )
        datos.setdefault("correcciones", [])
        return datos


@dataclass
class Fila:
    local: object
    nombre: str
    producto: Optional[Producto]
    categoria: str
    tipo: str
    orden: tuple
    sugerida: Optional[float] = None
    aprobada: Optional[float] = None
    producido: Optional[float] = None
    vendido: float = 0.0
    vendido_origen: str = FilaCierre.VendidoOrigen.SIN_LINEAS
    producido_corregido: bool = False
    sobro: Optional[float] = None
    estado: Optional[str] = None
    acerto: Optional[str] = None

    @property
    def nuevo(self):
        return self.producto is None


@dataclass
class Borrador:
    produccion: Produccion
    otra_vez: bool
    archivo: Optional[ArchivoVentas]
    datos: dict
    filas: list
    avisos: list
    productos_nuevos: list  # se calcula al armar: al guardar, los nuevos ya tienen su producto


def archivo_del_cierre(empresa, id_archivo, produccion):
    archivo = ArchivoVentas.objects.filter(empresa=empresa, pk=id_archivo, tipo=ArchivoVentas.Tipo.CIERRE).first()
    if archivo is None:
        raise NoExiste()
    if (
        archivo.estado != ArchivoVentas.Estado.REVISADO
        or not archivo.aprobado
        or (archivo.revision or {}).get("fecha") != produccion.fecha.isoformat()
    ):
        raise Conflicto("archivo_no_sirve", MENSAJE_ARCHIVO_NO_SIRVE)
    return archivo


def armar_borrador(empresa, datos) -> Borrador:
    """Lo que deduce la app, sin guardar (RF-035 a RF-037)."""
    produccion, otra_vez = produccion_a_cerrar(empresa)
    unidades = bool(empresa.vende_en_unidades)
    no_abrio = datos["no_abrio"]
    archivo = None if no_abrio else archivo_del_cierre(empresa, datos["archivo"], produccion)
    locales = {local.id: local for local in empresa.locales.all()}
    local_por_nombre = {local.nombre: local for local in locales.values()}
    productos = {p.nombre: p for p in Producto.objects.filter(empresa=empresa)}
    por_id = {p.id: p for p in productos.values()}

    # Las filas: las de la producción y, después, los productos con ventas que no estaban en ella.
    filas = {}
    for f in produccion.filas.select_related("producto", "local"):
        un_dia = f.tipo == TipoFila.UN_DIA
        filas[(f.local_id, f.producto.nombre)] = Fila(
            local=f.local, nombre=f.producto.nombre, producto=f.producto,
            categoria=(f.columnas or {}).get("Categoría") or f.producto.categoria, tipo=f.tipo,
            orden=(f.local_id, 0, f.orden, ""),
            sugerida=f.propuesta if un_dia else None, aprobada=f.aprobada if un_dia else None,
        )
    ventas = {} if archivo is None else {(v["local"], v["producto"]): v["cantidad"] for v in archivo.revision["ventas"]}
    categorias = {} if archivo is None else archivo.revision.get("categorias", {})
    for (nombre_local, nombre), cantidad in ventas.items():
        local = local_por_nombre[nombre_local]
        if (local.id, nombre) not in filas:
            producto = productos.get(nombre)
            filas[(local.id, nombre)] = Fila(
                local=local, nombre=nombre, producto=producto,
                categoria=producto.categoria if producto else categorias.get(nombre, ""),
                tipo=producto.duracion if producto else TipoFila.UN_DIA, orden=(local.id, 1, 0, nombre),
            )

    correcciones = {}
    errores = []
    for i, c in enumerate(datos["correcciones"]):
        if isinstance(c["producto"], int):
            nombre = por_id[c["producto"]].nombre if c["producto"] in por_id else None
        else:
            nombre = c["producto"]  # un producto nuevo, por su nombre
        if c["local"] not in locales or nombre is None or (c["local"], nombre) not in filas:
            errores.append(f"La corrección {i + 1} no es de un local y producto de este día.")
            continue
        correcciones[(c["local"], nombre)] = c
    if errores:
        raise serializers.ValidationError({"correcciones": errores})

    for clave, fila in filas.items():
        if no_abrio:
            fila.producido = 0.0 if fila.producto is not None else None
            fila.vendido, fila.vendido_origen = 0.0, FilaCierre.VendidoOrigen.SIN_LINEAS
            fila.estado = reglas.NO_ABRIO
            continue
        c = correcciones.get(clave, {})
        nombre_local = fila.local.nombre
        if (nombre_local, fila.nombre) in ventas:
            fila.vendido, fila.vendido_origen = ventas[(nombre_local, fila.nombre)], FilaCierre.VendidoOrigen.ARCHIVO
        if c.get("vendido") is not None:
            fila.vendido, fila.vendido_origen = c["vendido"], FilaCierre.VendidoOrigen.CORREGIDO
        # Con «sí», lo producido es lo aprobado; con «no», lo que la persona escribe (RF-035).
        # Lo producido de los de varios días es opcional.
        base = fila.aprobada if fila.tipo == TipoFila.UN_DIA else None
        fila.producido = base
        if c.get("producido") is not None:
            fila.producido = c["producido"]
            fila.producido_corregido = base is None or c["producido"] != base
        fila.estado = reglas.estado(fila.producido, fila.vendido, unidades)
        fila.sobro = reglas.sobro(fila.producido, fila.vendido, unidades)
        if fila.estado in (reglas.SE_AGOTO, reglas.QUEDO_BIEN, reglas.SOBRO):
            fila.acerto = reglas.acerto(
                fila.sugerida, fila.aprobada, fila.vendido, fila.estado == reglas.SE_AGOTO, unidades
            )

    ordenadas = sorted(filas.values(), key=lambda f: f.orden)
    nuevos = sorted({f.nombre for f in ordenadas if f.nuevo})
    return Borrador(produccion, otra_vez, archivo, datos, ordenadas, avisos_de(ordenadas, datos), nuevos)


def avisos_de(filas, datos):
    avisos = []
    if datos["no_abrio"]:
        avisos.append(AVISO_NO_ABRIO)
    else:
        sin_lineas = sum(1 for f in filas if f.vendido_origen == FilaCierre.VendidoOrigen.SIN_LINEAS)
        if sin_lineas:
            avisos.append(AVISO_SIN_LINEAS.format(
                n=sin_lineas, productos=plural(sin_lineas, "producto", "productos"),
                tuvo=plural(sin_lineas, "tuvo", "tuvieron"),
            ))
        revisar_datos = sum(1 for f in filas if f.estado == reglas.REVISAR_DATOS)
        if revisar_datos:
            avisos.append(AVISO_REVISAR.format(
                n=revisar_datos, productos=plural(revisar_datos, "producto", "productos"),
                vendio=plural(revisar_datos, "vendió", "vendieron"),
            ))
    nuevos = len({f.nombre for f in filas if f.nuevo})
    if nuevos:
        avisos.append(AVISO_NUEVOS.format(
            n=nuevos, productos=plural(nuevos, "producto", "productos"),
            nuevo=plural(nuevos, "nuevo", "nuevos"), queda=plural(nuevos, "queda", "quedan"),
            entra=plural(nuevos, "entra", "entran"),
        ))
    if datos.get("dia_raro"):
        avisos.append(AVISO_DIA_RARO)
    avisos.append(AVISO_MOTOR)
    return avisos


def datos_fila(f):
    supuesto = f.vendido_origen == FilaCierre.VendidoOrigen.SIN_LINEAS
    return {
        "producto": {"id": f.producto.id if f.producto else None, "nombre": f.nombre},
        "nuevo": f.nuevo,
        "local": {"id": f.local.id, "nombre": f.local.nombre},
        "categoria": f.categoria or None,
        "tipo": f.tipo,
        "sugerida": f.sugerida,
        "aprobada": f.aprobada,
        "producido": f.producido,
        "producido_corregido": f.producido_corregido,
        "vendido": cifra(f.vendido, "supuesto" if supuesto else "medido"),
        "vendido_origen": f.vendido_origen,
        "sobro": f.sobro,
        "estado": f.estado,
        "acerto": f.acerto,
    }


def respuesta_borrador(b: Borrador):
    return {
        "fecha": b.produccion.fecha.isoformat(),
        "otra_vez": b.otra_vez,
        "no_abrio": b.datos["no_abrio"],
        "productos": [datos_fila(f) for f in b.filas],
        "productos_nuevos": b.productos_nuevos,
        "etiquetas": ETIQUETAS_CIERRE,
        "avisos": b.avisos,
    }


# ---------------------------------------------------------------------------------------------
# Guardar (T049, RF-038 a RF-041)
# ---------------------------------------------------------------------------------------------

def origen_venta(fila, no_abrio):
    if no_abrio:
        return Venta.Origen.NO_ABRIO
    if fila.vendido_origen == FilaCierre.VendidoOrigen.SIN_LINEAS:
        return Venta.Origen.CERO_CIERRE
    return Venta.Origen.CIERRE


def deshacer_cierre(produccion, archivo_nuevo):
    """RF-040: borra el cierre anterior con sus filas, sus líneas y las ventas de ese día."""
    anterior = Cierre.objects.filter(produccion=produccion).select_related("archivo").first()
    if anterior is None:
        return
    Venta.objects.filter(empresa=produccion.empresa, fecha=produccion.fecha).delete()
    if anterior.archivo is not None:
        LineaProblema.objects.filter(archivo=anterior.archivo).delete()
        if anterior.archivo != archivo_nuevo:
            anterior.archivo.estado = ArchivoVentas.Estado.REEMPLAZADO
            anterior.archivo.save(update_fields=["estado"])
    anterior.delete()
    produccion.estado = Produccion.Estado.APROBADA
    produccion.save(update_fields=["estado"])


def guardar(empresa, usuario, datos):
    """Guarda el cierre y lanza la corrida del día siguiente, todo en una transacción."""
    with transaction.atomic():
        b = armar_borrador(empresa, datos)
        produccion, fecha, no_abrio = b.produccion, b.produccion.fecha, datos["no_abrio"]
        deshacer_cierre(produccion, b.archivo)

        # RF-041: los productos nuevos quedan en propuesta, fuera del motor.
        for nombre in b.productos_nuevos:
            fila = next(f for f in b.filas if f.nombre == nombre)
            producto, _ = Producto.objects.get_or_create(
                empresa=empresa, nombre=nombre, defaults={"categoria": fila.categoria or ""}
            )
            for f in b.filas:
                if f.nombre == nombre:
                    f.producto = producto

        # RF-039: las ventas del día entran a la historia, con 0 para los que no tuvieron líneas.
        Venta.objects.bulk_create([
            Venta(
                empresa=empresa, local=f.local, producto=f.producto, fecha=fecha, cantidad=f.vendido,
                origen=origen_venta(f, no_abrio),
                corregida=f.vendido_origen == FilaCierre.VendidoOrigen.CORREGIDO,
            )
            for f in b.filas
        ])
        con_venta = {f.producto.id for f in b.filas if f.vendido > 0}
        Producto.objects.filter(id__in=con_venta, primera_fecha__isnull=True).update(primera_fecha=fecha)

        cierre = Cierre.objects.create(
            produccion=produccion, archivo=b.archivo, no_abrio=no_abrio,
            produjo_lo_aprobado=None if no_abrio else datos["produjo_lo_aprobado"],
            dia_raro=datos.get("dia_raro") or "",
        )
        FilaCierre.objects.bulk_create([
            FilaCierre(
                cierre=cierre, local=f.local, producto=f.producto, tipo=f.tipo, sugerida=f.sugerida,
                aprobada=f.aprobada, producido=f.producido, vendido=f.vendido,
                vendido_origen=f.vendido_origen, producido_corregido=f.producido_corregido,
                sobro=f.sobro, estado=f.estado or "", acerto=f.acerto or "",
            )
            for f in b.filas
        ])
        if b.archivo is not None:
            LineaProblema.objects.bulk_create([
                LineaProblema(
                    archivo=b.archivo, fila=l["fila"], problema=l["problema"], valores=l["valores"],
                    producto=l["producto"], fecha=date.fromisoformat(l["fecha"]) if l["fecha"] else None,
                )
                for l in b.archivo.revision.get("lineas_problema", [])
            ])
        # Los productos de un cierre anterior que ya no tienen ventas se van con él.
        Producto.objects.filter(empresa=empresa, confirmado=False, ventas__isnull=True).delete()

        produccion.estado = Produccion.Estado.CERRADA
        produccion.save(update_fields=["estado"])
        corrida, _ = motor.lanzar(empresa, Corrida.Motivo.CIERRE)
    return cierre, corrida, b


def datos_cierre(cierre):
    return {
        "id": cierre.id,
        "fecha": cierre.produccion.fecha.isoformat(),
        "no_abrio": cierre.no_abrio,
        "produjo_lo_aprobado": cierre.produjo_lo_aprobado,
        "dia_raro": cierre.dia_raro or None,
        "guardado": motor.marca(cierre.guardado),
    }
