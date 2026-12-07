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


# ---------------------------------------------------------------------------------------------
# El cierre (RN-008 a RN-010, D13)
# ---------------------------------------------------------------------------------------------

REVISAR_DATOS = "revisar_datos"
NO_SE_PRODUJO = "no_se_produjo"
SE_AGOTO = "se_agoto"
QUEDO_BIEN = "quedo_bien"
SOBRO = "sobro"
NO_ABRIO = "no_abrio"

SUGERENCIA = "sugerencia"
CAMBIO = "cambio"
LAS_DOS_IGUAL = "las_dos_igual"
NO_SE_SABE = "no_se_sabe"

# RN-009: «quedó bien» si sobró como máximo el 10 % de lo producido (supuesto).
UMBRAL_QUEDO_BIEN = Decimal("0.10")


def comparable(x: float, unidades: bool) -> Decimal:
    """El número como se compara (RN-008): redondeado como la cantidad aprobada."""
    paso = UNIDAD if unidades else UN_DECIMAL
    return a_decimal(x).quantize(paso, rounding=ROUND_HALF_UP)


def estado(producido: Optional[float], vendido: float, unidades: bool) -> Optional[str]:
    """RN-009, en su orden; vale el primero que se cumple. Sin lo producido no hay estado."""
    if producido is None:
        return None
    p, v = comparable(producido, unidades), comparable(vendido, unidades)
    if v > p:
        return REVISAR_DATOS
    if p == 0:
        return NO_SE_PRODUJO
    if v == p:
        return SE_AGOTO
    if p - v <= UMBRAL_QUEDO_BIEN * p:
        return QUEDO_BIEN
    return SOBRO


def sobro(producido: Optional[float], vendido: float, unidades: bool) -> Optional[float]:
    """Lo producido menos lo vendido, con la precisión de RN-008; vacío si no se sabe lo
    producido o si se vendió más (eso es «revisar datos»)."""
    if producido is None:
        return None
    resto = comparable(producido, unidades) - comparable(vendido, unidades)
    return None if resto < 0 else float(resto)


def acerto(sugerida: Optional[float], aprobada: Optional[float], vendido: float, agotado: bool,
           unidades: bool) -> Optional[str]:
    """RN-010: quién acertó, solo donde hay propuesta y lo aprobado es distinto de ella.

    `sugerida` es la cantidad propuesta para aprobar. Quien llama no lo pide en «revisar datos»,
    «no se produjo» ni en un día en que el local no abrió.
    """
    if sugerida is None or aprobada is None:
        return None
    s, a, v = (comparable(x, unidades) for x in (sugerida, aprobada, vendido))
    if s == a:
        return None
    if not agotado:
        lejos_s, lejos_a = abs(s - v), abs(a - v)
        if lejos_s == lejos_a:
            return LAS_DOS_IGUAL
        return SUGERENCIA if lejos_s < lejos_a else CAMBIO
    # Agotado: solo se sabe que se habría vendido al menos lo vendido.
    if s <= v and a <= v:
        return CAMBIO if a > s else SUGERENCIA
    return NO_SE_SABE
