"""Exporta la tabla según contracts/tabla-csv.md: UTF-8 con BOM, separador «;» y coma decimal."""
import csv
from datetime import date, datetime, timedelta
from pathlib import Path

from .nucleo import CLAVES_ESCENARIO
from .tabla import COLUMNAS

MODELO_ENTRENADO_HASTA = date(2024, 6, 25)     # último día de train (research D4)


def armar_encabezado(tienda: int, dia: date, clave_escenario: str, generada: datetime) -> list:
    """Las 9 filas del encabezado (RF-004), en orden."""
    return [
        ('Tienda', tienda),
        ('Día a producir', dia.isoformat()),
        ('Ventas usadas hasta', (dia - timedelta(days=1)).isoformat()),
        ('Modelo entrenado con datos hasta', MODELO_ENTRENADO_HASTA.isoformat()),
        ('Supuesto', 'El feriado, la promoción y el descuento del día se conocen de antemano.'),
        ('Escenario de costos (supuesto)', CLAVES_ESCENARIO[clave_escenario]),
        ('Generada el', generada.strftime('%Y-%m-%d %H:%M')),
        ('Unidades', 'escala de los datos de origen, no unidades enteras'),
        ('Cómo decidir', 'escriba «ok» para aprobar o un número para producir otra cantidad'),
    ]


def celda(valor) -> str:
    if valor is None:
        return ''
    if isinstance(valor, float):
        return f'{valor:.1f}'.replace('.', ',')
    return str(valor)


def exportar(filas: list, encabezado: list, carpeta: Path, tienda: int, dia: date) -> Path:
    """Escribe tabla_<tienda>_<AAAA-MM-DD>.csv y devuelve su ruta."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f'tabla_{tienda}_{dia.isoformat()}.csv'
    with open(ruta, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        for clave, valor in encabezado:
            w.writerow([clave, celda(valor)])
        w.writerow([])
        w.writerow(COLUMNAS)
        for fila in filas:
            w.writerow([celda(fila[c]) for c in COLUMNAS])
    return ruta
