"""Descargas CSV con la codificación de `produccion/exportar.py` (D15).

UTF-8 con BOM, separador «;» y coma decimal: se abren bien en una planilla configurada para Chile.
`exportar.celda` pone coma decimal solo a los `float`, con 1 decimal; para devolver un número sin
redondear está `numero_exacto`.
"""
import csv
import io
from decimal import Decimal

from django.http import HttpResponse

from produccion.exportar import celda


def numero_exacto(valor: float) -> str:
    """El número con todos sus decimales y coma decimal, sin notación exponencial: «1,3599999999999999»
    vuelve a leerse como el mismo `float` (RF-011, principio IV)."""
    return format(Decimal(repr(valor)), "f").replace(".", ",")


def respuesta_csv(nombre_archivo: str, encabezado: list, filas) -> HttpResponse:
    salida = io.StringIO(newline="")
    escritor = csv.writer(salida, delimiter=";")
    escritor.writerow(encabezado)
    for fila in filas:
        escritor.writerow([celda(valor) for valor in fila])
    respuesta = HttpResponse(
        salida.getvalue().encode("utf-8-sig"), content_type="text/csv; charset=utf-8"
    )
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
    return respuesta
