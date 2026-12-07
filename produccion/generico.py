"""Motor genérico (spec 003): el motor de la spec 001 con la tabla de ventas de cualquier negocio.

No cambia ninguna regla ni ningún cálculo: arma las matrices que el motor espera a partir de una
tabla larga (una fila por local, producto y día) y repite la secuencia de `cliente_a.correr_motor`,
más el diagnóstico de la celda 42 del notebook. Las decisiones están en
specs/003-motor-generico/research.md (D1 a D10).
"""
import math
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import numpy as np
import pandas as pd

from . import tabla
from .cliente_a import Corrida, cantidades
from .nucleo import (CAL, CLAVES_ESCENARIO, EVA, HISTORIA_MIN, NOMBRES, clasificar_demanda, combinar,
                     corregir_quiebres, elegir_por_tipo, marcar_por_encargo, pronosticar_todos, wape)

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


# ---------------------------------------------------------------------------------------------
# Sugerencia de mañana (spec 002 aplicada a la columna de mañana)
# ---------------------------------------------------------------------------------------------

ORIGENES = ('motor', 'método del dueño', 'historia insuficiente', 'sin sugerencia')


@dataclass
class Resultado:
    """data-model.md, «Resultado»."""
    franja: str                          # 'no alcanza', 'metodo del dueno' o 'motor'
    dias_historia: int                   # medido
    semanas_faltantes: int               # medido
    manana: date
    escenario: str                       # supuesto
    quiebres_corregidos: bool
    ceros_asumidos: int                  # medido
    supuestos: list
    avisos: list
    filas: list                          # una por local y producto: Local + las 9 columnas de la spec 002
    conteo: dict                         # medido: filas por origen
    diagnostico: Optional[dict] = None   # medido; solo en la franja motor
    series: list = field(default_factory=list)


def resultados_serie(m: Matrices, eleccion, pronostico, cantidad_motor, por_encargo, dias_historia,
                     quiebre, problemas) -> list:
    """Un `tabla.ResultadoSerie` por serie, para la columna de mañana. Lo que haría el dueño es la
    venta de hace una semana; queda vacío si el producto aún no se vendía (research D8)."""
    D = m.D
    dueno = m.venta[:, D - 7]
    sin_dueno = m.primera_venta > D - 7
    productos, categorias = m.series['producto'].tolist(), m.series['categoria'].tolist()
    return [tabla.ResultadoSerie(producto=productos[i], categoria=categorias[i], eleccion=str(eleccion[i]),
                                 pronostico=float(pronostico[i]), cantidad_motor=float(cantidad_motor[i]),
                                 venta_dueno=None if sin_dueno[i] else float(dueno[i]),
                                 quiebre_ref=bool(quiebre[i]), dias_historia=int(dias_historia[i]),
                                 por_encargo=bool(por_encargo[i]), problemas=int(problemas[i]))
            for i in range(len(m.series))]


def problemas_descuento(m: Matrices) -> np.ndarray:
    """Días con descuento anómalo antes de mañana (celda 13 del notebook), por serie."""
    if m.descuento is None:
        return np.zeros(len(m.series), int)
    d = m.descuento[:, :m.D]
    return ((d > 1) | (d == 0)).sum(1)


def por_local(m: Matrices, resultados: list, escenario: str) -> list:
    """`tabla.armar_filas` para cada local, con `Local` como primera columna."""
    locales = m.series['local'].tolist()
    filas = []
    for local in dict.fromkeys(locales):                     # en el orden de las series
        del_local = [r for r, l in zip(resultados, locales) if l == local]
        for fila in tabla.armar_filas(del_local, escenario):
            filas.append({'Local': local, **fila})
    return filas


def filas_manana(motor: Motor, m: Matrices, escenario: str) -> list:
    """Fila de mañana de cada local y producto con las reglas RN-002 a RN-010 de la spec 002."""
    c, D = motor.corrida, m.D
    q = cantidades(c, escenario)                                      # celda 46 del notebook
    resultados = resultados_serie(m, eleccion=c.eleccion_final, pronostico=c.F_final[:, 0],
                                  cantidad_motor=q[:, 0], por_encargo=c.encargo_final,
                                  dias_historia=D - m.primera_venta, quiebre=~c.ok[:, D - 7],
                                  problemas=problemas_descuento(m))
    return por_local(m, resultados, escenario)


def filas_dueno(m: Matrices, escenario: str) -> list:
    """Franja de 14 a 89 días (research D7): origen «método del dueño» para todo, con su texto propio.

    Las filas salen de `tabla.armar_filas` (origen, sugerida, problema de datos y orden de RN-010);
    solo la explicación se rehace con `TEXTO_POCA_HISTORIA` y los mismos tres avisos de cada serie.
    """
    n, D = len(m.series), m.D
    quiebre = ~m.dia_completo[:, D - 7] if m.con_stock else np.zeros(n, bool)
    resultados = resultados_serie(m, eleccion=np.full(n, 'dueno'), pronostico=np.zeros(n),
                                  cantidad_motor=np.zeros(n), por_encargo=np.zeros(n, bool),
                                  dias_historia=np.full(n, HISTORIA_MIN), quiebre=quiebre,
                                  problemas=problemas_descuento(m))
    filas = por_local(m, resultados, escenario)
    por_clave = {(l, r.producto): r for l, r in zip(m.series['local'].tolist(), resultados)}
    for f in filas:
        r = por_clave[(f['Local'], f['Producto'])]
        f['Explicación'] = tabla.agregar_avisos(TEXTO_POCA_HISTORIA, sin_dueno=r.venta_dueno is None,
                                                problema=r.problemas > 0, quiebre=r.quiebre_ref)
    return filas


def wape_o_nada(real, pronostico, mascara) -> Optional[float]:
    """WAPE, o None si en esos días no hubo venta que medir (el WAPE no está definido)."""
    return float(wape(real, pronostico, mascara)) if real[mascara].sum() > 0 else None


def diagnostico(motor: Motor, fechas: pd.DatetimeIndex) -> dict:
    """Celda 42 del notebook: el modelo se elige por tipo con 4 semanas (calibración) y el error se
    mide en las 4 siguientes (evaluación), que la elección no vio. Todas las cifras son `medido`."""
    pron, real_bt, valido_bt, clase_a = motor.pron, motor.real_bt, motor.valido_bt, motor.corrida.clase_a

    # celda 39 del notebook
    en_cal = np.arange(CAL + EVA) < CAL
    m_cal, m_eva = valido_bt & en_cal, valido_bt & ~en_cal

    # celda 42 del notebook
    eleccion_a = elegir_por_tipo(pron, real_bt, m_cal, clase_a)
    F_agente_a = combinar(pron, eleccion_a)

    agente = wape_o_nada(real_bt, F_agente_a, m_eva)
    dueno = wape_o_nada(real_bt, pron['dueno'], m_eva)
    por_tipo = []
    for c in np.unique(clase_a):                     # celda 40 del notebook: el error según el tipo de demanda
        filas = clase_a == c
        por_tipo.append({'tipo': str(c), 'series': int(filas.sum()), 'modelo': NOMBRES[eleccion_a[filas][0]],
                         'wape_agente': wape_o_nada(real_bt[filas], F_agente_a[filas], m_eva[filas]),
                         'wape_dueno': wape_o_nada(real_bt[filas], pron['dueno'][filas], m_eva[filas])})
    i_cal, i_eva = motor.INICIO_CAL, motor.INICIO_EVA
    return {
        'etiqueta': 'medido',
        'calibracion': (fechas[i_cal].date(), fechas[i_eva - 1].date()),
        'evaluacion': (fechas[i_eva].date(), fechas[i_eva + EVA - 1].date()),
        'wape_agente': agente,
        'wape_dueno': dueno,
        'mejora': None if agente is None or not dueno else 1 - agente / dueno,
        'por_tipo': por_tipo,
    }


def lista(x: np.ndarray) -> list:
    """Arreglo a lista de Python, con None donde no hay dato."""
    return [None if np.isnan(v) else float(v) for v in x]


def series(motor: Motor, m: Matrices) -> list:
    """Serie de cada local y producto (RF-012, data-model.md): los 56 días de la ventana más mañana,
    la venta (`medido`, vacía en mañana) y los pronósticos del agente y del dueño (`estimado`)."""
    c, D, i_cal = motor.corrida, m.D, motor.INICIO_CAL
    agente = np.hstack([combinar(motor.pron, c.eleccion_final), c.F_final])
    dueno = np.hstack([motor.pron['dueno'], c.pron_final['dueno']])
    venta = c.venta[:, i_cal:D + 1]
    fechas = [f.date() for f in m.fechas[i_cal:D + 1]]
    locales, productos = m.series['local'].tolist(), m.series['producto'].tolist()
    return [{'local': locales[i], 'producto': productos[i], 'fechas': fechas,
             'venta': lista(venta[i]), 'agente': lista(agente[i]), 'dueno': lista(dueno[i]),
             'etiquetas': {'venta': 'medido', 'agente': 'estimado', 'dueno': 'estimado'}}
            for i in range(len(productos))]


def contar(filas: list) -> dict:
    conteo = dict.fromkeys(ORIGENES, 0)
    for f in filas:
        conteo[f['Origen de la sugerencia']] += 1
    return conteo


def sugerir(tabla_ventas: pd.DataFrame, escenario: str, manana: Optional[pd.DataFrame] = None) -> Resultado:
    """Sugerencia para el día siguiente a la última fecha de la tabla (contracts/modulo.md)."""
    validar(tabla_ventas, escenario)
    m = armar_matrices(tabla_ventas, manana)
    D = m.D
    supuestos = [f'Escenario de costos: {CLAVES_ESCENARIO[escenario]}.'] + m.supuestos
    avisos = list(m.avisos)
    semanas_faltantes = max(0, math.ceil((DIAS_MOTOR - D) / 7))
    base = dict(dias_historia=D, semanas_faltantes=semanas_faltantes, manana=m.manana.date(),
                escenario=escenario, ceros_asumidos=m.ceros_asumidos,
                supuestos=supuestos, avisos=avisos)

    if D < DIAS_MINIMOS:
        avisos.append(f'La tabla tiene {D} días de ventas; se necesitan al menos {DIAS_MINIMOS} para sugerir.')
        return Resultado(franja='no alcanza', quiebres_corregidos=False, filas=[], conteo={}, **base)

    if D < DIAS_MOTOR:
        filas = filas_dueno(m, escenario)
        return Resultado(franja='metodo del dueno', quiebres_corregidos=False, filas=filas,
                         conteo=contar(filas), **base)

    motor = correr_motor(m)
    filas = filas_manana(motor, m, escenario)
    return Resultado(franja='motor', quiebres_corregidos=m.con_stock, filas=filas, conteo=contar(filas),
                     diagnostico=diagnostico(motor, m.fechas), series=series(motor, m), **base)
