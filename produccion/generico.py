"""Motor genérico (spec 003): el motor de la spec 001 con la tabla de ventas de cualquier negocio.

No cambia ninguna regla ni ningún cálculo: arma las matrices que el motor espera a partir de una
tabla larga (una fila por local, producto y día) y repite la secuencia de `cliente_a.correr_motor`,
más el diagnóstico de la celda 42 del notebook. Las decisiones están en
specs/003-motor-generico/research.md (D1 a D10).
"""
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

from .cliente_a import Corrida
from .nucleo import (CAL, CLAVES_ESCENARIO, EVA, clasificar_demanda, combinar, corregir_quiebres,
                     elegir_por_tipo, marcar_por_encargo, pronosticar_todos)

DIAS_MINIMOS = 14          # menos que esto: la historia no alcanza (research D4)
DIAS_MOTOR = 90            # desde aquí, motor completo: la configuración que midió el notebook (D4)
MAX_CATEGORIAS = 255       # límite de categorías del gradient boosting (max_bins, sklearn 1.9.1)
TEXTO_POCA_HISTORIA = 'Menos de 90 días de ventas del negocio: se sugiere lo mismo que la semana pasada.'

OBLIGATORIAS = ('fecha', 'producto', 'cantidad')
PLANIFICADAS = ('descuento', 'feriado', 'promo')          # en este orden van a las extras (D5.4)
STOCK = ('dia_completo', 'fraccion_con_stock')
LOCAL_UNICO = 'local'
SIN_CATEGORIA = 'sin categoría'

VERDADERO = {True, 1, '1', 'si', 'sí', 'true', 'verdadero'}
FALSO = {False, 0, '0', 'no', 'false', 'falso'}


# ---------------------------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------------------------

def normalizar(tabla: pd.DataFrame) -> pd.DataFrame:
    """Copia de la tabla con `local`, fecha como día y cantidad como número; error si no cumple
    contracts/modulo.md. No modifica la tabla recibida."""
    faltan = [c for c in OBLIGATORIAS if c not in tabla.columns]
    if faltan:
        raise ValueError(f'Faltan columnas obligatorias: {", ".join(faltan)}.')
    t = tabla.copy()
    if 'local' not in t.columns:
        t['local'] = LOCAL_UNICO
    vacias = [c for c in ('local', *OBLIGATORIAS) if t[c].isna().any()]
    if vacias:
        raise ValueError(f'Hay filas con valores vacíos en: {", ".join(vacias)}.')
    fecha = pd.to_datetime(t['fecha'], errors='coerce')
    if fecha.isna().any():
        malas = t.loc[fecha.isna(), 'fecha'].astype(str).head(3).tolist()
        raise ValueError(f'Hay fechas que no se leen (se espera AAAA-MM-DD), por ejemplo: {", ".join(malas)}.')
    if (fecha != fecha.dt.normalize()).any():
        raise ValueError('Las fechas deben ser días, sin hora.')
    cantidad = pd.to_numeric(t['cantidad'], errors='coerce')
    if cantidad.isna().any():
        raise ValueError('Hay cantidades que no son números.')
    if (cantidad < 0).any():
        raise ValueError('Hay cantidades negativas.')
    t['fecha'], t['cantidad'] = fecha, cantidad.astype(float)
    if t.duplicated(['local', 'producto', 'fecha']).any():
        raise ValueError('Hay filas repetidas para el mismo local, producto y día.')
    return t


def validar(tabla: pd.DataFrame, escenario: str) -> None:
    """Lanza ValueError, con un mensaje en español, si la tabla o el escenario no sirven."""
    if escenario not in CLAVES_ESCENARIO:
        raise ValueError(f'Escenario desconocido: {escenario!r}. Use uno de: {", ".join(CLAVES_ESCENARIO)}.')
    normalizar(tabla)


def a_booleano(valores: pd.Series) -> pd.Series:
    """`dia_completo` como verdadero/falso; lo que no se entiende queda vacío (se avisa)."""
    def uno(v):
        if pd.isna(v):
            return np.nan
        clave = v.strip().lower() if isinstance(v, str) else v
        if clave in VERDADERO:
            return True
        if clave in FALSO:
            return False
        return np.nan
    return valores.map(uno)


# ---------------------------------------------------------------------------------------------
# Matrices (data-model.md, «Matrices»)
# ---------------------------------------------------------------------------------------------

@dataclass
class Matrices:
    series: pd.DataFrame                 # local, producto, categoria (etiqueta) en el orden de las filas
    fechas: pd.DatetimeIndex             # los D días de la tabla más mañana
    D: int                               # días de la tabla; la columna D es mañana
    venta: np.ndarray                    # series × (D + 1); NaN en mañana
    dia_semana: np.ndarray
    primera_venta: np.ndarray            # índice del primer día con venta > 0; D si nunca vendió
    categoria_modelo: Optional[np.ndarray]
    dia_completo: Optional[np.ndarray]
    fraccion: Optional[np.ndarray]
    descuento: Optional[np.ndarray]
    feriado: Optional[np.ndarray]
    promo: Optional[np.ndarray]
    ceros_asumidos: int
    supuestos: list
    avisos: list

    @property
    def con_stock(self) -> bool:
        return self.dia_completo is not None

    @property
    def manana(self) -> pd.Timestamp:
        return self.fechas[self.D]


def armar_matrices(tabla: pd.DataFrame, manana: Optional[pd.DataFrame] = None) -> Matrices:
    """Matrices del motor a partir de una tabla de ventas ya validada (research D1 a D3)."""
    t = normalizar(tabla).sort_values(['local', 'producto', 'fecha'], kind='stable').reset_index(drop=True)
    supuestos, avisos = [], []

    # series en el orden del cliente A (celda 10): ids en su tipo original; categoría de la primera fila
    con_categoria = 'categoria' in t.columns
    columnas = ['local', 'producto'] + (['categoria'] if con_categoria else [])
    series = t.drop_duplicates(['local', 'producto'])[columnas].reset_index(drop=True)
    if con_categoria:
        if series['categoria'].isna().any():
            series['categoria'] = series['categoria'].astype(object).where(series['categoria'].notna(), SIN_CATEGORIA)
        cambian = (t.groupby(['local', 'producto'], sort=False)['categoria'].nunique(dropna=False) > 1).sum()
        if cambian:
            avisos.append(f'En {cambian} productos la categoría cambia dentro de la tabla: se usó la de su primera fila.')
    else:
        series['categoria'] = None
    n = len(series)

    dias = pd.date_range(t['fecha'].min(), t['fecha'].max(), freq='D')
    D = len(dias)
    fechas = dias.append(pd.DatetimeIndex([dias[-1] + pd.Timedelta(days=1)]))
    dia_semana = fechas.dayofweek.to_numpy()

    fila = pd.MultiIndex.from_frame(series[['local', 'producto']]).get_indexer(
        pd.MultiIndex.from_frame(t[['local', 'producto']]))
    col = (t['fecha'] - dias[0]).dt.days.to_numpy()

    # venta: sin fila = 0 (RN-005), mañana vacía (D3)
    venta = np.zeros((n, D + 1))
    venta[fila, col] = t['cantidad'].to_numpy(float)
    venta[:, D] = np.nan
    ceros_asumidos = n * D - len(t)
    if ceros_asumidos:
        supuestos.append(f'{ceros_asumidos} combinaciones de local, producto y día sin fila se tomaron '
                         'como venta 0: sin fila = no se vendió.')

    hay = venta[:, :D] > 0
    primera_venta = np.where(hay.any(1), hay.argmax(1), D)

    categoria_modelo = None
    if con_categoria:
        categorias = pd.factorize(series['categoria'])[0]
        if categorias.max() + 1 > MAX_CATEGORIAS:
            avisos.append(f'La tabla trae {categorias.max() + 1} categorías; el modelo admite hasta '
                          f'{MAX_CATEGORIAS}, así que pronostica sin la categoría.')
        else:
            categoria_modelo = categorias

    # quiebres: solo con las dos columnas de stock; sin fila, sin dato o mañana = día completo
    dia_completo = fraccion = None
    if all(c in t.columns for c in STOCK):
        completo = a_booleano(t['dia_completo'])
        fr = pd.to_numeric(t['fraccion_con_stock'], errors='coerce')
        sin_dato = (completo.isna() | fr.isna()).to_numpy()
        dia_completo = np.ones((n, D + 1), bool)
        fraccion = np.ones((n, D + 1))
        dato = ~sin_dato
        dia_completo[fila[dato], col[dato]] = completo[dato].astype(bool).to_numpy()
        fraccion[fila[dato], col[dato]] = fr[dato].to_numpy(float)
        if sin_dato.any():
            avisos.append(f'{int(sin_dato.sum())} filas sin dato de stock se tomaron como días completos '
                          '(no se corrigieron).')
    else:
        avisos.append('La tabla no trae día completo y fracción con stock: los quiebres no se corrigieron.')

    # lo planificado: la tabla hasta hoy y, para mañana, lo que llega aparte (D1)
    planificado = {}
    usadas = [c for c in PLANIFICADAS if c in t.columns]
    for c in usadas:
        m = np.full((n, D + 1), np.nan)
        m[fila, col] = pd.to_numeric(t[c], errors='coerce').to_numpy(float)
        planificado[c] = m
    if usadas:
        llegan = [c for c in usadas if manana is not None and c in manana.columns]
        if llegan:
            mm = manana.copy()
            if 'local' not in mm.columns:
                mm['local'] = LOCAL_UNICO
            idx = pd.MultiIndex.from_frame(series[['local', 'producto']]).get_indexer(
                pd.MultiIndex.from_frame(mm[['local', 'producto']]))
            validos = idx >= 0
            for c in llegan:
                planificado[c][idx[validos], D] = pd.to_numeric(mm.loc[validos, c], errors='coerce').to_numpy(float)
            supuestos.append(f'Lo planificado para mañana ({", ".join(llegan)}) lo entregó el negocio.')
        faltan = [c for c in usadas if c not in llegan]
        if faltan:
            supuestos.append(f'No se entregó lo planificado para mañana ({", ".join(faltan)}): '
                             'el modelo lo trata como desconocido.')

    return Matrices(series, fechas, D, venta, dia_semana, primera_venta, categoria_modelo, dia_completo,
                    fraccion, planificado.get('descuento'), planificado.get('feriado'), planificado.get('promo'),
                    int(ceros_asumidos), supuestos, avisos)


# ---------------------------------------------------------------------------------------------
# Motor (research D5): la secuencia de cliente_a.correr_motor sobre las matrices genéricas
# ---------------------------------------------------------------------------------------------

@dataclass
class Motor:
    corrida: Corrida                     # con D_TRAIN = D; pron_final y F_final tienen solo mañana
    pron: dict                           # backtest de los 56 días
    real_bt: np.ndarray
    valido_bt: np.ndarray
    INICIO_CAL: int
    INICIO_EVA: int


def correr_motor(m: Matrices) -> Motor:
    """No modifica `m`: trabaja sobre copias."""
    n, D = m.venta.shape[0], m.D
    venta = m.venta.copy()

    # celda 19 del notebook
    INICIO_CAL = D - CAL - EVA
    INICIO_EVA = D - EVA

    extras = {}
    problema_descuento = np.zeros((n, D + 1), bool)
    if m.descuento is not None:
        descuento = m.descuento.copy()
        # celda 13 del notebook: la auditoría marca los descuentos anómalos (se guarda antes de la celda 14)
        problema_descuento = (descuento > 1) | (descuento == 0)
        # celda 14 del notebook: los descuentos raros no se usan, quedan como dato faltante (también mañana)
        descuento[(descuento > 1) | (descuento == 0)] = np.nan
        extras['descuento'] = descuento
    if m.feriado is not None:
        extras['feriado'] = m.feriado.copy()
    if m.promo is not None:
        extras['promo'] = m.promo.copy()

    # celda 21 del notebook (sin la columna de mañana, D3)
    clase_a, _, _ = clasificar_demanda(venta[:, :INICIO_EVA])

    # celda 23 del notebook: con las columnas de stock se corrigen los quiebres; sin ellas, la demanda es la venta
    if m.con_stock:
        ok = m.dia_completo.copy()
        pasado = np.arange(D + 1) < INICIO_EVA
        demanda = corregir_quiebres(venta, m.fraccion.copy(), ok, m.dia_semana, pasado)
        # celda 39 del notebook: parte de los últimos 7 días con quiebre, hasta mañana inclusive
        quiebres_7d = np.full((n, D + 1), np.nan)
        for t in range(7, D + 1):
            quiebres_7d[:, t] = (~ok[:, t - 7:t]).mean(1)
        extras['quiebres_7d'] = quiebres_7d
    else:
        ok = np.ones((n, D + 1), bool)
        demanda = venta.copy()

    categoria = None if m.categoria_modelo is None else m.categoria_modelo.copy()

    # celda 39 del notebook: backtest de los 56 días
    pron = pronosticar_todos(demanda, venta, INICIO_CAL, D, extras, m.dia_semana, categoria)
    real_bt = venta[:, INICIO_CAL:D]
    valido_bt = ok[:, INICIO_CAL:D]

    # celda 48 del notebook
    clase_final, _, _ = clasificar_demanda(venta[:, :D])
    sel = slice(CAL, CAL + EVA)                                        # últimos 28 días
    pron_sel = {k: f[:, sel] for k, f in pron.items()}
    eleccion_final = elegir_por_tipo(pron_sel, real_bt[:, sel], valido_bt[:, sel], clase_final)
    encargo_final = marcar_por_encargo(pron_sel, eleccion_final, real_bt[:, sel], valido_bt[:, sel], clase_final)
    F_sel = combinar(pron_sel, eleccion_final)

    # mañana: la columna vacía no la lee ningún modelo (research D3)
    pron_final = pronosticar_todos(demanda, venta, D, D + 1, extras, m.dia_semana, categoria)
    F_final = combinar(pron_final, eleccion_final)

    tiendas = list(pd.unique(m.series['local']))
    corrida = Corrida(tiendas, m.series, m.fechas, D, venta, demanda, ok, problema_descuento, clase_a,
                      clase_final, eleccion_final, encargo_final, pron_final, F_final, F_sel,
                      real_bt[:, sel], valido_bt[:, sel], extras, m.dia_semana, categoria)
    return Motor(corrida, pron, real_bt, valido_bt, INICIO_CAL, INICIO_EVA)
