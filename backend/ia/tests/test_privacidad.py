"""Filtro de datos de personas (spec 005, D4, RN-004)."""
from django.test import SimpleTestCase

from ia.privacidad import columnas_de_personas, motivo_de


class MotivoTest(SimpleTestCase):
    def test_rut(self):
        for valor in ("12.345.678-9", "12345678-9", "9.876.543-K", "9876543-k", " 7654321-0 "):
            with self.subTest(valor=valor):
                self.assertEqual(motivo_de(valor), "rut")

    def test_correo(self):
        for valor in ("ana@correo.cl", "juan.perez+compras@empresa.com"):
            with self.subTest(valor=valor):
                self.assertEqual(motivo_de(valor), "correo")

    def test_telefono(self):
        for valor in ("+56 9 1234 5678", "+56912345678", "912345678", "9 8765 4321", "(+56) 2 2345 6789"):
            with self.subTest(valor=valor):
                self.assertEqual(motivo_de(valor), "telefono")

    def test_no_son_de_personas(self):
        for valor in ("1500", "12.990", "3,5", "2024-06-25", "Marraqueta", "Local Centro", "123456789",
                      "45", "0", "12345", "SKU-1234-5"):
            with self.subTest(valor=valor):
                self.assertIsNone(motivo_de(valor))


class ColumnasTest(SimpleTestCase):
    def test_marca_rut_correo_y_telefono(self):
        columnas = ["Fecha", "RUT Cliente", "Producto", "Cantidad", "Correo", "Fono", "Precio"]
        filas = [
            ["2024-06-25", "12.345.678-9", "Marraqueta", 30, "ana@correo.cl", "+56 9 1234 5678", 1500],
            ["2024-06-25", "9876543-K", "Hallulla", 12.5, "luis@correo.cl", "987654321", 1290],
            ["2024-06-26", "11111111-1", "Dobladita", 4, "", "", 12990],
        ]
        self.assertEqual(columnas_de_personas(columnas, filas), [
            {"columna": "RUT Cliente", "motivo": "rut"},
            {"columna": "Correo", "motivo": "correo"},
            {"columna": "Fono", "motivo": "telefono"},
        ])

    def test_precios_y_cantidades_no_se_marcan(self):
        columnas = ["Precio", "Cantidad", "Código"]
        filas = [[1500, 30, "912"], [12990, 4, "1234"], [990, 12.5, "77"]] * 10
        self.assertEqual(columnas_de_personas(columnas, filas), [])

    def test_mas_de_la_mitad(self):
        # Dos de cuatro no es más de la mitad; tres de cuatro sí.
        mitad = [["12.345.678-9"], ["9876543-K"], ["Ana"], ["Luis"]]
        self.assertEqual(columnas_de_personas(["Cliente"], mitad), [])
        mayoria = [["12.345.678-9"], ["9876543-K"], ["11111111-1"], ["Luis"]]
        self.assertEqual(columnas_de_personas(["Cliente"], mayoria),
                         [{"columna": "Cliente", "motivo": "rut"}])

    def test_solo_mira_los_primeros_20_con_texto(self):
        # Vacíos no cuentan; después de 20 valores con texto no se mira más.
        filas = [[""]] * 5 + [["12.345.678-9"]] * 20 + [["Ana"]] * 100
        self.assertEqual(columnas_de_personas(["Cliente"], filas),
                         [{"columna": "Cliente", "motivo": "rut"}])

    def test_filas_cortas_y_columnas_vacias(self):
        self.assertEqual(columnas_de_personas(["A", "B"], [["x"], ["y"]]), [])
        self.assertEqual(columnas_de_personas(["A"], []), [])
