"""Pruebas de `jornadas/reglas.py` con números a mano (T030, D12, D13)."""
from unittest import TestCase

from jornadas.reglas import propuesta, redondear
from produccion.nucleo import CLAVES_ESCENARIO, ESCENARIOS, razon_critica

PANADERIA = razon_critica(*ESCENARIOS[CLAVES_ESCENARIO["panaderia"]])
FRUTAS = razon_critica(*ESCENARIOS[CLAVES_ESCENARIO["frutas"]])


class PruebaPropuesta(TestCase):
    def test_razones_criticas_de_los_escenarios(self):
        self.assertAlmostEqual(PANADERIA, 0.6)
        self.assertAlmostEqual(FRUTAS, 0.3)

    def test_en_unidades_panaderia_sube_y_frutas_baja(self):
        self.assertEqual(propuesta(12.3, True, PANADERIA), 13.0)
        self.assertEqual(propuesta(12.3, True, FRUTAS), 12.0)

    def test_parte_del_valor_con_un_decimal(self):
        # 12,04 se muestra 12,0: ya es entero y no sube ni baja.
        self.assertEqual(propuesta(12.04, True, PANADERIA), 12.0)
        self.assertEqual(propuesta(12.04, True, FRUTAS), 12.0)
        # 12,96 se muestra 13,0.
        self.assertEqual(propuesta(12.96, True, FRUTAS), 13.0)

    def test_razon_critica_de_un_medio_va_al_mas_cercano_con_la_mitad_hacia_arriba(self):
        self.assertEqual(propuesta(12.5, True, 0.5), 13.0)
        self.assertEqual(propuesta(12.4, True, 0.5), 12.0)

    def test_sin_unidades_queda_con_un_decimal(self):
        self.assertEqual(propuesta(12.3, False, PANADERIA), 12.3)
        self.assertEqual(propuesta(12.34, False, FRUTAS), 12.3)
        self.assertEqual(propuesta(0.25, False, FRUTAS), 0.3)  # la mitad hacia arriba, no al par

    def test_sin_sugerida_no_hay_propuesta(self):
        self.assertIsNone(propuesta(None, True, PANADERIA))
        self.assertIsNone(propuesta(None, False, FRUTAS))

    def test_cero(self):
        self.assertEqual(propuesta(0.0, True, PANADERIA), 0.0)
        self.assertEqual(propuesta(0.04, True, PANADERIA), 0.0)


class PruebaRedondear(TestCase):
    def test_a_la_unidad_con_la_mitad_hacia_arriba(self):
        self.assertEqual(redondear(2.5, True), 3.0)
        self.assertEqual(redondear(3.5, True), 4.0)
        self.assertEqual(redondear(2.49, True), 2.0)

    def test_a_un_decimal_con_la_mitad_hacia_arriba(self):
        self.assertEqual(redondear(0.25, False), 0.3)
        self.assertEqual(redondear(1.15, False), 1.2)
        self.assertEqual(redondear(1.3599999999999999, False), 1.4)

    def test_vacio(self):
        self.assertIsNone(redondear(None, True))
