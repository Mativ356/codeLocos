"""Datos de ejemplo del motor genérico (spec 003, contracts/script.md), todos de FreshRetailNet.

Uso:
    python preparar_ejemplo.py [--datos <carpeta>] [--salida <carpeta>]
"""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from produccion.cliente_a import Datos, cargar
from produccion.nucleo import EVA

RAIZ = Path(__file__).resolve().parent


def fraccion_con_stock(d: Datos, D: int) -> tuple:
    """Día completo y fracción con stock de los primeros D días, como en la celda 23 del notebook.

    `pasado` son los días anteriores a D − EVA, igual que en `cliente_a` (research D9).
    """
    horas_sin_stock = d.horas_sin_stock[:, :D]
    venta_hora, sin_stock_hora = d.venta_hora[:, :D], d.sin_stock_hora[:, :D]

    # celda 23 del notebook
    ok = horas_sin_stock == 0                        # día completo: con stock de 6 a 22 h
    pasado = np.arange(D) < D - EVA                  # días que se pueden usar para estimar el perfil
    en_horario = (np.arange(24) >= 6) & (np.arange(24) < 22)

    p_serie = (venta_hora * (ok & pasado)[:, :, None]).sum(1)                         # serie × hora
    p_tienda = pd.DataFrame(p_serie).groupby(d.series['store_id'].to_numpy()).transform('sum').to_numpy()
    pocos_dias = ((ok & pasado).sum(1) < 5) | (p_serie.sum(1) <= 0)
    perfil = np.where(pocos_dias[:, None], p_tienda, p_serie)
    perfil = np.nan_to_num(perfil / perfil.sum(1, keepdims=True), nan=1 / 24)

    con_stock = (sin_stock_hora == 0) | ~en_horario          # fuera de 6-22 h no se cuentan quiebres
    fraccion = (perfil[:, None, :] * con_stock).sum(2)       # parte de la demanda del día que tuvo stock
    return ok, fraccion


def tabla_freshretailnet(datos: Path, hasta: date, d: Datos = None) -> tuple:
    """Las 40 tiendas en formato genérico hasta `hasta`, y lo planificado para el día siguiente.

    El descuento va original (el motor deja en blanco los anómalos). Devuelve (tabla, manana).
    """
    d = cargar(datos) if d is None else d
    D = int(np.flatnonzero(d.fechas == pd.Timestamp(hasta))[0]) + 1
    n = d.n
    ok, fraccion = fraccion_con_stock(d, D)

    def largo(matriz):
        return matriz[:, :D].reshape(-1)

    tabla = pd.DataFrame({
        'fecha': np.tile(d.fechas[:D].to_numpy(), n),
        'local': np.repeat(d.series['store_id'].to_numpy(), D),
        'producto': np.repeat(d.series['product_id'].to_numpy(), D),
        'categoria': np.repeat(d.series['first_category_id'].to_numpy(), D),
        'cantidad': largo(d.venta),
        'dia_completo': ok.reshape(-1),
        'fraccion_con_stock': fraccion.reshape(-1),
        'descuento': largo(d.descuento),
        'feriado': largo(d.feriado),
        'promo': largo(d.promo),
    })
    manana = None
    if D < d.D:
        manana = pd.DataFrame({
            'local': d.series['store_id'].to_numpy(),
            'producto': d.series['product_id'].to_numpy(),
            'descuento': d.descuento[:, D],
            'feriado': d.feriado[:, D],
            'promo': d.promo[:, D],
        })
    return tabla, manana
