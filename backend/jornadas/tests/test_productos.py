"""Vistas de productos (contracts/api.md, «Productos», T035, RF-017, RF-018, RF-041)."""
from datetime import date, timedelta

from django.test import TestCase, override_settings

from jornadas.models import Corrida
from justo.pruebas import ConMediaTemporal, confirmar_y_aprender, crear_cuenta, csv_ventas, subir_historia
from ventas.models import Producto

INICIO = date(2024, 4, 1)


def dia(i):
    return (INICIO + timedelta(days=i)).isoformat()


def historia_dos_locales():
    """20 días en dos locales.

    - pan (cat. A): 0 los 5 primeros días, después 2 al día en Centro: primera venta el día 5.
    - queque (cat. A): 1 al día en Centro y 2 en Norte.
    - torta (cat. B): 0 todos los días.
    """
    filas = []
    for i in range(20):
        filas.append([dia(i), "Centro", "pan", "A", 0 if i < 5 else 2])
        filas.append([dia(i), "Centro", "queque", "A", 1])
        filas.append([dia(i), "Norte", "queque", "A", 2])
        filas.append([dia(i), "Centro", "torta", "B", 0])
    return csv_ventas(filas)


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class BaseProductos(ConMediaTemporal, TestCase):
    def setUp(self):
        self.usuario, self.empresa, self.cliente = crear_cuenta(locales=("Centro", "Norte"))
        revision = subir_historia(self.cliente, historia_dos_locales())
        self.assertEqual(revision.json()["veredicto"], "aprobado_con_observaciones", revision.json())

    def ids(self, *nombres):
        return [Producto.objects.get(empresa=self.empresa, nombre=n).id for n in nombres]

    def lista(self):
        r = self.cliente.get("/api/productos")
        self.assertEqual(r.status_code, 200)
        return r.json()

    def por_nombre(self, datos):
        return {p["nombre"]: p for p in datos["productos"]}

    def patch(self, cuerpo, cliente=None):
        return (cliente or self.cliente).patch("/api/productos", cuerpo, format="json")


class ListaTest(BaseProductos):
    def test_venta_media_desde_la_primera_venta_en_todos_los_locales(self):
        productos = self.por_nombre(self.lista())
        # pan: 15 días con 2 = 30, desde el día 5 hasta el 19 (15 días).
        self.assertEqual(productos["pan"]["venta_media"], {"valor": 2.0, "etiqueta": "medido"})
        # queque: 1 + 2 al día en los dos locales.
        self.assertEqual(productos["queque"]["venta_media"], {"valor": 3.0, "etiqueta": "medido"})
        # torta: nunca vendió más que 0.
        self.assertEqual(productos["torta"]["venta_media"], {"valor": 0.0, "etiqueta": "medido"})

    def test_todos_parten_en_un_dia_como_propuesta(self):
        datos = self.lista()
        self.assertEqual([p["nombre"] for p in datos["productos"]], ["pan", "queque", "torta"])
        pan = self.por_nombre(datos)["pan"]
        self.assertEqual(pan["categoria"], "A")
        self.assertEqual(pan["duracion"], "un_dia")
        self.assertTrue(pan["duracion_propuesta"])
        self.assertTrue(pan["se_vende"])
        self.assertFalse(pan["nuevo"])
        self.assertEqual(datos["conteo"], {"todos": 3, "varios_dias": 0, "no_se_venden": 0, "propuestas": 3})
        self.assertFalse(datos["confirmados"])
        self.assertEqual(datos["etiquetas"]["conteo.todos"], "medido")


class CambiarTest(BaseProductos):
    def test_por_ids(self):
        r = self.patch({"ids": self.ids("pan", "torta"), "duracion": "varios_dias"})
        self.assertEqual(r.status_code, 200, r.content)
        productos = self.por_nombre(r.json())
        self.assertEqual(productos["pan"]["duracion"], "varios_dias")
        self.assertEqual(productos["torta"]["duracion"], "varios_dias")
        self.assertEqual(productos["queque"]["duracion"], "un_dia")
        self.assertTrue(productos["pan"]["duracion_propuesta"])  # sigue en propuesta hasta confirmar
        self.assertEqual(r.json()["conteo"]["varios_dias"], 2)

    def test_por_categoria(self):
        r = self.patch({"categoria": "A", "se_vende": False})
        self.assertEqual(r.status_code, 200, r.content)
        productos = self.por_nombre(r.json())
        self.assertFalse(productos["pan"]["se_vende"])
        self.assertFalse(productos["queque"]["se_vende"])
        self.assertTrue(productos["torta"]["se_vende"])
        self.assertEqual(r.json()["conteo"]["no_se_venden"], 2)

    def test_duracion_y_se_vende_a_la_vez(self):
        self.patch({"ids": self.ids("torta"), "duracion": "varios_dias", "se_vende": False})
        torta = Producto.objects.get(nombre="torta")
        self.assertEqual((torta.duracion, torta.se_vende), ("varios_dias", False))

    def test_datos_invalidos(self):
        casos = [
            {"duracion": "varios_dias"},  # ni ids ni categoría
            {"ids": self.ids("pan"), "categoria": "A", "duracion": "varios_dias"},  # los dos
            {"ids": self.ids("pan")},  # nada que cambiar
            {"ids": self.ids("pan"), "duracion": "una_semana"},
            {"ids": [], "duracion": "varios_dias"},
            {"categoria": "Z", "duracion": "varios_dias"},  # categoría sin productos
        ]
        for cuerpo in casos:
            with self.subTest(cuerpo=cuerpo):
                r = self.patch(cuerpo)
                self.assertEqual(r.status_code, 400, r.content)
                self.assertEqual(r.json()["error"], "datos_invalidos")
        self.assertFalse(Producto.objects.filter(duracion="varios_dias").exists())

    def test_producto_de_otra_empresa(self):
        _, otra, otro = crear_cuenta(correo="otra@ejemplo.cl")
        r = self.patch({"ids": self.ids("pan"), "duracion": "varios_dias"}, cliente=otro)
        self.assertEqual(r.status_code, 404)
        # Con un id ajeno mezclado con uno propio, tampoco cambia nada (RF-047).
        propio = Producto.objects.create(empresa=otra, nombre="mio")
        r = self.patch({"ids": [propio.id, *self.ids("pan")], "duracion": "varios_dias"}, cliente=otro)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["error"], "no_existe")
        self.assertFalse(Producto.objects.filter(duracion="varios_dias").exists())


class ConfirmadosTest(BaseProductos):
    def test_un_producto_confirmado_no_se_cambia(self):
        r = confirmar_y_aprender(self, self.cliente)
        self.assertEqual(r.status_code, 202, r.content)
        r = self.patch({"ids": self.ids("pan"), "duracion": "varios_dias"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "producto_confirmado")
        self.assertEqual(r.json()["productos"], [{"id": self.ids("pan")[0], "nombre": "pan"}])
        r = self.patch({"categoria": "A", "se_vende": False})
        self.assertEqual(r.json()["error"], "producto_confirmado")
        self.assertFalse(Producto.objects.filter(duracion="varios_dias").exists())
        self.assertFalse(Producto.objects.filter(se_vende=False).exists())

    def test_con_uno_confirmado_en_la_lista_no_cambia_ninguno(self):
        Producto.objects.filter(nombre="pan").update(confirmado=True)
        r = self.patch({"ids": self.ids("pan", "queque"), "duracion": "varios_dias"})
        self.assertEqual(r.status_code, 409)
        self.assertFalse(Producto.objects.filter(duracion="varios_dias").exists())

    def test_confirmar_lanza_la_corrida_solo_la_primera_vez(self):
        r = confirmar_y_aprender(self, self.cliente)
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.json()["corrida"]["estado"], "en_cola")  # al responder, todavía en cola
        self.assertEqual(Corrida.objects.get().estado, "listo")
        datos = self.lista()
        self.assertTrue(datos["confirmados"])
        self.assertEqual(datos["conteo"]["propuestas"], 0)
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "aprobar")

        # Ya hay producción: confirmar otra vez no aprende de nuevo.
        r = confirmar_y_aprender(self, self.cliente)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Corrida.objects.count(), 1)

    def test_un_producto_nuevo_queda_en_propuesta(self):
        confirmar_y_aprender(self, self.cliente)
        # Como los que llegan en un cierre (RF-041).
        Producto.objects.create(empresa=self.empresa, nombre="berlin", categoria="B")
        datos = self.lista()
        berlin = self.por_nombre(datos)["berlin"]
        self.assertTrue(berlin["nuevo"])
        self.assertTrue(berlin["duracion_propuesta"])
        self.assertFalse(self.por_nombre(datos)["pan"]["nuevo"])
        self.assertFalse(datos["confirmados"])
        # Por categoría se cambian las propuestas de la categoría, no la torta confirmada.
        r = self.patch({"categoria": "B", "duracion": "varios_dias"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.por_nombre(r.json())["berlin"]["duracion"], "varios_dias")
        self.assertEqual(self.por_nombre(r.json())["torta"]["duracion"], "un_dia")

    def test_la_empresa_queda_bloqueada(self):
        confirmar_y_aprender(self, self.cliente)
        self.assertFalse(self.cliente.get("/api/empresa").json()["editable"])
