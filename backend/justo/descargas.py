"""Descargas CSV con la codificación de `produccion/exportar.py` (D15).

UTF-8 con BOM, separador «;» y coma decimal: se abren bien en una planilla configurada para Chile.
`exportar.celda` pone coma decimal solo a los `float`.
"""
import csv
import io

from django.http import HttpResponse

from produccion.exportar import celda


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
