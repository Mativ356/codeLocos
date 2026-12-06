"""Núcleo del motor de pronóstico, copiado de notebook/main.ipynb SIN cambios de lógica.

Cada función indica la celda de origen (numeradas desde 1 en el orden del archivo).
El único cambio permitido respecto del notebook: variables globales que una función leía sin
recibirlas pasan a ser parámetros o constantes de este módulo, con el mismo valor.
`tests/test_caracterizacion.py` comprueba que este código reproduce las salidas del notebook.
"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

# celda 3 del notebook
SEMILLA = 42
N_TIENDAS = 40       # tiendas de FreshRetailNet que usamos (de 898), cada una con todo su catálogo
CAL = 28             # días para elegir el modelo de cada producto
EVA = 28             # días para medir el error, sin participar en la elección
HISTORIA_MIN = 56    # 8 semanas: lo mínimo para usar modelos con patrón semanal

# celda 27 del notebook
CANDIDATOS = {
    'pareja':       ['prom4', 'holt_winters', 'global'],
    'errática':     ['prom4', 'holt_winters', 'global'],
    'intermitente': ['prom4', 'tsb', 'global'],
    'esporádica':   ['prom4', 'tsb', 'global'],
    'sin venta':    [],
}
NOMBRES = {'dueno': 'Repetir la semana pasada (dueño)', 'prom4': 'Promedio de 4 semanas',
           'holt_winters': 'Holt-Winters semanal', 'tsb': 'TSB', 'global': 'Modelo global (boosting)',
           'agente': 'Agente: modelo elegido por tipo de demanda'}


# celda 21 del notebook
def clasificar_demanda(Y, mascara=None):
    """Clasificación de Syntetos-Boylan de cada fila de Y (serie × día), contando solo los días de la máscara."""
    if mascara is None:
        mascara = np.ones(Y.shape, bool)
    hay = (Y > 0) & mascara
    n_hay = hay.sum(1)
    adi = mascara.sum(1) / np.maximum(n_hay, 1)
    tamano = np.where(hay, Y, np.nan)
    cv2 = (np.nanstd(tamano, 1) / np.nanmean(tamano, 1)) ** 2
    clase = np.select([n_hay < 2, (adi < 1.32) & (cv2 < 0.49), adi < 1.32, cv2 < 0.49],
                      ['sin venta', 'pareja', 'errática', 'intermitente'], 'esporádica')
    return clase, adi, cv2


# celda 23 del notebook (cambio permitido: `dia_semana` y `pasado` eran globales; ahora parámetros)
def corregir_quiebres(venta, fraccion, ok, dia_semana, pasado, minimo=0.3):
    demanda = venta.copy()
    parcial = ~ok & (fraccion >= minimo)
    demanda[parcial] = venta[parcial] / fraccion[parcial]
    grave = ~ok & (fraccion < minimo)
    for k in range(7):
        este_dia = dia_semana == k
        referencia = np.nanmedian(np.where(ok & pasado & este_dia, venta, np.nan), axis=1)    # mediana por serie
        m = grave & este_dia
        demanda[m] = np.maximum(venta[m] / minimo, np.nan_to_num(np.broadcast_to(referencia[:, None], venta.shape)[m]))
    return demanda


# celda 29 del notebook
def dueno(V, desde, hasta):
    """Producir lo que se vendió el mismo día de la semana pasada."""
    return V[:, desde - 7:hasta - 7].copy()


def promedio_4(Y, desde, hasta):
    """Promedio del mismo día de la semana en las últimas 4 semanas."""
    return np.mean([Y[:, desde - 7 * k:hasta - 7 * k] for k in range(1, 5)], axis=0)


# celda 31 del notebook
def holt_winters(Y, desde, hasta, alfas=(0.05, 0.1, 0.2, 0.3, 0.5), gammas=(0.05, 0.1, 0.2, 0.3)):
    n_s = Y.shape[0]
    mejor_sse = np.full(n_s, np.inf)
    F_mejor = np.zeros((n_s, hasta - desde))
    for a in alfas:
        for g in gammas:
            nivel = Y[:, :14].mean(1)
            estac = np.column_stack([Y[:, [k, k + 7]].mean(1) - nivel for k in range(7)])   # posición t % 7
            sse = np.zeros(n_s)
            F = np.zeros((n_s, hasta - desde))
            for t in range(14, hasta):
                k = t % 7
                f = nivel + estac[:, k]                      # pronóstico hecho antes de ver y_t
                if t < desde:
                    sse += (Y[:, t] - f) ** 2
                else:
                    F[:, t - desde] = f
                nuevo = a * (Y[:, t] - estac[:, k]) + (1 - a) * nivel
                estac[:, k] = g * (Y[:, t] - nuevo) + (1 - g) * estac[:, k]
                nivel = nuevo
            mejora = sse < mejor_sse
            mejor_sse[mejora], F_mejor[mejora] = sse[mejora], F[mejora]
    return np.maximum(F_mejor, 0)


# celda 33 del notebook
def tsb(Y, desde, hasta, a_tamano=0.1, a_prob=0.1, inicio=28):
    hay = Y[:, :inicio] > 0
    prob = hay.mean(1)
    tamano = (Y[:, :inicio] * hay).sum(1) / np.maximum(hay.sum(1), 1)
    F = np.zeros((Y.shape[0], hasta - desde))
    for t in range(inicio, hasta):
        if t >= desde:
            F[:, t - desde] = prob * tamano
        v = Y[:, t] > 0
        tamano = np.where(v, a_tamano * Y[:, t] + (1 - a_tamano) * tamano, tamano)
        prob = (1 - a_prob) * prob + a_prob * v
    return F


# celda 35 del notebook (`SEMILLA` es constante de este módulo, con el mismo valor)
def modelo_global(Y, desde, hasta, dias, extras=None, categoria=None, reentrenar_cada=7, ventana=None, inicio=28):
    extras = extras or {}

    def variables(t):
        escala = Y[:, t - 28:t].mean(1) + 0.01
        rezagos = [Y[:, t - 1], Y[:, t - 2], Y[:, t - 7], Y[:, t - 14], Y[:, t - 7:t].mean(1),
                   np.mean([Y[:, t - 7 * k] for k in range(1, 5)], 0)]
        X = [r / escala for r in rezagos] + [np.log(escala), np.full(len(escala), dias[t])]
        X += [m[:, t] for m in extras.values()]
        if categoria is not None:
            X.append(categoria)
        return np.column_stack(X), escala

    tabla = {t: variables(t) for t in range(inicio, hasta)}
    es_categoria = [False] * (8 + len(extras)) + ([True] if categoria is not None else [])
    F = np.zeros((Y.shape[0], hasta - desde))
    for b in range(desde, hasta, reentrenar_cada):
        dias_entreno = range(inicio if ventana is None else max(inicio, b - ventana), b)
        X_ent = np.vstack([tabla[t][0] for t in dias_entreno])
        escala_ent = np.concatenate([tabla[t][1] for t in dias_entreno])
        y_ent = np.concatenate([Y[:, t] for t in dias_entreno]) / escala_ent
        modelo = HistGradientBoostingRegressor(loss='absolute_error', max_iter=300, learning_rate=0.05,
                                               min_samples_leaf=40, categorical_features=es_categoria,
                                               random_state=SEMILLA)
        modelo.fit(X_ent, y_ent, sample_weight=escala_ent)
        for t in range(b, min(b + reentrenar_cada, hasta)):
            X, escala = tabla[t]
            F[:, t - desde] = np.maximum(modelo.predict(X) * escala, 0)
    return F


# celda 39 del notebook (cambio permitido: `dia_semana` y `categoria_a` eran globales; ahora parámetros)
def pronosticar_todos(Y, V, desde, hasta, extras, dia_semana, categoria_a):
    return {'dueno': dueno(V, desde, hasta),
            'prom4': promedio_4(Y, desde, hasta),
            'holt_winters': holt_winters(Y, desde, hasta),
            'tsb': tsb(Y, desde, hasta),
            'global': modelo_global(Y, desde, hasta, dia_semana, extras, categoria_a)}


def wape(real, pronostico, mascara):
    return np.abs(real - pronostico)[mascara].sum() / real[mascara].sum()


# celda 42 del notebook
def wape_por_serie(real, pronostico, mascara):
    error = (np.abs(real - pronostico) * mascara).sum(1)
    total = (real * mascara).sum(1)
    return np.where(total > 0, error / np.where(total > 0, total, 1), np.inf)


def elegir_por_tipo(pron, real, mascara, clases, margen=0.02):
    """Para cada tipo de demanda, el candidato con menor error sumando todas las series de ese tipo."""
    eleccion = np.full(len(clases), 'dueno', dtype=object)
    for c in np.unique(clases):
        filas = clases == c
        if not CANDIDATOS[c] or (real[filas] * mascara[filas]).sum() == 0:
            continue
        error = {k: wape(real[filas], pron[k][filas], mascara[filas]) for k in CANDIDATOS[c] + ['dueno']}
        mejor = min(CANDIDATOS[c], key=error.get)
        if error[mejor] < (1 - margen) * error['dueno']:
            eleccion[filas] = mejor
    return eleccion


def combinar(pron, eleccion):
    """Arma un pronóstico tomando, para cada serie, el modelo elegido."""
    F = pron['dueno'].copy()
    for k, f in pron.items():
        F[eleccion == k] = f[eleccion == k]
    return F


def marcar_por_encargo(pron, eleccion, real, mascara, clases):
    return (wape_por_serie(real, combinar(pron, eleccion), mascara) >= 1) | (clases == 'sin venta')


# celda 45 del notebook
ESCENARIOS = {   # nombre: (margen sobre el precio, parte del costo que se recupera si sobra)
    'Frutas y verduras: margen 30 %, lo que sobra se bota': (0.30, 0.0),
    'Panadería: margen 60 %, lo que sobra se bota': (0.60, 0.0),
    'Panadería: margen 60 %, lo que sobra recupera la mitad del costo': (0.60, 0.5),
}


def razon_critica(margen, recupera):
    cu, co = margen, (1 - margen) * (1 - recupera)
    return cu / (cu + co)


# nuevo (spec 002): claves cortas para pedir un escenario desde la línea de comandos
CLAVES_ESCENARIO = dict(zip(['frutas', 'panaderia', 'panaderia-recupera'], ESCENARIOS))


# celda 46 del notebook
def cantidad_a_producir(pron_futuro, pron_pasado, real_pasado, valido_pasado, rc, min_dias=7):
    """Pronóstico + cuantil rc de los errores pasados de cada serie (si tiene al menos 7 días para medirlos)."""
    errores = np.where(valido_pasado, real_pasado - pron_pasado, np.nan)
    colchon = np.nanquantile(errores, rc, axis=1)
    colchon = np.where((valido_pasado.sum(1) >= min_dias) & ~np.isnan(colchon), colchon, 0.0)
    return np.maximum(pron_futuro + colchon[:, None], 0)
