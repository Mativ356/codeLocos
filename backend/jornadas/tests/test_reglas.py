"""Pruebas de `jornadas/reglas.py` con números a mano (T030, D12, D13)."""
from unittest import TestCase

from jornadas.reglas import (CAMBIO, LAS_DOS_IGUAL, NO_SE_PRODUJO, NO_SE_SABE, QUEDO_BIEN, REVISAR_DATOS, SE_AGOTO,
                             SOBRO, SUGERENCIA, acerto, estado, propuesta, redondear, sobro)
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


class PruebaEstado(TestCase):
    """RN-009 con la comparación de RN-008 (T046)."""

    def test_los_cinco_estados(self):
        self.assertEqual(estado(10, 11, True), REVISAR_DATOS)  # se vendió más de lo producido
        self.assertEqual(estado(0, 0, True), NO_SE_PRODUJO)
        self.assertEqual(estado(10, 10, True), SE_AGOTO)
        self.assertEqual(estado(10, 9, True), QUEDO_BIEN)
        self.assertEqual(estado(10, 5, True), SOBRO)

    def test_vender_algo_sin_producir_es_revisar_datos(self):
        self.assertEqual(estado(0, 2, True), REVISAR_DATOS)  # el primero que se cumple

    def test_umbral_del_diez_por_ciento(self):
        self.assertEqual(estado(10.0, 9.0, False), QUEDO_BIEN)  # sobró justo el 10 %
        self.assertEqual(estado(10.0, 8.9, False), SOBRO)  # apenas por encima
        self.assertEqual(estado(20, 18, True), QUEDO_BIEN)
        self.assertEqual(estado(20, 17, True), SOBRO)

    def test_comparacion_con_y_sin_unidades(self):
        # Historia G: 10 producidas y 9,5 vendidas. Con 1 decimal sobró 0,5 y quedó bien.
        self.assertEqual(estado(10, 9.5, False), QUEDO_BIEN)
        self.assertEqual(sobro(10, 9.5, False), 0.5)
        # Si la empresa vende en unidades, 9,5 se compara como 10 (la mitad hacia arriba): se agotó.
        self.assertEqual(estado(10, 9.5, True), SE_AGOTO)
        self.assertEqual(sobro(10, 9.5, True), 0.0)

    def test_redondeo_al_comparar(self):
        self.assertEqual(estado(1.3599999999999999, 1.36, False), SE_AGOTO)
        self.assertEqual(estado(0.04, 0.0, False), NO_SE_PRODUJO)  # 0,04 se compara como 0,0

    def test_sin_lo_producido_no_hay_estado(self):
        self.assertIsNone(estado(None, 3, True))
        self.assertIsNone(sobro(None, 3, True))

    def test_sobro(self):
        self.assertEqual(sobro(10, 7, True), 3.0)
        self.assertEqual(sobro(2.5, 1.25, False), 1.2)  # 2,5 − 1,3
        self.assertIsNone(sobro(5, 6, True))  # revisar datos: no se inventa lo que sobró


class PruebaAcerto(TestCase):
    """RN-010 (T046). La sugerida es la propuesta para aprobar."""

    def test_sin_agotar_acierta_la_mas_cercana(self):
        self.assertEqual(acerto(10, 14, 13, False, True), CAMBIO)
        self.assertEqual(acerto(10, 14, 9, False, True), SUGERENCIA)

    def test_sin_agotar_con_empate(self):
        self.assertEqual(acerto(10, 14, 12, False, True), LAS_DOS_IGUAL)

    def test_agotado_con_lo_aprobado_mayor_acierta_el_cambio(self):
        # Se aprobó más de lo sugerido, se produjo lo aprobado y se vendió todo.
        self.assertEqual(acerto(10, 14, 14, True, True), CAMBIO)

    def test_agotado_con_lo_aprobado_menor_no_se_sabe(self):
        self.assertEqual(acerto(10, 8, 8, True, True), NO_SE_SABE)

    def test_agotado_con_lo_producido_distinto_de_lo_aprobado(self):
        # Se aprobó 14 pero se produjeron y vendieron 12: la sugerida (10) y lo vendido (12)…
        self.assertEqual(acerto(10, 14, 12, True, True), NO_SE_SABE)  # 14 > 12: no se sabe
        # …y si se produjo más de lo aprobado (16) y se vendió todo, las dos quedaron cortas.
        self.assertEqual(acerto(10, 14, 16, True, True), CAMBIO)
        self.assertEqual(acerto(14, 10, 16, True, True), SUGERENCIA)

    def test_sin_propuesta_o_sin_cambio_no_se_calcula(self):
        self.assertIsNone(acerto(None, 5, 4, False, True))
        self.assertIsNone(acerto(10, 10, 4, False, True))
        self.assertIsNone(acerto(10.04, 10.0, 4, False, False))  # iguales al compararlas
