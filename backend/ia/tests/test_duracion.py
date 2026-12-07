"""Historia B: la IA propone la duración de cada producto (spec 005, T012). Sin red."""
import json
from datetime import date, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from ia import duracion as ia_duracion
from ia.proveedor import ErrorProveedor
from ia.tests.falso import Transporte, con_ia
from justo.pruebas import ConMediaTemporal, confirmar_y_aprender, crear_cuenta, csv_ventas
from ventas.middleware import LimpiezaOriginales
from ventas.models import Producto

PANADERIA = {"Marraqueta": "Pan", "Hallulla": "Pan", "Torta de mil hojas": "Tortas"}


def historia(productos: dict, dias=20):
    inicio = date(2024, 4, 1)
    filas = [[(inicio + timedelta(days=d)).isoformat(), "768", nombre, categoria, "5"]
             for d in range(dias) for nombre, categoria in productos.items()]
    return csv_ventas(filas)


def responder_duraciones(tabla: dict):
    """Responde, para cada nombre mandado que esté en `tabla`, su duración."""
    def responder(cuerpo):
        mandado = json.loads(cuerpo["messages"][1]["content"])
        return {"duraciones": {p["nombre"]: tabla[p["nombre"]] for p in mandado["productos"]
                               if p["nombre"] in tabla}}
    return responder


class BaseDuracion(ConMediaTemporal, TestCase):
    def setUp(self):
        LimpiezaOriginales.reiniciar()
        self.usuario, self.empresa, self.cliente = crear_cuenta()

    def subir_y_revisar(self, contenido):
        subida = self.cliente.post("/api/ventas/archivos",
                                   {"archivo": SimpleUploadedFile("ventas.csv", contenido)}, format="multipart")
        self.assertEqual(subida.status_code, 201, subida.content)
        datos = subida.json()
        revision = self.cliente.post(f"/api/ventas/archivos/{datos['id']}/revision",
                                     {"asignacion": datos["columnas_propuestas"]}, format="json")
        self.assertEqual(revision.status_code, 200, revision.content)
        return revision.json()

    def productos(self):
        return {p["nombre"]: p for p in self.cliente.get("/api/productos").json()["productos"]}


@con_ia(IA_PARTES=["duracion"])
class DuracionTest(BaseDuracion):
    def test_panaderia(self):
        tabla = {"Marraqueta": "un_dia", "Hallulla": "un_dia", "Torta de mil hojas": "varios_dias"}
        with Transporte(siempre=responder_duraciones(tabla)) as t:
            self.subir_y_revisar(historia(PANADERIA))
        productos = self.productos()
        for nombre, duracion in tabla.items():
            with self.subTest(nombre):
                self.assertEqual(productos[nombre]["duracion"], duracion)
                self.assertEqual(productos[nombre]["duracion_origen"], "ia")
                self.assertIs(productos[nombre]["duracion_propuesta"], True)
        # Lo mandado: el rubro y nombre y categoría de cada producto, nada más.
        self.assertEqual(len(t.cuerpos), 1)
        mandado = t.mensajes()
        self.assertEqual(set(mandado), {"rubro", "productos"})
        self.assertEqual(mandado["rubro"], "Panadería y pastelería")
        self.assertEqual(mandado["productos"], [
            {"nombre": "Hallulla", "categoria": "Pan"},
            {"nombre": "Marraqueta", "categoria": "Pan"},
            {"nombre": "Torta de mil hojas", "categoria": "Tortas"},
        ])
        texto = t.cuerpos[0]["messages"][1]["content"]
        for ajeno in ("768", "2024", "La Espiga", "catalina"):
            self.assertNotIn(ajeno, texto)

    @con_ia(IA_PARTES=["duracion"], IA_TANDA=2)
    def test_una_tanda_que_falla_deja_esos_en_regla(self):
        productos = {f"Producto {i}": "Pan" for i in range(1, 6)}  # 3 tandas: 1-2, 3-4, 5

        def responder(cuerpo):
            nombres = [p["nombre"] for p in json.loads(cuerpo["messages"][1]["content"])["productos"]]
            if "Producto 3" in nombres:
                return ErrorProveedor("tiempo agotado")
            return {"duraciones": {n: "varios_dias" for n in nombres}}

        with Transporte(siempre=responder) as t:
            self.subir_y_revisar(historia(productos))
        lista = self.productos()
        for nombre in ("Producto 1", "Producto 2", "Producto 5"):
            self.assertEqual((lista[nombre]["duracion"], lista[nombre]["duracion_origen"]),
                             ("varios_dias", "ia"), nombre)
        for nombre in ("Producto 3", "Producto 4"):
            self.assertEqual((lista[nombre]["duracion"], lista[nombre]["duracion_origen"]),
                             ("un_dia", "regla"), nombre)
        # 3 tandas; la que falla prueba también el respaldo.
        self.assertEqual(len(t.cuerpos), 4)

    def test_nombre_distinto_no_se_usa(self):
        respuesta = {"duraciones": {"marraqueta": "varios_dias", "Hallulla ": "varios_dias",
                                    "Torta de mil hojas": "varios_dias", "Hallulla": "un_rato"}}
        with Transporte(siempre=respuesta):
            self.subir_y_revisar(historia(PANADERIA))
        lista = self.productos()
        self.assertEqual((lista["Marraqueta"]["duracion"], lista["Marraqueta"]["duracion_origen"]),
                         ("un_dia", "regla"))
        self.assertEqual((lista["Hallulla"]["duracion"], lista["Hallulla"]["duracion_origen"]),
                         ("un_dia", "regla"))
        self.assertEqual(lista["Torta de mil hojas"]["duracion_origen"], "ia")

    def test_la_ia_no_confirma_y_confirmar_sigue_igual(self):
        tabla = {"Marraqueta": "un_dia", "Hallulla": "un_dia", "Torta de mil hojas": "varios_dias"}
        with Transporte(siempre=responder_duraciones(tabla)):
            self.subir_y_revisar(historia(PANADERIA))
        self.assertFalse(Producto.objects.filter(empresa=self.empresa, confirmado=True).exists())
        torta = Producto.objects.get(empresa=self.empresa, nombre="Torta de mil hojas")
        # La persona la cambia: deja de ser una propuesta de la IA.
        cambio = self.cliente.patch("/api/productos", {"ids": [torta.id], "duracion": "un_dia"}, format="json")
        self.assertEqual(cambio.status_code, 200, cambio.content)
        torta.refresh_from_db()
        self.assertEqual((torta.duracion, torta.duracion_origen, torta.confirmado), ("un_dia", "persona", False))
        with self.settings(IA_PARTES=[]):
            confirmar = confirmar_y_aprender(self, self.cliente)
        self.assertIn(confirmar.status_code, (200, 201, 202), confirmar.content)
        self.assertFalse(Producto.objects.filter(empresa=self.empresa, confirmado=False).exists())

    def test_rechazado_no_pide_duracion(self):
        with Transporte() as t:
            self.subir_y_revisar(historia(PANADERIA, dias=5))
        self.assertEqual(t.cuerpos, [])


class SinIaTest(BaseDuracion):
    def test_sin_ia_todo_en_un_dia_por_la_regla(self):
        with Transporte() as t:
            self.subir_y_revisar(historia(PANADERIA))
        self.assertEqual(t.cuerpos, [])
        for producto in self.productos().values():
            self.assertEqual((producto["duracion"], producto["duracion_origen"]), ("un_dia", "regla"))


@con_ia(IA_TANDA=40)
class TandasTest(SimpleTestCase):
    def test_tandas(self):
        productos = [{"nombre": str(i), "categoria": ""} for i in range(95)]
        self.assertEqual([len(t) for t in ia_duracion.tandas(productos, 40)], [40, 40, 15])

    def test_categoria_vacia_va_como_null(self):
        with Transporte({"duraciones": {"Pan": "un_dia"}}) as t:
            resultado = ia_duracion.proponer("panaderia_pasteleria", [{"nombre": "Pan", "categoria": ""}])
        self.assertEqual(resultado.propuestas, {"Pan": "un_dia"})
        self.assertIsNone(t.mensajes()["productos"][0]["categoria"])

    def test_codigos_sin_letras_no_se_mandan(self):
        productos = [{"nombre": "116", "categoria": "280"}, {"nombre": "Pan amasado", "categoria": "Pan"},
                     {"nombre": "7801-234", "categoria": ""}, {"nombre": "Ñoqui", "categoria": ""}]
        with Transporte({"duraciones": {"Pan amasado": "un_dia", "Ñoqui": "un_dia"}}) as t:
            resultado = ia_duracion.proponer("comida_preparada", productos)
        self.assertEqual([p["nombre"] for p in t.mensajes()["productos"]], ["Pan amasado", "Ñoqui"])
        self.assertEqual(set(resultado.propuestas), {"Pan amasado", "Ñoqui"})

    def test_solo_codigos_no_llama(self):
        with Transporte() as t:
            resultado = ia_duracion.proponer("flores", [{"nombre": "116", "categoria": "280"}])
        self.assertEqual((t.cuerpos, resultado.propuestas, resultado.usada), ([], {}, False))

    def test_sin_productos_no_llama(self):
        with Transporte() as t:
            self.assertEqual(ia_duracion.proponer("flores", []).propuestas, {})
        self.assertEqual(t.cuerpos, [])
