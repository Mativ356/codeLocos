"""Puerta de la spec 002: el motor copiado en `produccion/` debe reproducir las salidas guardadas
de notebook/main.ipynb (celdas 10, 21, 23, 37, 48 y 49, numeradas desde 1).

Compara con los mismos decimales que muestra el notebook. Si falta un archivo de datos, la prueba
FALLA (no se salta). Si falla una sola comparación, no se sigue con la implementación.
"""
import dataclasses
import unittest
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from produccion import cliente_a, tabla
from produccion.nucleo import (ESCENARIOS, cantidad_a_producir, dueno, holt_winters, modelo_global,
                               promedio_4, razon_critica, tsb, wape)

RAIZ = Path(__file__).resolve().parent.parent


# celda 46 del notebook: copiadas aquí solo para verificar (no son parte del producto)
def simular(q, d, valido, margen, recupera):
    """Resultado de producir q cuando la demanda fue d, contando solo los días válidos."""
    q, d = q[valido], d[valido]
    vendido = np.minimum(q, d)
    sobra, falta = q - vendido, d - vendido
    ganancia = margen * vendido.sum() - (1 - margen) * (1 - recupera) * sobra.sum()
    return {'merma (% de lo producido)': sobra.sum() / q.sum() * 100,
            'demanda no atendida (%)': falta.sum() / d.sum() * 100,
            'ganancia (% de la ideal)': ganancia / (margen * d.sum()) * 100}


POLITICAS = ['Dueño: repetir la semana pasada', 'Pronóstico del agente', 'Pronóstico + colchón según costos']


def comparar_politicas(F_dueno, F_modelo, F_modelo_pasado, real_pasado, valido_pasado, real, valido):
    filas = {}
    for esc, (margen, recupera) in ESCENARIOS.items():
        q_colchon = cantidad_a_producir(F_modelo, F_modelo_pasado, real_pasado, valido_pasado, razon_critica(margen, recupera))
        for nombre, q in zip(POLITICAS, [F_dueno, F_modelo, q_colchon]):
            filas[(esc, nombre)] = simular(q, real, valido, margen, recupera)
    return pd.DataFrame(filas).T


class TestCaracterizacion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            cls.c = cliente_a.correr_motor(RAIZ)
        except FileNotFoundError as e:
            raise AssertionError(f'La puerta no se puede pasar sin datos: {e}') from e
        c = cls.c
        cls.real_final = c.venta[:, c.D_TRAIN:]
        cls.valido_final = c.ok[:, c.D_TRAIN:]

    def test_celda_10_dimensiones(self):
        self.assertEqual(self.c.venta.shape, (2481, 97))
        self.assertEqual(self.c.D_TRAIN, 90)

    def test_celda_21_tipos_de_demanda(self):
        conteo = pd.Series(self.c.clase_a).value_counts().to_dict()
        self.assertEqual(conteo, {'pareja': 2203, 'errática': 194, 'intermitente': 60, 'esporádica': 24})

    def test_celda_23_quiebres_y_demanda_escondida(self):
        c = self.c
        self.assertEqual(f'{1 - c.ok[:, :90].mean():.1%}', '45.2%')
        self.assertEqual(f'{c.demanda[:, :90].sum() / c.venta[:, :90].sum() - 1:.1%}', '27.5%')

    def test_celda_48_wape_prueba_final(self):
        c, r, v = self.c, self.real_final, self.valido_final
        obtenido = {k: round(wape(r, f, v), 3) for k, f in c.pron_final.items()}
        obtenido['agente'] = round(wape(r, c.F_final, v), 3)
        esperado = {'dueno': 0.389, 'agente': 0.282, 'global': 0.282, 'holt_winters': 0.338,
                    'tsb': 0.339, 'prom4': 0.367}
        self.assertEqual(obtenido, esperado)
        mejora = 1 - wape(r, c.F_final, v) / wape(r, c.pron_final['dueno'], v)
        self.assertEqual(round(mejora, 3), 0.275)

    def test_celda_48_eleccion_y_por_encargo(self):
        c = self.c
        self.assertTrue((c.eleccion_final == 'global').all())
        conteo = pd.Series(c.clase_final).value_counts().to_dict()
        self.assertEqual(conteo, {'pareja': 2202, 'errática': 208, 'intermitente': 39, 'esporádica': 32})
        self.assertEqual(int(c.encargo_final.sum()), 36)

    def test_celda_49_cantidad_segun_costos(self):
        c = self.c
        t = comparar_politicas(c.pron_final['dueno'], c.F_final, c.F_sel, c.real_sel, c.valido_sel,
                               self.real_final, self.valido_final).round(1)
        esperado = {  # (merma, no atendida, ganancia) por escenario, en el orden de ESCENARIOS
            POLITICAS[0]: [(19.4, 19.6, 35.3), (19.4, 19.6, 67.5), (19.4, 19.6, 74.0)],
            POLITICAS[1]: [(15.4, 12.2, 50.4), (15.4, 12.2, 77.1), (15.4, 12.2, 82.4)],
            POLITICAS[2]: [(8.0, 24.3, 60.3), (15.1, 12.4, 77.2), (20.1, 8.1, 84.2)],
        }
        for pol, filas in esperado.items():
            for esc, valores in zip(ESCENARIOS, filas):
                with self.subTest(escenario=esc, politica=pol):
                    self.assertEqual(tuple(t.loc[(esc, pol)].tolist()), valores)

    def test_celda_37_ningun_modelo_mira_el_futuro(self):
        c = self.c
        demanda, venta = c.demanda, c.venta
        n, D = venta.shape
        t0 = 50
        alterada = demanda.copy()
        alterada[:, t0:] = np.random.default_rng(1).random((n, D - t0)) * 100
        venta_alterada = venta.copy()
        venta_alterada[:, t0:] = alterada[:, t0:]
        extras_prueba = {'feriado': c.extras_a['feriado'], 'promo': c.extras_a['promo']}
        pruebas = {
            'dueno': (dueno(venta, t0, t0 + 1), dueno(venta_alterada, t0, t0 + 1)),
            'prom4': (promedio_4(demanda, t0, t0 + 1), promedio_4(alterada, t0, t0 + 1)),
            'holt_winters': (holt_winters(demanda, t0, t0 + 1), holt_winters(alterada, t0, t0 + 1)),
            'tsb': (tsb(demanda, t0, t0 + 1), tsb(alterada, t0, t0 + 1)),
            'global': (modelo_global(demanda, t0, t0 + 1, c.dia_semana, extras_prueba),
                       modelo_global(alterada, t0, t0 + 1, c.dia_semana, extras_prueba)),
        }
        for nombre, (a, b) in pruebas.items():
            with self.subTest(modelo=nombre):
                self.assertTrue(np.allclose(a, b))

    def test_tabla_no_mira_el_futuro(self):
        """RN-001 (T024): alterar todo lo registrado desde el día d no cambia la tabla del día d."""
        c, j = self.c, 3
        t = c.D_TRAIN + j
        rng = np.random.default_rng(2)
        venta, demanda, ok = c.venta.copy(), c.demanda.copy(), c.ok.copy()
        venta[:, t:] = rng.random(venta[:, t:].shape) * 100
        demanda[:, t:] = venta[:, t:]
        ok[:, t:] = ~ok[:, t:]
        D = venta.shape[1]
        quiebres_7d = np.full(venta.shape, np.nan)               # celda 39, con el stock alterado
        for k in range(7, D):
            quiebres_7d[:, k] = (~ok[:, k - 7:k]).mean(1)
        extras = dict(c.extras_a, quiebres_7d=quiebres_7d)
        pron_final, F_final = cliente_a.prueba_final(demanda, venta, c.D_TRAIN, D, extras, c.dia_semana,
                                                     c.categoria_a, c.eleccion_final)
        alterada = dataclasses.replace(c, venta=venta, demanda=demanda, ok=ok, extras_a=extras,
                                       pron_final=pron_final, F_final=F_final)
        dia = tabla.PRIMER_DIA + timedelta(days=j)
        for tienda in c.tiendas:
            with self.subTest(tienda=tienda):
                antes = tabla.armar_filas(tabla.extraer(c, tienda, dia, 'panaderia'), 'panaderia')
                despues = tabla.armar_filas(tabla.extraer(alterada, tienda, dia, 'panaderia'), 'panaderia')
                self.assertEqual(antes, despues)


if __name__ == '__main__':
    unittest.main()
