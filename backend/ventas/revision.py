"""Revisión de un archivo de ventas: problemas por línea, suma, resumen y veredicto (D7).

Módulo puro: no importa Django. Lo usan el archivo de historia (RF-012 a RF-015, RN-006) y el del
cierre (RF-034), que cambia solo los umbrales y agrega «línea de otra fecha».

Orden (D7):
1. repetidas: idénticas en todas las columnas del archivo original (RF-012);
2. problemas de cada línea (RF-013), en el orden de la spec; una línea cuenta en su primer
   problema;
3. suma por día, local y producto;
4. resumen y veredicto.
"""
import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from ventas.columnas import OBLIGATORIOS, completa
from ventas.lectura import Tabla, a_texto, leer_cantidad, leer_fecha

DIAS_MINIMOS = 14
DIAS_MOTOR = 90

HISTORIA = "historia"
CIERRE = "cierre"

APROBADO = "aprobado"
CON_OBSERVACIONES = "aprobado_con_observaciones"
RECHAZADO = "rechazado"

NO_SE_USAN = "Estas líneas no se usan."

# Problemas por línea en el orden de RF-013 (y «otra fecha» del cierre, RF-034).
PROBLEMAS = {
    "fecha_ilegible": (
        "Fecha que no se lee",
        f"{NO_SE_USAN} Escribe la fecha como día-mes-año con el año completo (por ejemplo, 25-06-2024).",
    ),
    "otra_fecha": (
        "Línea de otra fecha",
        f"{NO_SE_USAN} No son del día que se cierra.",
    ),
    "fecha_futura": (
        "Fecha posterior a hoy",
        f"{NO_SE_USAN} Tienen una fecha que todavía no llega.",
    ),
    "producto_vacio": ("Producto vacío", f"{NO_SE_USAN} No dicen qué producto se vendió."),
    "local_vacio": ("Local vacío", f"{NO_SE_USAN} No dicen en qué local se vendió."),
    "cantidad_no_numero": (
        "Cantidad que no es un número",
        f"{NO_SE_USAN} Revisa que la cantidad sea un número; en un archivo separado por «;» se "
        "escribe con coma decimal (1.500,5).",
    ),
    "cantidad_negativa": (
        "Cantidad negativa",
        f"{NO_SE_USAN} Revísalas en tu caja (por ejemplo, devoluciones).",
    ),
    "local_no_coincide": (
        "Local que no coincide",
        f"{NO_SE_USAN} El local no es ninguno de los de tu empresa.",
    ),
    "repetida": (
        "Línea repetida",
        f"{NO_SE_USAN} Son idénticas a otra línea en todas las columnas y se usó la primera. Si eran "
        "ventas distintas, el archivo necesita el número de boleta o la hora.",
    ),
}

NOMBRE_DATO = {
    "fecha": "la fecha",
    "producto": "el producto",
    "cantidad": "la cantidad",
    "local": "el local",
    "categoria": "la categoría",
}


def normalizar_local(nombre: str) -> str:
    return (nombre or "").strip().lower()


def semanas_faltantes(dias: int) -> int:
    """Semanas que faltan para 90 días, hacia arriba, como en la spec 003."""
    return max(0, math.ceil((DIAS_MOTOR - dias) / 7))


@dataclass
class Linea:
    """Una línea del archivo leída con la asignación."""

    fila: int
    valores: dict                     # {dato: texto como venía}, solo los datos asignados
    fecha_original: str
    fecha: Optional[date]
    producto: str
    cantidad: Optional[float]
    local: Optional[str]              # el nombre del local de la empresa, si coincide
    categoria: str
    problema: Optional[str] = None


@dataclass
class Revision:
    veredicto: str
    motivos: list
    observaciones: list
    problemas: list                   # [{codigo, titulo, lineas, ejemplo, explicacion}]
    resumen: Optional[dict]
    ventas: list = field(default_factory=list)       # [{fecha, local, producto, cantidad}], sumadas
    lineas_problema: list = field(default_factory=list)
    productos: dict = field(default_factory=dict)    # nombre → {categoria, primera_fecha}
    otras_fechas: list = field(default_factory=list)  # cierre: fechas que no son la del día
    lineas_del_dia: int = 0                           # cierre

    @property
    def aprobado(self) -> bool:
        return self.veredicto in (APROBADO, CON_OBSERVACIONES)

    @property
    def todas_enteras(self) -> bool:
        """RN-003: las ventas ya sumadas por día son todas números enteros."""
        return bool(self.ventas) and all(float(v["cantidad"]).is_integer() for v in self.ventas)


def motivo(codigo, texto):
    return {"codigo": codigo, "texto": texto}


def revision_rechazada(motivos, resumen=None, problemas=None):
    return Revision(RECHAZADO, motivos, [], problemas or [], resumen)


def problemas_de_locales(asignacion, tabla_locales, locales_empresa):
    """RN-006. Devuelve (motivo de rechazo o None, función que da el local de la empresa)."""
    columna = asignacion.get("local")
    if len(locales_empresa) == 1:
        unico = locales_empresa[0]
        if columna is None:
            return None, lambda valor: unico
        distintos = {normalizar_local(v) for v in tabla_locales if normalizar_local(v)}
        if len(distintos) > 1:
            return (
                motivo(
                    "varios_locales",
                    f"El archivo trae {len(distintos)} locales y tu empresa tiene uno. Agrega los "
                    "locales a tu empresa o sube un archivo por local.",
                ),
                None,
            )
        return None, lambda valor: unico if normalizar_local(valor) else None
    if columna is None:
        return (
            motivo(
                "falta_columna_local",
                "Tu empresa tiene varios locales: el archivo tiene que traer la columna de local.",
            ),
            None,
        )
    por_nombre = {normalizar_local(nombre): nombre for nombre in locales_empresa}
    return None, lambda valor: por_nombre.get(normalizar_local(valor))


def leer_lineas(tabla: Tabla, asignacion: dict, locales_empresa: list, hoy: date,
                modo: str = HISTORIA, fecha_cierre: Optional[date] = None):
    """Lee cada línea con la asignación y le pone su primer problema (pasos 1 y 2 de D7).

    Devuelve (líneas, motivo de rechazo por locales o None).
    """
    asignacion = completa(asignacion)
    indice = {columna: i for i, columna in enumerate(tabla.columnas)}
    pos = {dato: indice.get(columna) for dato, columna in asignacion.items() if columna is not None}

    def valor(fila, dato):
        i = pos.get(dato)
        return fila[i] if i is not None else None

    rechazo_local, local_de = problemas_de_locales(
        asignacion, [a_texto(valor(f, "local")) for f in tabla.filas], locales_empresa
    )

    lineas, vistas = [], set()
    for fila, numero in zip(tabla.filas, tabla.numeros):
        crudos = {dato: valor(fila, dato) for dato in pos}
        fecha_cruda = crudos.get("fecha")
        local_texto = a_texto(crudos.get("local"))
        linea = Linea(
            fila=numero,
            valores={dato: a_texto(v) for dato, v in crudos.items()},
            fecha_original=a_texto(fecha_cruda),
            fecha=leer_fecha(fecha_cruda) if "fecha" in pos else None,
            producto=a_texto(crudos.get("producto")),
            cantidad=leer_cantidad(crudos.get("cantidad"), tabla.separador) if "cantidad" in pos else None,
            local=local_de(local_texto) if local_de else None,
            categoria=a_texto(crudos.get("categoria")),
        )
        clave = tuple(a_texto(c) for c in fila)
        if clave in vistas:
            linea.problema = "repetida"
        else:
            vistas.add(clave)
            linea.problema = primer_problema(linea, pos, local_texto, hoy, modo, fecha_cierre)
        lineas.append(linea)
    return lineas, rechazo_local


def primer_problema(linea, pos, local_texto, hoy, modo, fecha_cierre):
    if "fecha" in pos and linea.fecha is None:
        return "fecha_ilegible"
    if modo == CIERRE and linea.fecha is not None and linea.fecha != fecha_cierre:
        return "otra_fecha"
    if linea.fecha is not None and linea.fecha > hoy:
        return "fecha_futura"
    if "producto" in pos and not linea.producto:
        return "producto_vacio"
    if "local" in pos and not local_texto:
        return "local_vacio"
    if "cantidad" in pos and linea.cantidad is None:
        return "cantidad_no_numero"
    if linea.cantidad is not None and linea.cantidad < 0:
        return "cantidad_negativa"
    if "local" in pos and linea.local is None:
        return "local_no_coincide"
    return None


def resumir_problemas(lineas):
    """Un resumen por problema, en el orden de RF-013, con su conteo y el ejemplo de la primera."""
    por_codigo = {}
    for linea in lineas:
        if linea.problema:
            por_codigo.setdefault(linea.problema, []).append(linea)
    resumen = []
    for codigo, (titulo, explicacion) in PROBLEMAS.items():
        if codigo in por_codigo:
            primera = por_codigo[codigo][0]
            resumen.append(
                {
                    "codigo": codigo,
                    "titulo": titulo,
                    "lineas": len(por_codigo[codigo]),
                    "ejemplo": {"fila": primera.fila, "valores": primera.valores},
                    "explicacion": explicacion,
                }
            )
    return resumen


def sumar(validas):
    """Suma por día, local y producto (RF-012). Devuelve (ventas, productos)."""
    sumas = {}
    for linea in validas:
        clave = (linea.fecha, linea.local, linea.producto)
        sumas[clave] = sumas.get(clave, 0.0) + linea.cantidad
    ventas = [
        {"fecha": fecha, "local": local, "producto": producto, "cantidad": cantidad}
        for (fecha, local, producto), cantidad in sorted(sumas.items(), key=lambda x: (x[0][0], x[0][1], x[0][2]))
    ]
    # La categoría de cada producto es la de su primera línea: la más antigua, y entre las del
    # mismo día, la que va primero en el archivo (como la spec 003).
    productos = {}
    for linea in sorted(validas, key=lambda l: (l.fecha, l.fila)):
        productos.setdefault(linea.producto, {"categoria": linea.categoria, "primera_fecha": None})
    for venta in ventas:
        if venta["cantidad"] > 0:
            actual = productos[venta["producto"]]["primera_fecha"]
            if actual is None or venta["fecha"] < actual:
                productos[venta["producto"]]["primera_fecha"] = venta["fecha"]
    return ventas, productos


def lineas_problema(lineas):
    return [
        {"fila": l.fila, "problema": l.problema, "valores": l.valores, "producto": l.producto, "fecha": l.fecha}
        for l in lineas
        if l.problema
    ]


def revisar(tabla: Tabla, asignacion: dict, locales_empresa: list, hoy: date,
            modo: str = HISTORIA, fecha_cierre: Optional[date] = None) -> Revision:
    """Revisa el archivo y da el veredicto (RF-012 a RF-015, RN-006; RF-034 en el cierre)."""
    asignacion = completa(asignacion)
    faltan = [dato for dato in OBLIGATORIOS if asignacion.get(dato) is None]
    if faltan:
        nombres = " y ".join(", ".join(NOMBRE_DATO[d] for d in faltan).rsplit(", ", 1))
        return revision_rechazada(
            [motivo("faltan_columnas", f"Falta indicar qué columna es {nombres}: sin eso no se puede usar el archivo.")]
        )

    lineas, rechazo_local = leer_lineas(tabla, asignacion, locales_empresa, hoy, modo, fecha_cierre)
    if rechazo_local:
        return revision_rechazada([rechazo_local])

    validas = [l for l in lineas if l.problema is None]
    problemas = resumir_problemas(lineas)
    con_problema = lineas_problema(lineas)

    if modo == CIERRE:
        return revisar_cierre(lineas, validas, problemas, con_problema, fecha_cierre)

    if asignacion.get("local") and len(locales_empresa) > 1:
        intentaron = [l for l in lineas if l.problema in (None, "local_no_coincide")]
        if intentaron and all(l.problema == "local_no_coincide" for l in intentaron):
            return revision_rechazada(
                [
                    motivo(
                        "locales_no_calzan",
                        "Ningún local del archivo coincide con los de tu empresa ("
                        + ", ".join(locales_empresa)
                        + "). Revisa los nombres de los locales.",
                    )
                ],
                problemas=problemas,
            )

    if not validas:
        return revision_rechazada(
            [motivo("sin_lineas_validas", "Ninguna línea del archivo se pudo usar; abajo está el detalle.")],
            problemas=problemas,
        )

    ventas, productos = sumar(validas)
    fechas_usadas = {l.fecha for l in validas}
    desde, hasta = min(fechas_usadas), max(fechas_usadas)
    dias = (hasta - desde).days + 1
    dias_sin_venta = dias - len(fechas_usadas)
    resumen = {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "dias": dias,
        "semanas": dias // 7,
        "productos": len(productos),
        "locales": len({l.local for l in validas}),
        "dias_sin_venta": dias_sin_venta,
        "lineas": len(lineas),
        "lineas_usadas": len(validas),
        "lineas_sumadas": len(validas) - len(ventas),
        "etiqueta": "medido",
    }

    rechazos = []
    if dias < DIAS_MINIMOS:
        rechazos.append(
            motivo(
                "menos_de_14_dias",
                f"El archivo tiene {dias} días de ventas: se necesitan al menos {DIAS_MINIMOS} para "
                f"empezar. Con {DIAS_MOTOR} días se usa el motor completo.",
            )
        )
    if dias_sin_venta * 2 > dias:
        rechazos.append(
            motivo(
                "dias_sin_venta",
                f"{dias_sin_venta} de los {dias} días no tienen ninguna venta. Parece que las ventas "
                "vienen sumadas por semana o por mes: Justo necesita una línea por día.",
            )
        )
    if rechazos:
        return revision_rechazada(rechazos, resumen, problemas)

    motivos, observaciones = [], []
    if con_problema:
        motivos.append(
            motivo(
                "lineas_sin_usar",
                f"{len(con_problema)} líneas tienen problemas y no se usan; abajo está el detalle.",
            )
        )
    if dias < DIAS_MOTOR:
        faltan_semanas = semanas_faltantes(dias)
        motivos.append(
            motivo(
                "menos_de_90_dias",
                f"El archivo tiene {dias} días: se sugerirá lo mismo que la semana pasada hasta llegar "
                f"a {DIAS_MOTOR} días (faltan {faltan_semanas} semanas).",
            )
        )
    if dias_sin_venta:
        observaciones.append(
            {
                "codigo": "dias_sin_venta",
                "texto": f"{dias_sin_venta} días no tienen ninguna línea: se toman como venta 0.",
                "dias": dias_sin_venta,
                "etiqueta": "supuesto",
            }
        )
    veredicto = CON_OBSERVACIONES if (motivos or observaciones) else APROBADO
    return Revision(
        veredicto, motivos, observaciones, problemas, resumen,
        ventas=ventas, lineas_problema=con_problema, productos=productos,
    )


def revisar_cierre(lineas, validas, problemas, con_problema, fecha_cierre) -> Revision:
    """RF-034: sin los umbrales de días; las líneas de otras fechas se informan y no se usan.

    `lineas_del_dia` cuenta todas las líneas con la fecha del día, también las que tienen otro
    problema: si es 0, el archivo no es de ese día y el cierre se rechaza.
    """
    otras = sorted({l.fecha for l in lineas if l.problema == "otra_fecha"})
    del_dia = sum(1 for l in lineas if l.fecha == fecha_cierre and l.problema != "repetida")
    ventas, productos = sumar(validas)
    resumen = {
        "lineas": len(lineas),
        "lineas_usadas": len(validas),
        "lineas_sumadas": len(validas) - len(ventas),
        "productos": len(productos),
        "etiqueta": "medido",
    }
    veredicto = APROBADO if not con_problema else CON_OBSERVACIONES
    if not validas:
        veredicto = RECHAZADO
    return Revision(
        veredicto, [], [], problemas, resumen,
        ventas=ventas, lineas_problema=con_problema, productos=productos,
        otras_fechas=otras, lineas_del_dia=del_dia,
    )


def vista_previa(tabla: Tabla, asignacion: dict, locales_empresa: list, hoy: date, n: int = 10) -> list:
    """Las primeras `n` líneas leídas con la asignación, con la fecha como la entendió la app
    y el problema que tendrían (RF-009).
    """
    lineas, rechazo_local = leer_lineas(tabla, asignacion, locales_empresa, hoy)
    filas = []
    for linea in lineas[:n]:
        filas.append(
            {
                "fila": linea.fila,
                "fecha_original": linea.fecha_original,
                "fecha": linea.fecha.isoformat() if linea.fecha else None,
                "producto": linea.producto or None,
                "cantidad": linea.cantidad,
                "local": linea.valores.get("local") or None,
                "categoria": linea.categoria or None,
                "problema": linea.problema,
            }
        )
    return filas
