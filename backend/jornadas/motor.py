"""El motor de la spec 003 corriendo para una empresa (RF-019 a RF-021, D9, D10, D14).

- `tabla_para_motor`: la historia de la empresa como la tabla larga de la spec 003.
- `lanzar` y `correr`: una corrida en segundo plano, una sola activa por empresa.
- `armar_filas`: la producción del día con las filas del motor, sin cambiarlas.

El motor se importa de `produccion/`; nunca se copia ni se modifica.
"""
import logging
import math
import threading
import uuid
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from django.conf import settings
from django.db import IntegrityError, connections, transaction
from django.db.models import Count, Max, Min, Q
from django.utils import timezone

from jornadas.models import Corrida, FilaProduccion, Produccion, TipoFila
from jornadas.reglas import propuesta
from produccion import generico
from produccion.nucleo import CLAVES_ESCENARIO, ESCENARIOS, razon_critica
from ventas.models import ArchivoVentas, LineaProblema, Producto, Venta

log = logging.getLogger("justo.jornadas")

# Cada proceso del servidor tiene su identificador: una corrida activa con otro quedó a medias
# porque el proceso que la lanzó ya no existe (D10).
PROCESO = uuid.uuid4().hex
VIDA_CORRIDA = timedelta(minutes=10)

PASOS = [
    "Agrupa los productos según cómo se venden",
    "Prueba modelos",
    "Los compara con repetir la semana pasada en las últimas 4 semanas",
    "Calcula las cantidades",
]
MENSAJE_A_MEDIAS = (
    "El aprendizaje quedó a medias (por ejemplo, porque se reinició el servidor). Puedes reintentarlo."
)
MENSAJE_FALLO = "No se pudo aprender de tus ventas. Puedes reintentarlo; si vuelve a fallar, avísanos."
MENSAJE_POCA_HISTORIA = "La historia de ventas tiene menos de {dias} días: no alcanza para sugerir."
TEXTO_VARIOS_DIAS = "Dura varios días; por ahora Justo solo sugiere productos de un día."

COLUMNA_SUGERIDA = "Cantidad sugerida (estimado)"


class FalloMotor(Exception):
    """Un fallo con un mensaje para la persona."""

    def __init__(self, mensaje):
        super().__init__(mensaje)
        self.mensaje = mensaje


class SinProductosMotor(FalloMotor):
    """Ningún producto entra al motor (RF-018, RF-019)."""

    def __init__(self):
        super().__init__(
            "Ningún producto entra al motor: todos duran varios días o ya no se venden."
        )


# ---------------------------------------------------------------------------------------------
# La tabla (T028, RN-015, D9)
# ---------------------------------------------------------------------------------------------

def productos_del_motor(empresa):
    """RF-019: de un día, confirmados y que se siguen vendiendo."""
    return Producto.objects.filter(
        empresa=empresa, duracion=Producto.Duracion.UN_DIA, confirmado=True, se_vende=True
    )


def rango_historia(empresa):
    """Primera y última fecha de la historia de la empresa, con todos sus productos (RN-015)."""
    rango = Venta.objects.filter(empresa=empresa).aggregate(desde=Min("fecha"), hasta=Max("fecha"))
    return rango["desde"], rango["hasta"]


def tabla_para_motor(empresa):
    """La tabla de la spec 003 (`fecha`, `local`, `producto`, `categoria`, `cantidad`) con los
    productos que entran al motor. Devuelve `(tabla, filas_agregadas)`.

    Si esos productos no tienen venta en la primera o en la última fecha de la historia, se agrega
    una fila en 0 en esa fecha a uno de ellos, para que el motor vea el mismo rango que la revisión
    (RN-015, D9). El motor toma la primera venta de un producto como su primer día con venta mayor
    que 0, así que esas filas no cambian la historia de nadie.

    Productos, locales y categorías van como texto. La columna `categoria` va solo si algún
    producto tiene categoría; una vacía queda sin dato y el motor la toma como «sin categoría».
    """
    desde, hasta = rango_historia(empresa)
    ventas = list(
        Venta.objects.filter(empresa=empresa, producto__in=productos_del_motor(empresa))
        .order_by("local__nombre", "producto__nombre", "fecha")
        .values_list("fecha", "local__nombre", "producto__nombre", "producto__categoria", "cantidad")
    )
    if not ventas:
        raise SinProductosMotor()

    fechas_con_venta = {v[0] for v in ventas}
    primera = ventas[0]
    agregadas = [
        (extremo, primera[1], primera[2], primera[3], 0.0)
        for extremo in dict.fromkeys([desde, hasta])
        if extremo not in fechas_con_venta
    ]
    filas = ventas + agregadas

    tabla = pd.DataFrame(
        {
            "fecha": np.array([f[0] for f in filas], dtype="datetime64[ns]"),
            "local": pd.Series([f[1] for f in filas], dtype=object),
            "producto": pd.Series([f[2] for f in filas], dtype=object),
            "categoria": pd.Series([f[3] or None for f in filas], dtype=object),
            "cantidad": np.array([f[4] for f in filas], dtype=float),
        }
    )
    if tabla["categoria"].isna().all():
        tabla = tabla.drop(columns="categoria")
    return tabla, len(agregadas)


# ---------------------------------------------------------------------------------------------
# El resultado como JSON (D9)
# ---------------------------------------------------------------------------------------------

def a_json(valor):
    """Fechas como texto, sin tipos de numpy y sin NaN."""
    if isinstance(valor, dict):
        return {str(clave): a_json(v) for clave, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [a_json(v) for v in valor]
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, np.generic):
        return a_json(valor.item())
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    return valor


def corregir_ceros(resultado, agregadas):
    """Las filas en 0 que agregó `tabla_para_motor` también son combinaciones sin venta en la
    historia: se suman al número del motor y se rehace el texto del supuesto (D9).

    Devuelve `(ceros_asumidos, supuestos)`.
    """
    ceros = resultado.ceros_asumidos + agregadas
    if not agregadas:
        return ceros, list(resultado.supuestos)
    texto = (
        f"{ceros} combinaciones de local, producto y día sin fila se tomaron como venta 0: "
        "sin fila = no se vendió."
    )
    viejo = f"{resultado.ceros_asumidos} combinaciones "
    supuestos, puesto = [], False
    for supuesto in resultado.supuestos:
        if resultado.ceros_asumidos and supuesto.startswith(viejo):
            supuestos.append(texto)
            puesto = True
        else:
            supuestos.append(supuesto)
    if not puesto:
        # Sin filas agregadas el motor no vio ceros, así que no escribió el supuesto: va después
        # del escenario, donde lo pone el motor.
        supuestos.insert(1, texto)
    return ceros, supuestos


def resultado_json(resultado, agregadas):
    ceros, supuestos = corregir_ceros(resultado, agregadas)
    return a_json(
        {
            "franja": resultado.franja,
            "dias_historia": resultado.dias_historia,
            "semanas_faltantes": resultado.semanas_faltantes,
            "manana": resultado.manana,
            "escenario": resultado.escenario,
            "quiebres_corregidos": resultado.quiebres_corregidos,
            "ceros_asumidos": ceros,
            "filas_agregadas": agregadas,
            "supuestos": supuestos,
            "avisos": resultado.avisos,
            "conteo": resultado.conteo,
            "diagnostico": resultado.diagnostico,
            "series": resultado.series,
        }
    )


# ---------------------------------------------------------------------------------------------
# Las filas de la producción (T032, RF-024 a RF-026, D14)
# ---------------------------------------------------------------------------------------------

def descartadas_por_producto(empresa):
    """Líneas no usadas de cada producto y en cuántos días distintos (RF-025), en los archivos
    vigentes de la empresa. Los días cuentan solo las líneas con fecha legible."""
    consulta = (
        LineaProblema.objects.filter(archivo__empresa=empresa)
        .exclude(archivo__estado=ArchivoVentas.Estado.REEMPLAZADO)
        .exclude(producto="")
        .exclude(problema=LineaProblema.Problema.OTRA_FECHA)  # de otro día: no se descartó nada
        .values("producto")
        .annotate(lineas=Count("id"), dias=Count("fecha", distinct=True))
    )
    return {fila["producto"]: (fila["lineas"], fila["dias"]) for fila in consulta}


def armar_filas(produccion, resultado):
    """Crea las filas de la producción (RF-024 a RF-026).

    - **Un día**: una por fila del motor, con sus 9 columnas sin cambiar, su orden dentro del
      local y la propuesta de RN-003.
    - **Varios días**: una por local y producto con ventas, sin cantidad, con lo vendido el mismo
      día de la semana anterior (`medido`).
    """
    empresa = produccion.empresa
    locales = {local.nombre: local for local in empresa.locales.all()}
    productos = {p.nombre: p for p in Producto.objects.filter(empresa=empresa)}
    descartadas = descartadas_por_producto(empresa)
    rc = razon_critica(*ESCENARIOS[CLAVES_ESCENARIO[resultado.escenario]])
    unidades = bool(empresa.vende_en_unidades)

    filas, siguiente = [], {}
    for fila in resultado.filas:
        local, producto = locales[fila["Local"]], productos[fila["Producto"]]
        columnas = {clave: valor for clave, valor in fila.items() if clave != "Local"}
        sugerida = columnas[COLUMNA_SUGERIDA]
        lineas, dias = descartadas.get(producto.nombre, (0, 0))
        orden = siguiente.get(local.id, 0)
        siguiente[local.id] = orden + 1
        filas.append(
            FilaProduccion(
                produccion=produccion,
                local=local,
                producto=producto,
                tipo=TipoFila.UN_DIA,
                columnas=a_json(columnas),
                orden=orden,
                sugerida=sugerida,
                propuesta=propuesta(sugerida, unidades, rc),
                lineas_descartadas=lineas,
                dias_descartados=dias,
            )
        )

    filas += filas_varios_dias(produccion, siguiente, descartadas)
    FilaProduccion.objects.bulk_create(filas)
    return filas


def filas_varios_dias(produccion, siguiente, descartadas):
    """RF-026: los productos de varios días, confirmados y que se siguen vendiendo."""
    empresa = produccion.empresa
    varios = Producto.objects.filter(
        empresa=empresa, duracion=Producto.Duracion.VARIOS_DIAS, confirmado=True, se_vende=True
    )
    pares = (
        Venta.objects.filter(empresa=empresa, producto__in=varios)
        .values_list("local_id", "producto_id")
        .order_by()  # sin el orden por fecha de Venta, que entraría en el DISTINCT
        .distinct()
    )
    hace_una_semana = produccion.fecha - timedelta(days=7)
    vendido = {
        (local_id, producto_id): cantidad
        for local_id, producto_id, cantidad in Venta.objects.filter(
            empresa=empresa, producto__in=varios, fecha=hace_una_semana
        ).values_list("local_id", "producto_id", "cantidad")
    }
    desde, _ = rango_historia(empresa)
    con_historia = desde is not None and hace_una_semana >= desde
    productos = {p.id: p for p in varios}
    filas = []
    for local_id, producto_id in sorted(pares, key=lambda par: (par[0], productos[par[1]].nombre)):
        producto = productos[producto_id]
        # Sin fila ese día, dentro de la historia, la venta fue 0 (RN-007).
        semana_pasada = vendido.get((local_id, producto_id), 0.0 if con_historia else None)
        lineas, dias = descartadas.get(producto.nombre, (0, 0))
        orden = siguiente.get(local_id, 0)
        siguiente[local_id] = orden + 1
        filas.append(
            FilaProduccion(
                produccion=produccion,
                local_id=local_id,
                producto=producto,
                tipo=TipoFila.VARIOS_DIAS,
                columnas=None,
                orden=orden,
                vendido_semana_pasada=semana_pasada,
                lineas_descartadas=lineas,
                dias_descartados=dias,
            )
        )
    return filas


def guardar_produccion(empresa, corrida, resultado):
    """Crea o reemplaza la producción de la fecha sugerida mientras ninguna fila esté aprobada
    (RF-040, D14). Devuelve la producción, o `None` si no se pudo reemplazar."""
    produccion, creada = Produccion.objects.get_or_create(
        empresa=empresa, fecha=resultado.manana, defaults={"corrida": corrida}
    )
    if not creada:
        if produccion.filas.filter(aprobada__isnull=False).exists():
            log.warning(
                "La producción del %s ya tiene filas aprobadas: la corrida %s no la reemplaza.",
                produccion.fecha, corrida.id,
            )
            return None
        produccion.filas.all().delete()
        produccion.corrida = corrida
        produccion.estado = Produccion.Estado.PENDIENTE
        produccion.save(update_fields=["corrida", "estado"])
    armar_filas(produccion, resultado)
    return produccion


# ---------------------------------------------------------------------------------------------
# Lanzar y correr (T031, RF-020, RF-021, D10)
# ---------------------------------------------------------------------------------------------

def marcar_a_medias(empresa, ahora=None) -> int:
    """Una corrida activa de otro proceso del servidor, o con más de 10 minutos, quedó a medias y
    pasa a `fallo` (D10). Devuelve cuántas marcó."""
    ahora = ahora or timezone.now()
    marcadas = (
        Corrida.objects.filter(empresa=empresa, estado__in=Corrida.ACTIVAS)
        .filter(~Q(proceso=PROCESO) | Q(creada__lt=ahora - VIDA_CORRIDA))
        .update(estado=Corrida.Estado.FALLO, error=MENSAJE_A_MEDIAS, terminada=ahora)
    )
    if marcadas:
        log.warning("Corridas a medias marcadas como fallo (empresa %s): %s.", empresa.id, marcadas)
    return marcadas


def corrida_activa(empresa):
    return Corrida.objects.filter(empresa=empresa, estado__in=Corrida.ACTIVAS).first()


def lanzar(empresa, motivo):
    """Crea una corrida en cola y la inicia cuando se confirma la transacción.

    Si ya hay una activa, la restricción de la base lo impide y se devuelve esa (RF-021).
    Devuelve `(corrida, nueva)`.
    """
    marcar_a_medias(empresa)
    try:
        with transaction.atomic():
            corrida = Corrida.objects.create(empresa=empresa, motivo=motivo, proceso=PROCESO)
    except IntegrityError:
        activa = corrida_activa(empresa)
        if activa is None:  # terminó justo entre el choque y la consulta
            raise
        return activa, False
    transaction.on_commit(lambda: iniciar(corrida.id))
    return corrida, True


def iniciar(corrida_id):
    if getattr(settings, "JUSTO_MOTOR_EN_HILO", True):
        hilo = threading.Thread(
            target=correr_en_hilo, args=(corrida_id,), name=f"motor-{corrida_id}", daemon=True
        )
        hilo.start()
    else:
        correr(corrida_id)


def correr_en_hilo(corrida_id):
    try:
        correr(corrida_id)
    finally:
        connections.close_all()  # las conexiones de este hilo no las cierra nadie más


def correr(corrida_id):
    """`en_cola` → `aprendiendo` → `listo` o `fallo`.

    Si la empresa se borró mientras el motor corría, la corrida ya no existe y no se guarda nada
    (RF-046).
    """
    ahora = timezone.now()
    tomada = Corrida.objects.filter(pk=corrida_id, estado=Corrida.Estado.EN_COLA).update(
        estado=Corrida.Estado.APRENDIENDO, iniciada=ahora
    )
    if not tomada:
        return
    corrida = Corrida.objects.select_related("empresa").filter(pk=corrida_id).first()
    if corrida is None:  # la cuenta se borró recién
        return
    empresa = corrida.empresa
    try:
        tabla, agregadas = tabla_para_motor(empresa)
        resultado = generico.sugerir(tabla, empresa.escenario)
        if not resultado.filas:
            raise FalloMotor(MENSAJE_POCA_HISTORIA.format(dias=generico.DIAS_MINIMOS))
        datos = resultado_json(resultado, agregadas)
        with transaction.atomic():
            if not Corrida.objects.filter(pk=corrida_id, estado=Corrida.Estado.APRENDIENDO).exists():
                log.warning("La corrida %s ya no está aprendiendo: no se guarda.", corrida_id)
                return
            guardar_produccion(empresa, corrida, resultado)
            Corrida.objects.filter(pk=corrida_id).update(
                estado=Corrida.Estado.LISTO, resultado=datos, terminada=timezone.now()
            )
    except Exception as error:
        log.exception("La corrida %s falló.", corrida_id)
        mensaje = error.mensaje if isinstance(error, FalloMotor) else MENSAJE_FALLO
        Corrida.objects.filter(pk=corrida_id, estado=Corrida.Estado.APRENDIENDO).update(
            estado=Corrida.Estado.FALLO, error=mensaje, terminada=timezone.now()
        )


# ---------------------------------------------------------------------------------------------
# Lo que devuelve la API
# ---------------------------------------------------------------------------------------------

def marca(momento):
    return timezone.localtime(momento).isoformat() if momento else None


def datos_corrida(corrida):
    if corrida is None:
        return None
    return {
        "id": corrida.id,
        "estado": corrida.estado,
        "motivo": corrida.motivo,
        "creada": marca(corrida.creada),
        "iniciada": marca(corrida.iniciada),
        "terminada": marca(corrida.terminada),
        "error": corrida.error or None,
        "pasos": PASOS,
    }
