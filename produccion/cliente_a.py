"""Corrida del motor para el cliente A (FreshRetailNet-50K), copiada de notebook/main.ipynb.

Reproduce, sin cambios de lógica, el código suelto de las celdas 5, 10, 13-14, 19, 21, 23, 39 y
48 (numeradas desde 1). Lo único agregado: se guarda qué descuentos marcó la auditoría antes de
dejarlos en blanco, porque la tabla de la spec 002 debe avisarlos (RF-008).
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .nucleo import (CAL, EVA, ESCENARIOS, N_TIENDAS, SEMILLA, CLAVES_ESCENARIO, cantidad_a_producir,
                     clasificar_demanda, combinar, corregir_quiebres, elegir_por_tipo, marcar_por_encargo,
                     pronosticar_todos, razon_critica)

ARCHIVOS = ('train.parquet', 'eval.parquet')


@dataclass
class Datos:
    tiendas: list
    series: pd.DataFrame
    fechas: pd.DatetimeIndex
    n: int
    D: int
    D_TRAIN: int
    venta: np.ndarray
    horas_sin_stock: np.ndarray
    descuento: np.ndarray
    feriado: np.ndarray
    promo: np.ndarray
    venta_hora: np.ndarray
    sin_stock_hora: np.ndarray
    dia_semana: np.ndarray


@dataclass
class Corrida:
    tiendas: list
    series: pd.DataFrame
    fechas: pd.DatetimeIndex
    D_TRAIN: int
    venta: np.ndarray
    demanda: np.ndarray
    ok: np.ndarray
    problema_descuento: np.ndarray
    clase_a: np.ndarray
    clase_final: np.ndarray
    eleccion_final: np.ndarray
    encargo_final: np.ndarray
    pron_final: dict
    F_final: np.ndarray
    F_sel: np.ndarray
    real_sel: np.ndarray
    valido_sel: np.ndarray
    extras_a: dict
    dia_semana: np.ndarray
    categoria_a: np.ndarray


def verificar_archivos(datos: Path):
    for nombre in ARCHIVOS:
        if not (Path(datos) / nombre).exists():
            raise FileNotFoundError(f'Falta el archivo de datos: {Path(datos) / nombre}')


def tiendas_muestra(datos: Path) -> list:
    """Las 40 tiendas elegidas al azar (primeras líneas de la celda 5 del notebook)."""
    verificar_archivos(datos)
    tiendas_todas = np.sort(pd.read_parquet(Path(datos) / 'train.parquet', columns=['store_id'])['store_id'].unique())
    rng = np.random.default_rng(SEMILLA)
    return np.sort(rng.choice(tiendas_todas, N_TIENDAS, replace=False)).tolist()


def cargar(datos: Path) -> Datos:
    datos = Path(datos)

    # celda 5 del notebook
    tiendas = tiendas_muestra(datos)

    train = pd.read_parquet(datos / 'train.parquet', filters=[('store_id', 'in', tiendas)])
    prueba = pd.read_parquet(datos / 'eval.parquet', filters=[('store_id', 'in', tiendas)])
    for df in (train, prueba):
        df['dt'] = pd.to_datetime(df['dt'])

    # celda 10 del notebook
    todo = pd.concat([train, prueba]).sort_values(['store_id', 'product_id', 'dt']).reset_index(drop=True)
    series = todo.drop_duplicates(['store_id', 'product_id'])[['store_id', 'product_id', 'first_category_id']].reset_index(drop=True)
    fechas = pd.DatetimeIndex(np.sort(todo['dt'].unique()))
    n, D = len(series), len(fechas)
    D_TRAIN = train['dt'].nunique()
    assert len(todo) == n * D, 'a alguna serie le falta algún día'

    def matriz(col):
        return todo[col].to_numpy(float, copy=True).reshape(n, D)

    venta = matriz('sale_amount')
    horas_sin_stock = matriz('stock_hour6_22_cnt')
    descuento, feriado, promo = matriz('discount'), matriz('holiday_flag'), matriz('activity_flag')
    venta_hora = np.stack(todo['hours_sale'].to_numpy()).reshape(n, D, 24)
    sin_stock_hora = np.stack(todo['hours_stock_status'].to_numpy()).reshape(n, D, 24)
    dia_semana = fechas.dayofweek.to_numpy()

    return Datos(tiendas, series, fechas, n, D, D_TRAIN, venta, horas_sin_stock, descuento, feriado, promo,
                 venta_hora, sin_stock_hora, dia_semana)


def prueba_final(demanda, venta, D_TRAIN, D, extras_a, dia_semana, categoria_a, eleccion_final):
    """Segunda mitad de la celda 48: pronostica los días de la prueba final, uno por noche."""
    pron_final = pronosticar_todos(demanda, venta, D_TRAIN, D, extras_a, dia_semana, categoria_a)
    F_final = combinar(pron_final, eleccion_final)
    return pron_final, F_final


def correr_motor(datos: Path) -> Corrida:
    d = cargar(datos)
    n, D, D_TRAIN = d.n, d.D, d.D_TRAIN
    venta, descuento, dia_semana = d.venta, d.descuento, d.dia_semana

    # celda 13 del notebook: la auditoría marca los descuentos anómalos (se guarda antes de la celda 14)
    problema_descuento = (descuento > 1) | (descuento == 0)
    # celda 14 del notebook: los descuentos raros no se usan, quedan como dato faltante para el modelo
    descuento[(descuento > 1) | (descuento == 0)] = np.nan

    # celda 19 del notebook
    INICIO_CAL = D_TRAIN - CAL - EVA
    INICIO_EVA = D_TRAIN - EVA

    # celda 21 del notebook
    clase_a, _, _ = clasificar_demanda(venta[:, :INICIO_EVA])

    # celda 23 del notebook
    ok = d.horas_sin_stock == 0                        # día completo: con stock de 6 a 22 h
    pasado = np.arange(D) < INICIO_EVA              # días que se pueden usar para estimar el perfil
    en_horario = (np.arange(24) >= 6) & (np.arange(24) < 22)

    p_serie = (d.venta_hora * (ok & pasado)[:, :, None]).sum(1)                         # serie × hora
    p_tienda = pd.DataFrame(p_serie).groupby(d.series['store_id'].to_numpy()).transform('sum').to_numpy()
    pocos_dias = ((ok & pasado).sum(1) < 5) | (p_serie.sum(1) <= 0)
    perfil = np.where(pocos_dias[:, None], p_tienda, p_serie)
    perfil = np.nan_to_num(perfil / perfil.sum(1, keepdims=True), nan=1 / 24)

    con_stock = (d.sin_stock_hora == 0) | ~en_horario          # fuera de 6-22 h no se cuentan quiebres
    fraccion = (perfil[:, None, :] * con_stock).sum(2)       # parte de la demanda del día que tuvo stock

    demanda = corregir_quiebres(venta, fraccion, ok, dia_semana, pasado)

    # celda 39 del notebook
    quiebres_7d = np.full((n, D), np.nan)        # parte de los últimos 7 días con quiebre (se sabe la noche anterior)
    for t in range(7, D):
        quiebres_7d[:, t] = (~ok[:, t - 7:t]).mean(1)
    extras_a = {'descuento': descuento, 'feriado': d.feriado, 'promo': d.promo, 'quiebres_7d': quiebres_7d}
    categoria_a = pd.factorize(d.series['first_category_id'])[0]

    pron = pronosticar_todos(demanda, venta, INICIO_CAL, D_TRAIN, extras_a, dia_semana, categoria_a)
    real_bt = venta[:, INICIO_CAL:D_TRAIN]
    valido_bt = ok[:, INICIO_CAL:D_TRAIN]

    # celda 48 del notebook
    clase_final, _, _ = clasificar_demanda(venta[:, :D_TRAIN])
    sel = slice(CAL, CAL + EVA)                                        # últimos 28 días de train
    pron_sel = {k: f[:, sel] for k, f in pron.items()}
    eleccion_final = elegir_por_tipo(pron_sel, real_bt[:, sel], valido_bt[:, sel], clase_final)
    encargo_final = marcar_por_encargo(pron_sel, eleccion_final, real_bt[:, sel], valido_bt[:, sel], clase_final)
    F_sel = combinar(pron_sel, eleccion_final)                          # lo que dijo el modelo elegido esos 28 días

    pron_final, F_final = prueba_final(demanda, venta, D_TRAIN, D, extras_a, dia_semana, categoria_a,
                                       eleccion_final)

    return Corrida(d.tiendas, d.series, d.fechas, D_TRAIN, venta, demanda, ok, problema_descuento, clase_a,
                   clase_final, eleccion_final, encargo_final, pron_final, F_final, F_sel,
                   real_bt[:, sel], valido_bt[:, sel], extras_a, dia_semana, categoria_a)


def cantidades(corrida: Corrida, clave_escenario: str, F_final=None) -> np.ndarray:
    """Cantidad según costos para los 7 días de la prueba final (celdas 46 y 64 del notebook)."""
    rc = razon_critica(*ESCENARIOS[CLAVES_ESCENARIO[clave_escenario]])
    F = corrida.F_final if F_final is None else F_final
    return cantidad_a_producir(F, corrida.F_sel, corrida.real_sel, corrida.valido_sel, rc)
