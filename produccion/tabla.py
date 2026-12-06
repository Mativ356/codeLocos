"""Tabla diaria de aprobación (spec 002): reglas RN-002 a RN-011 sobre el resultado del motor."""
from dataclasses import dataclass
from datetime import date
from typing import Optional

import numpy as np

from .cliente_a import Corrida, cantidades
from .nucleo import CLAVES_ESCENARIO, ESCENARIOS, HISTORIA_MIN, razon_critica

PRIMER_DIA = date(2024, 6, 26)     # primer día de la prueba final (research D4)
DIAS_PRUEBA = 7
LIMITE = 160                       # largo máximo de la explicación (RN-006)

COLUMNAS = ['Producto', 'Categoría', 'Por encargo', 'Problema de datos', 'Origen de la sugerencia',
            'Cantidad sugerida (estimado)', 'Lo que haría el dueño (medido)', 'Explicación', 'Decisión']

TEXTO_DUENO = 'El sistema no mejora lo suficiente en este producto; se sugiere lo mismo que la semana pasada.'
TEXTO_ENCARGO = 'Ventas muy irregulares: producir solo lo encargado.'
TEXTO_HISTORIA = 'Menos de ocho semanas de ventas: se sugiere lo mismo que la semana pasada.'
AVISO_SIN_DUENO = ' Sin venta hace una semana.'
AVISO_QUIEBRE = ' Hace una semana se agotó.'


@dataclass
class ResultadoSerie:
    """Lo que la tabla necesita del motor para una serie y un día (data-model.md)."""
    producto: int
    categoria: int
    eleccion: str
    pronostico: float
    cantidad_motor: float
    venta_dueno: Optional[float]
    quiebre_ref: bool
    dias_historia: int
    por_encargo: bool = False
    problemas: int = 0


def indice_dia(dia: date) -> int:
    j = (dia - PRIMER_DIA).days
    if not 0 <= j < DIAS_PRUEBA:
        raise ValueError(f'El día {dia} no es uno de los 7 días de la prueba final (2024-06-26 a 2024-07-02).')
    return j


def extraer(corrida: Corrida, tienda: int, dia: date, clave_escenario: str) -> list:
    """Campos del motor para cada serie de la tienda en el día pedido."""
    j = indice_dia(dia)
    t = corrida.D_TRAIN + j                                   # columna del día d en las matrices
    filas = np.flatnonzero(corrida.series['store_id'].to_numpy() == tienda)
    q = cantidades(corrida, clave_escenario)
    dias_historia = np.isfinite(corrida.venta[:, :t]).sum(1)
    problemas = corrida.problema_descuento[:, :t].sum(1)          # días antes de d (celda 13)
    resultados = []
    for i in filas:
        dueno = corrida.pron_final['dueno'][i, j]
        resultados.append(ResultadoSerie(
            producto=int(corrida.series.loc[i, 'product_id']),
            categoria=int(corrida.series.loc[i, 'first_category_id']),
            eleccion=str(corrida.eleccion_final[i]),
            pronostico=float(corrida.F_final[i, j]),
            cantidad_motor=float(q[i, j]),
            venta_dueno=None if np.isnan(dueno) else float(dueno),
            quiebre_ref=bool(~corrida.ok[i, t - 7]),
            dias_historia=int(dias_historia[i]),
            por_encargo=bool(corrida.encargo_final[i]),
            problemas=int(problemas[i]),
        ))
    return resultados


def cifra(x: float) -> str:
    return f'{x:.1f}'.replace('.', ',')


def redondear(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(max(0.0, x), 1)


def agregar_avisos(texto: str, sin_dueno: bool, problema: bool, quiebre: bool) -> str:
    """Agrega los avisos en orden de prioridad (RN-006), cada uno solo si el total cabe en LIMITE."""
    for activo, aviso in [(sin_dueno, AVISO_SIN_DUENO), (problema, ' Revisar datos.'), (quiebre, AVISO_QUIEBRE)]:
        if activo and len(texto) + len(aviso) <= LIMITE:
            texto += aviso
    return texto


def texto_motor(pronostico: float, sugerida: float, rc: float) -> str:
    x, y = round(pronostico, 1), sugerida
    costo = 'falte' if rc > 0.5 else 'sobre'
    inicio = f'Venta esperada {cifra(x)} (estimado), sugerida {cifra(y)} (estimado): '
    if y > x:
        return inicio + f'en este producto el pronóstico suele quedarse corto; cuesta más que {costo}.'
    if y < x:
        return inicio + f'en este producto el pronóstico suele pasarse; cuesta más que {costo}.'
    return inicio + f'cuesta más que {costo}.'


def armar_filas(resultados: list, clave_escenario: str) -> list:
    """Una fila por serie, con las columnas de RF-003 en orden."""
    rc = razon_critica(*ESCENARIOS[CLAVES_ESCENARIO[clave_escenario]])
    filas = []
    for r in resultados:
        dueno = redondear(r.venta_dueno)
        if r.por_encargo:
            origen, sugerida, texto = 'sin sugerencia', None, TEXTO_ENCARGO
        elif r.dias_historia < HISTORIA_MIN:
            origen, sugerida, texto = 'historia insuficiente', dueno, TEXTO_HISTORIA
        elif r.eleccion == 'dueno':
            origen, sugerida, texto = 'método del dueño', dueno, TEXTO_DUENO
        else:
            origen, sugerida = 'motor', redondear(r.cantidad_motor)
            texto = texto_motor(r.pronostico, sugerida, rc)
        dias = '1 día' if r.problemas == 1 else f'{r.problemas} días'
        problema = f'Descuento anómalo en {dias} (medido)' if r.problemas > 0 else None
        texto = agregar_avisos(texto, sin_dueno=dueno is None, problema=problema is not None,
                               quiebre=r.quiebre_ref)
        filas.append(dict(zip(COLUMNAS, [r.producto, r.categoria, 'sí' if r.por_encargo else None, problema,
                                         origen, sugerida, dueno, texto, None])))
    # RN-010: primero con problema de datos, luego «por encargo», luego el resto; dentro, por producto
    filas.sort(key=lambda f: (f['Problema de datos'] is None, f['Por encargo'] is None, f['Producto']))
    return filas
