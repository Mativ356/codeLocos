"""Pruebas del motor genérico (spec 003, research D10).

Todas usan datos reales de FreshRetailNet. Si falta un archivo de datos, la prueba FALLA (no se
salta). La puerta es TestIgualdad: con FreshRetailNet el motor genérico debe dar exactamente lo
mismo que el cliente A (RN-002, SC-001).
"""
import unittest
import warnings
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import preparar_ejemplo
from produccion import cliente_a, generico

RAIZ = Path(__file__).resolve().parent.parent
HOY = date(2024, 6, 25)
MANANA = pd.Timestamp(2024, 6, 26)


@lru_cache(maxsize=None)
def datos():
    try:
        return cliente_a.cargar(RAIZ)
    except FileNotFoundError as e:
        raise AssertionError(f'Las pruebas del motor genérico no se pueden correr sin datos: {e}') from e


@lru_cache(maxsize=None)
def empresa():
    """Las 40 tiendas hasta hoy, con todas las columnas, y lo planificado para mañana."""
    return preparar_ejemplo.tabla_freshretailnet(RAIZ, HOY, datos())


def tienda(columnas=('fecha', 'local', 'producto', 'categoria', 'cantidad'), cual=0):
    """La tabla de una tienda de la muestra (la primera, por defecto), con las columnas pedidas."""
    tabla, _ = empresa()
    local = datos().tiendas[cual]
    return tabla.loc[tabla['local'] == local, list(columnas)].reset_index(drop=True)


def sin_avisos(funcion, *args, **kwargs):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)      # el notebook también los silencia
        return funcion(*args, **kwargs)


class TestIgualdad(unittest.TestCase):
    """T006 a T008 (y T017): el genérico con FreshRetailNet reproduce al cliente A."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.a = sin_avisos(cliente_a.correr_motor, RAIZ)
        except FileNotFoundError as e:
            raise AssertionError(f'La puerta no se puede pasar sin datos: {e}') from e
        tabla, manana = empresa()
        cls.m = generico.armar_matrices(tabla, manana)
        cls.g = sin_avisos(generico.correr_motor, cls.m)

    def test_dimensiones(self):
        self.assertEqual(self.m.D, 90)
        self.assertEqual(self.m.venta.shape, (2481, 91))
        self.assertEqual(self.m.manana, MANANA)
        self.assertEqual(self.m.ceros_asumidos, 0)

    def test_orden_de_las_series(self):
        np.testing.assert_array_equal(self.m.series[['local', 'producto']].to_numpy(),
                                      self.a.series[['store_id', 'product_id']].to_numpy())

    def test_clases_eleccion_y_encargo(self):
        c = self.g.corrida
        np.testing.assert_array_equal(c.clase_a, self.a.clase_a)
        np.testing.assert_array_equal(c.clase_final, self.a.clase_final)
        np.testing.assert_array_equal(c.eleccion_final, self.a.eleccion_final)
        np.testing.assert_array_equal(c.encargo_final, self.a.encargo_final)
        np.testing.assert_array_equal(c.F_sel, self.a.F_sel)

    def test_pronostico_de_manana_igual_al_primer_dia(self):
        """PUERTA (T008, SC-001)."""
        np.testing.assert_array_equal(self.g.corrida.F_final[:, 0], self.a.F_final[:, 0])
        for k in self.a.pron_final:
            np.testing.assert_array_equal(self.g.corrida.pron_final[k][:, 0], self.a.pron_final[k][:, 0], err_msg=k)


class TestEntrada(unittest.TestCase):
    """T009: cada error de contracts/modulo.md, con filas reales."""

    @classmethod
    def setUpClass(cls):
        cls.tabla = tienda()

    def error(self, tabla, escenario='panaderia'):
        with self.assertRaises(ValueError) as cm:
            generico.validar(tabla, escenario)
        return str(cm.exception)

    def test_tabla_valida(self):
        generico.validar(self.tabla, 'panaderia')

    def test_falta_columna_obligatoria(self):
        for c in generico.OBLIGATORIAS:
            self.assertIn(c, self.error(self.tabla.drop(columns=c)))

    def test_valores_vacios(self):
        t = self.tabla.copy()
        t['cantidad'] = t['cantidad'].astype(object)
        t.loc[3, 'cantidad'] = None
        self.assertIn('vacíos', self.error(t))

    def test_fecha_que_no_se_lee(self):
        t = self.tabla.copy()
        t['fecha'] = t['fecha'].dt.strftime('%Y-%m-%d').astype(object)
        generico.validar(t, 'panaderia')                     # el texto AAAA-MM-DD se acepta
        t.loc[5, 'fecha'] = 'mañana'
        self.assertIn('fechas', self.error(t))

    def test_cantidad_negativa(self):
        t = self.tabla.copy()
        t.loc[0, 'cantidad'] = -1
        self.assertIn('negativas', self.error(t))

    def test_cantidad_no_numerica(self):
        t = self.tabla.copy()
        t['cantidad'] = t['cantidad'].astype(object)
        t.loc[0, 'cantidad'] = 'diez'
        self.assertIn('números', self.error(t))

    def test_filas_repetidas(self):
        t = pd.concat([self.tabla, self.tabla.iloc[[7]]], ignore_index=True)
        self.assertIn('repetidas', self.error(t))

    def test_escenario_desconocido(self):
        self.assertIn('Escenario', self.error(self.tabla, 'pasteleria'))


if __name__ == '__main__':
    unittest.main()
