"""Datos de ejemplo del motor genérico (spec 003, contracts/script.md), todos de FreshRetailNet.

Uso:
    python preparar_ejemplo.py [--datos <carpeta>] [--salida <carpeta>]
"""
import argparse
import sys
import time
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from produccion import generico
from produccion.cliente_a import Datos, cargar, verificar_archivos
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


# ---------------------------------------------------------------------------------------------
# Script (contracts/script.md)
# ---------------------------------------------------------------------------------------------

HOY = date(2024, 6, 25)
DIAS_DEMO = pd.date_range('2024-06-26', '2024-07-02', freq='D')
COLUMNAS_NEGOCIO = ['fecha', 'local', 'producto', 'categoria', 'cantidad']     # lo que entregaría un negocio
DOCS = RAIZ / 'docs' / 'mejora-por-tienda.md'
POSICION_MEDIANA = 20          # de 40, contando desde 1 y de menor a mayor mejora (research D9)
CITA = ('Wang, Y., Gu, J., Long, L., Li, X., Shen, L., Fu, Z., Zhou, X. y Jiang, X. (2025). FreshRetailNet-50K: '
        'A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail. '
        'arXiv:2505.16319. https://arxiv.org/abs/2505.16319')


def leer_argumentos(argv):
    p = argparse.ArgumentParser(description='Datos de ejemplo del motor genérico, desde FreshRetailNet.')
    p.add_argument('--datos', default=RAIZ, type=Path, help='carpeta con train.parquet y eval.parquet')
    p.add_argument('--salida', default=RAIZ / 'salida' / 'ejemplo', type=Path, help='carpeta de los CSV')
    return p.parse_args(argv)


def csv(df: pd.DataFrame, ruta: Path):
    """UTF-8, separador «,», punto decimal y fechas AAAA-MM-DD (contracts/tabla-ventas.md)."""
    df.to_csv(ruta, index=False, encoding='utf-8', date_format='%Y-%m-%d')


def para_csv(tabla: pd.DataFrame) -> pd.DataFrame:
    t = tabla.copy()
    if 'dia_completo' in t.columns:
        t['dia_completo'] = np.where(t['dia_completo'], 'sí', 'no')
    return t


def medir_tiendas(tabla: pd.DataFrame) -> pd.DataFrame:
    """La mejora de cada tienda, con su tabla como la entregaría un negocio: sin columnas de stock."""
    filas = []
    locales = list(dict.fromkeys(tabla['local'].tolist()))
    for k, local in enumerate(locales, 1):
        inicio = time.perf_counter()
        r = generico.sugerir(tabla.loc[tabla['local'] == local, COLUMNAS_NEGOCIO], 'panaderia')
        d = r.diagnostico
        filas.append({'local': local, 'series': len(r.filas), 'wape_agente': d['wape_agente'],
                      'wape_dueno': d['wape_dueno'], 'mejora': d['mejora']})
        print(f'  {k:2d}/{len(locales)} tienda {local}: mejora {d["mejora"]:.3f} '
              f'({time.perf_counter() - inicio:.0f} s)', flush=True)
    return pd.DataFrame(filas)


def tienda_mediana(mejora: pd.DataFrame):
    orden = mejora.sort_values('mejora', kind='stable').reset_index(drop=True)
    return orden.loc[POSICION_MEDIANA - 1, 'local'], orden


def num(x: float, decimales: int = 3) -> str:
    return f'{x:.{decimales}f}'.replace('.', ',')


def pct(x: float) -> str:
    return f'{x * 100:.1f} %'.replace('.', ',')


def escribir_docs(orden: pd.DataFrame, demo, desde, hasta):
    """docs/mejora-por-tienda.md: la tabla de las 40 tiendas (SC-005); este archivo sí va al repositorio."""
    lineas = [
        '# Mejora del motor por tienda (FreshRetailNet-50K)',
        '',
        '> Archivo generado por `python preparar_ejemplo.py` (spec 003). No se edita a mano.',
        '',
        'Cada tienda se corrió **por separado** con el motor genérico, entregando solo lo que entregaría '
        'un negocio: fecha, local, producto, categoría y cantidad (sin columnas de stock, así que los '
        'quiebres no se corrigen). El modelo se elige con 4 semanas y el error se mide en las 4 '
        f'siguientes, que la elección no vio: del {desde:%d-%m-%Y} al {hasta:%d-%m-%Y}.',
        '',
        'WAPE = error absoluto total / venta total (menor es mejor). Mejora = 1 − WAPE del motor / WAPE de '
        'repetir la semana pasada. Todas las cifras son **medido**.',
        '',
        f'Mínima {pct(orden["mejora"].min())} · mediana (posición {POSICION_MEDIANA} de {len(orden)}) '
        f'{pct(orden.loc[POSICION_MEDIANA - 1, "mejora"])} · máxima {pct(orden["mejora"].max())}. '
        f'La demo usa la tienda mediana, **{demo}**, no la mejor.',
        '',
        '| # | Tienda | Productos | WAPE motor | WAPE dueño | Mejora |',
        '|---|---|---|---|---|---|',
    ]
    for i, f in enumerate(orden.itertuples(index=False), 1):
        marca = ' (demo)' if f.local == demo else ''
        lineas.append(f'| {i} | {f.local}{marca} | {f.series} | {num(f.wape_agente)} | {num(f.wape_dueno)} | '
                      f'{pct(f.mejora)} |')
    lineas += ['', '## Datos', '', f'- {CITA}', '- Licencia y descarga: ver la sección «Datos» del README.', '']
    DOCS.parent.mkdir(exist_ok=True)
    DOCS.write_text('\n'.join(lineas), encoding='utf-8')


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding='utf-8')
    args = leer_argumentos(argv)
    try:
        verificar_archivos(args.datos)
    except FileNotFoundError as e:
        print(f'No se generaron los datos de ejemplo. {e}', file=sys.stderr)
        return 1

    print('Cargando FreshRetailNet...', flush=True)
    d = cargar(args.datos)
    tabla, manana = tabla_freshretailnet(args.datos, HOY, d)
    args.salida.mkdir(parents=True, exist_ok=True)
    csv(para_csv(tabla), args.salida / 'empresa_ejemplo.csv')
    csv(manana, args.salida / 'empresa_ejemplo_manana.csv')

    print('Midiendo las 40 tiendas por separado (unos 25 s cada una)...', flush=True)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)      # el notebook también los silencia
        mejora = medir_tiendas(tabla)
    csv(mejora, args.salida / 'mejora_por_tienda.csv')
    demo, orden = tienda_mediana(mejora)

    completa, _ = tabla_freshretailnet(args.datos, DIAS_DEMO[-1].date(), d)      # incluye los 7 días
    de_la_demo = completa.loc[completa['local'] == demo, COLUMNAS_NEGOCIO]
    csv(de_la_demo[de_la_demo['fecha'] <= pd.Timestamp(HOY)], args.salida / 'tienda_demo.csv')
    for dia in DIAS_DEMO:
        csv(de_la_demo[de_la_demo['fecha'] == dia], args.salida / f'dia_{dia:%Y-%m-%d}.csv')

    desde = (pd.Timestamp(HOY) - pd.Timedelta(days=EVA - 1)).date()           # evaluación: los últimos 28 días
    escribir_docs(orden, demo, desde, HOY)
    print(f'Mejora (medido): mínima {pct(mejora["mejora"].min())}, mediana '
          f'{pct(orden.loc[POSICION_MEDIANA - 1, "mejora"])}, máxima {pct(mejora["mejora"].max())}.')
    print(f'Tienda de la demo: {demo}. Archivos en {args.salida} y {DOCS.relative_to(RAIZ)}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
