"""Reglas de la tabla de aprobación (spec 002) con casos inventados, sin datos reales.

Todos los valores de estas pruebas son `ilustrativo`: no salen del motor ni de los datos.
"""
import re
import unittest

from produccion.tabla import COLUMNAS, LIMITE, ResultadoSerie, armar_filas

SUG, DUE, EXP, ORI = COLUMNAS[5], COLUMNAS[6], COLUMNAS[7], COLUMNAS[4]
TERMINOS = ['wape', 'adi', 'cv²', 'cuantil', 'razón crítica', 'boosting', 'holt-winters', 'tsb', 'modelo global']
SIN_ETIQUETA = re.compile(r"(?<![\d,])\d+(?:,\d+)?(?![\d,])(?! \((?:medido|estimado|supuesto|ilustrativo)\))")
QUIEBRE = 'Hace una semana se agotó.'


def serie(producto=1, eleccion='global', pronostico=12.3, cantidad_motor=13.1, venta_dueno=11.0,
          quiebre_ref=False, dias_historia=90, por_encargo=False, problemas=0):
    """Una serie inventada (ilustrativo)."""
    return ResultadoSerie(producto=producto, categoria=5, eleccion=eleccion, pronostico=pronostico,
                          cantidad_motor=cantidad_motor, venta_dueno=venta_dueno, quiebre_ref=quiebre_ref,
                          dias_historia=dias_historia, por_encargo=por_encargo, problemas=problemas)


def una(s, escenario='panaderia'):
    return armar_filas([s], escenario)[0]


class TestReglasUS1(unittest.TestCase):

    def test_columnas_en_orden(self):
        self.assertEqual(list(una(serie()).keys()), COLUMNAS)

    def test_rn002_metodo_del_dueno(self):
        f = una(serie(eleccion='dueno'))
        self.assertEqual(f[ORI], 'método del dueño')
        self.assertEqual(f[SUG], f[DUE])
        self.assertEqual(f[EXP], 'El sistema no mejora lo suficiente en este producto; se sugiere lo mismo que la '
                                 'semana pasada.')

    def test_rn004_historia_insuficiente(self):
        f = una(serie(dias_historia=40))
        self.assertEqual(f[ORI], 'historia insuficiente')
        self.assertEqual(f[SUG], f[DUE])
        self.assertIn('Menos de ocho semanas de ventas', f[EXP])

    def test_rn004_historia_insuficiente_sin_dato_del_dueno(self):
        f = una(serie(dias_historia=40, venta_dueno=None))
        self.assertIsNone(f[SUG])
        self.assertIsNone(f[DUE])
        self.assertIn('Menos de ocho semanas de ventas', f[EXP])
        self.assertIn('Sin venta hace una semana.', f[EXP])

    def test_rn006_direccion_del_ajuste(self):
        self.assertIn('en este producto el pronóstico suele quedarse corto',
                      una(serie(pronostico=12.3, cantidad_motor=13.1))[EXP])
        self.assertIn('en este producto el pronóstico suele pasarse',
                      una(serie(pronostico=12.3, cantidad_motor=11.8))[EXP])
        iguales = una(serie(pronostico=12.34, cantidad_motor=12.31))[EXP]   # ambos se muestran «12,3»
        self.assertNotIn('quedarse corto', iguales)
        self.assertNotIn('pasarse', iguales)
        self.assertIn('Venta esperada 12,3 (estimado), sugerida 12,3 (estimado): cuesta más que falte.', iguales)

    def test_rn006_costo_segun_escenario(self):
        self.assertIn('cuesta más que falte', una(serie(), 'panaderia')[EXP])            # razón crítica 0,60
        self.assertIn('cuesta más que falte', una(serie(), 'panaderia-recupera')[EXP])   # 0,75
        self.assertIn('cuesta más que sobre', una(serie(), 'frutas')[EXP])               # 0,30

    def test_rn006_texto_exacto_motor(self):
        self.assertEqual(una(serie())[EXP],
                         'Venta esperada 12,3 (estimado), sugerida 13,1 (estimado): en este producto el '
                         'pronóstico suele quedarse corto; cuesta más que falte.')

    def test_rn006_largo_terminos_y_etiquetas(self):
        casos = [serie(), serie(eleccion='dueno'), serie(dias_historia=40), serie(venta_dueno=None),
                 serie(dias_historia=40, venta_dueno=None, quiebre_ref=True), serie(quiebre_ref=True),
                 serie(pronostico=12345.6, cantidad_motor=12345.9, quiebre_ref=True)]
        for f in armar_filas(casos, 'frutas'):
            with self.subTest(explicacion=f[EXP]):
                self.assertLessEqual(len(f[EXP]), LIMITE)
                self.assertFalse(any(t in f[EXP].lower() for t in TERMINOS))
                self.assertEqual(SIN_ETIQUETA.findall(f[EXP]), [])

    def test_aviso_sin_dato_del_dueno(self):
        f = una(serie(venta_dueno=None))
        self.assertIsNone(f[DUE])
        self.assertIn('Sin venta hace una semana.', f[EXP])

    def test_aviso_quiebre_solo_si_cabe(self):
        self.assertTrue(una(serie(quiebre_ref=True))[EXP].endswith(QUIEBRE))
        largo = una(serie(pronostico=12345.6, cantidad_motor=12345.9, venta_dueno=None, quiebre_ref=True))
        self.assertNotIn(QUIEBRE, largo[EXP])
        self.assertLessEqual(len(largo[EXP]), LIMITE)

    def test_rn007_un_decimal_y_no_negativas(self):
        f = una(serie(pronostico=0.04, cantidad_motor=0.0, venta_dueno=0.0))
        self.assertEqual(f[SUG], 0.0)               # cero no es vacío
        self.assertEqual(f[DUE], 0.0)
        f = una(serie(cantidad_motor=-3.2))
        self.assertEqual(f[SUG], 0.0)
        f = una(serie(cantidad_motor=13.14, venta_dueno=11.06))
        self.assertEqual((f[SUG], f[DUE]), (13.1, 11.1))

    def test_rn009_decision_vacia(self):
        filas = armar_filas([serie(producto=i) for i in range(5)], 'panaderia')
        self.assertTrue(all(f['Decisión'] is None for f in filas))

    def test_rf002_sin_productos_repetidos(self):
        filas = armar_filas([serie(producto=i) for i in range(5)], 'panaderia')
        productos = [f['Producto'] for f in filas]
        self.assertEqual(len(productos), len(set(productos)))


ENC, PRO = COLUMNAS[2], COLUMNAS[3]
TEXTO_ENCARGO = 'Ventas muy irregulares: producir solo lo encargado.'


class TestPorEncargoUS2(unittest.TestCase):

    def test_rn003_por_encargo(self):
        f = una(serie(por_encargo=True))
        self.assertEqual(f[ENC], 'sí')
        self.assertIsNone(f[SUG])
        self.assertEqual(f[ORI], 'sin sugerencia')
        self.assertEqual(f[EXP], TEXTO_ENCARGO)

    def test_sin_marca_no_es_sin_sugerencia(self):
        casos = [serie(), serie(eleccion='dueno'), serie(dias_historia=40), serie(venta_dueno=None)]
        for f in armar_filas(casos, 'panaderia'):
            self.assertIsNone(f[ENC])
            self.assertNotEqual(f[ORI], 'sin sugerencia')

    def test_por_encargo_se_evalua_antes_que_historia(self):
        f = una(serie(por_encargo=True, dias_historia=40))
        self.assertEqual(f[ORI], 'sin sugerencia')
        self.assertIsNone(f[SUG])


class TestProblemaDeDatosUS3(unittest.TestCase):

    def test_rn005_problema_con_sugerencia(self):
        f = una(serie(problemas=2))
        self.assertEqual(f[PRO], 'Descuento anómalo en 2 días (medido)')
        self.assertEqual(f[ORI], 'motor')
        self.assertEqual(f[SUG], 13.1)
        self.assertTrue(f[EXP].endswith('Revisar datos.'))

    def test_revisar_siempre_cabe(self):
        f = una(serie(pronostico=12345.6, cantidad_motor=12345.9, problemas=1))
        self.assertIn('Revisar datos.', f[EXP])
        self.assertLessEqual(len(f[EXP]), LIMITE)

    def test_prioridad_revisar_antes_que_quiebre(self):
        f = una(serie(pronostico=123.4, cantidad_motor=123.9, problemas=1, quiebre_ref=True))
        self.assertIn('Revisar datos.', f[EXP])
        self.assertNotIn(QUIEBRE, f[EXP])
        self.assertLessEqual(len(f[EXP]), LIMITE)

    def test_por_encargo_con_problema(self):
        f = una(serie(por_encargo=True, problemas=3))
        self.assertEqual(f[ENC], 'sí')
        self.assertEqual(f[PRO], 'Descuento anómalo en 3 días (medido)')
        self.assertIsNone(f[SUG])
        con_unidad = r"(?<![\d,])\d+(?:,\d+)?(?![\d,])(?! (?:días? )?\((?:medido|estimado|supuesto|ilustrativo)\))"
        self.assertEqual(re.findall(con_unidad, f[PRO]), [])          # CA-17: unidad y luego etiqueta

    def test_un_dia_en_singular(self):
        self.assertEqual(una(serie(problemas=1))[PRO], 'Descuento anómalo en 1 día (medido)')

    def test_sin_problema_queda_vacio(self):
        self.assertIsNone(una(serie())[PRO])

    def test_rn010_orden(self):
        casos = [serie(producto=5), serie(producto=4, por_encargo=True), serie(producto=3, problemas=1),
                 serie(producto=2), serie(producto=1, por_encargo=True, problemas=1),
                 serie(producto=0, por_encargo=True)]
        orden = [f['Producto'] for f in armar_filas(casos, 'panaderia')]
        self.assertEqual(orden, [1, 3, 0, 4, 2, 5])


if __name__ == '__main__':
    unittest.main()
