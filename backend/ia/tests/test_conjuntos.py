"""Los conjuntos ilustrativos de la medición están bien armados (spec 005, T002, D10)."""
import json
from collections import Counter
from pathlib import Path

from django.test import SimpleTestCase

from ventas.columnas import DATOS

CONJUNTOS = Path(__file__).resolve().parent.parent / "conjuntos"


def cargar(nombre):
    return json.loads((CONJUNTOS / nombre).read_text(encoding="utf-8"))


class EncabezadosTest(SimpleTestCase):
    def test_forma(self):
        datos = cargar("encabezados.json")
        self.assertIs(datos["ilustrativo"], True)
        juegos = datos["juegos"]
        self.assertGreaterEqual(len(juegos), 15)
        for juego in juegos:
            with self.subTest(juego=juego["nombre"]):
                encabezados = juego["encabezados"]
                self.assertEqual(len(set(encabezados)), len(encabezados))
                self.assertEqual(len(juego["filas"]), 3)
                self.assertEqual(set(juego["correcta"]), set(DATOS))
                asignadas = [c for c in juego["correcta"].values() if c is not None]
                self.assertEqual(len(set(asignadas)), len(asignadas))
                for columna in asignadas + juego.get("personas", []):
                    self.assertIn(columna, encabezados)
                self.assertFalse(set(asignadas) & set(juego.get("personas", [])))
                for obligatorio in ("fecha", "producto"):
                    self.assertIsNotNone(juego["correcta"][obligatorio])


class ProductosTest(SimpleTestCase):
    def test_forma(self):
        datos = cargar("productos.json")
        self.assertIs(datos["ilustrativo"], True)
        rubros = datos["rubros"]
        self.assertEqual(set(rubros), {"panaderia_pasteleria", "frutas_verduras", "comida_preparada",
                                       "carniceria", "flores"})
        todos = [p for productos in rubros.values() for p in productos]
        self.assertGreaterEqual(len(todos), 60)
        for productos in rubros.values():
            nombres = [p["nombre"] for p in productos]
            self.assertEqual(len(set(nombres)), len(nombres))
            for producto in productos:
                self.assertIn(producto["duracion"], ("un_dia", "varios_dias"))
                self.assertTrue(producto["categoria"])
        # Equilibrado: dejar todo en «1 día» acierta la mitad, no casi todo.
        cuentas = Counter(p["duracion"] for p in todos)
        self.assertEqual(cuentas["un_dia"], cuentas["varios_dias"])
