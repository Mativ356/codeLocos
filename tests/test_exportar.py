"""Formato del archivo exportado (contracts/tabla-csv.md). Datos inventados (ilustrativo)."""
import csv
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from produccion.exportar import armar_encabezado, exportar
from produccion.tabla import COLUMNAS

CLAVES = ['Tienda', 'Día a producir', 'Ventas usadas hasta', 'Modelo entrenado con datos hasta', 'Supuesto',
          'Escenario de costos (supuesto)', 'Generada el', 'Unidades', 'Cómo decidir']


class TestExportar(unittest.TestCase):

    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp())
        fila = dict(zip(COLUMNAS, [768, 5, None, 'Descuento anómalo; "raro"', 'motor', 1.4, 0.0,
                                   'Venta esperada 1,2 (estimado), sugerida 1,4 (estimado): cuesta más que falte.',
                                   None]))
        encabezado = armar_encabezado(57, date(2024, 6, 26), 'panaderia', datetime(2026, 12, 7, 18, 5))
        self.ruta = exportar([fila], encabezado, self.carpeta, 57, date(2024, 6, 26))
        self.bytes = self.ruta.read_bytes()
        self.filas = list(csv.reader(self.bytes.decode('utf-8-sig').splitlines(), delimiter=';'))

    def test_nombre_y_bom(self):
        self.assertEqual(self.ruta.name, 'tabla_57_2024-06-26.csv')
        self.assertTrue(self.bytes.startswith(b'\xef\xbb\xbf'))

    def test_encabezado_de_nueve_filas(self):
        self.assertEqual([f[0] for f in self.filas[:9]], CLAVES)
        valores = dict(f[:2] for f in self.filas[:9])
        self.assertEqual(valores['Supuesto'],
                         'El feriado, la promoción y el descuento del día se conocen de antemano.')
        self.assertEqual(valores['Ventas usadas hasta'], '2024-06-25')
        self.assertEqual(valores['Modelo entrenado con datos hasta'], '2024-06-25')
        self.assertEqual(valores['Escenario de costos (supuesto)'], 'Panadería: margen 60 %, lo que sobra se bota')
        self.assertEqual(self.filas[9], [])

    def test_titulos_y_etiquetas(self):
        self.assertEqual(self.filas[10], COLUMNAS)
        self.assertIn('estimado', self.filas[10][5])
        self.assertIn('medido', self.filas[10][6])

    def test_coma_decimal_y_vacios(self):
        fila = self.filas[11]
        self.assertEqual(fila[5], '1,4')
        self.assertEqual(fila[6], '0,0')
        self.assertEqual(fila[2], '')
        self.assertEqual(fila[8], '')

    def test_texto_con_punto_y_coma_y_comillas(self):
        self.assertEqual(self.filas[11][3], 'Descuento anómalo; "raro"')


if __name__ == '__main__':
    unittest.main()
