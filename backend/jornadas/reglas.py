"""Reglas de la producción y del cierre, sin Django (D12, D13).

Se redondea con `Decimal` y `ROUND_HALF_UP`: `round` de Python lleva la mitad al par
(`round(0.25, 1)` da 0.2) y la spec pide la mitad hacia arriba (RN-008).
"""
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Optional

UN_DECIMAL = Decimal("0.1")
UNIDAD = Decimal("1")


def a_decimal(x: float) -> Decimal:
    """El número como se escribe (`repr`), no su valor binario: 0.15 es 0.15, no 0.1499…"""
    return Decimal(repr(float(x)))


def con_un_decimal(x: float) -> Decimal:
    return a_decimal(x).quantize(UN_DECIMAL, rounding=ROUND_HALF_UP)


def propuesta(sugerida: Optional[float], unidades: bool, razon_critica: float) -> Optional[float]:
    """La cantidad propuesta para aprobar (RN-003, D12).

    Parte de la sugerida tal como se muestra, con 1 decimal. Si la empresa vende en unidades, se
    lleva a la unidad según la razón crítica del escenario: mayor que 0,5 (cuesta más que falte)
    hacia arriba, menor que 0,5 (cuesta más que sobre) hacia abajo, y 0,5 al más cercano con la
    mitad hacia arriba. Si no vende en unidades, queda con 1 decimal. Sin sugerida no hay
    propuesta.
    """
    if sugerida is None:
        return None
    valor = con_un_decimal(sugerida)
    if not unidades:
        return float(valor)
    if razon_critica > 0.5:
        modo = ROUND_CEILING
    elif razon_critica < 0.5:
        modo = ROUND_FLOOR
    else:
        modo = ROUND_HALF_UP
    return float(valor.quantize(UNIDAD, rounding=modo))


def redondear(x: Optional[float], unidades: bool) -> Optional[float]:
    """RN-008: a la unidad si la empresa vende en unidades, a 1 decimal si no; la mitad hacia
    arriba."""
    if x is None:
        return None
    paso = UNIDAD if unidades else UN_DECIMAL
    return float(a_decimal(x).quantize(paso, rounding=ROUND_HALF_UP))
