"""Historia A: la IA propone las columnas (spec 005, T009). Con el transporte falso, sin red."""
from django.test import TestCase

from ia import columnas as ia_columnas
from ia.tests.falso import Transporte, con_ia
from justo.pruebas import ConMediaTemporal, crear_cuenta
from ventas.middleware import LimpiezaOriginales
from ventas.models import ArchivoVentas
from ventas.tests.test_archivos import archivo_csv

CAJA = ("Fec. Emisión", "N° Boleta", "Glosa", "Cant. Vendida", "Bodega", "Rubro", "Monto Total")
FILAS_CAJA = [
    ["25-06-2024", "100231", "Marraqueta", "32", "768", "Pan", "41600"],
    ["25-06-2024", "100232", "Hallulla", "18", "768", "Pan", "23400"],
    ["26-06-2024", "100310", "Berlín", "6", "768", "Pastelería", "7800"],
]
CORRECTA_CAJA = {"fecha": "Fec. Emisión", "producto": "Glosa", "cantidad": "Cant. Vendida",
                 "local": "Bodega", "categoria": "Rubro"}

# «Nombre Cliente» trae RUT: las reglas, sin el filtro, lo propondrían como producto.
CON_RUT = ("Fecha", "Nombre Cliente", "Glosa", "Cantidad")
FILAS_RUT = [
    ["2024-06-25", "12.345.678-5", "Marraqueta", "3"],
    ["2024-06-25", "9.876.543-K", "Hallulla", "2"],
    ["2024-06-26", "15432109-8", "Dobladita", "1"],
]


class BaseColumnas(ConMediaTemporal, TestCase):
    def setUp(self):
        LimpiezaOriginales.reiniciar()
        self.usuario, self.empresa, self.cliente = crear_cuenta()

    def subir(self, columnas, filas):
        respuesta = self.cliente.post("/api/ventas/archivos", {"archivo": archivo_csv(filas, columnas)},
                                      format="multipart")
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        return respuesta.json()


@con_ia()
class ConIaTest(BaseColumnas):
    def test_la_ia_asigna_lo_que_las_reglas_no(self):
        with Transporte(CORRECTA_CAJA) as t:
            datos = self.subir(CAJA, FILAS_CAJA)
        self.assertEqual(datos["columnas_propuestas"], CORRECTA_CAJA)
        self.assertEqual(datos["origen_propuesta"], "ia")
        self.assertEqual(datos["columnas_excluidas"], [])
        self.assertIs(datos["ia"]["usada"], True)
        self.assertIn("Model Studio", datos["ia"]["aviso"])
        self.assertEqual(len(t.cuerpos), 1)
        archivo = ArchivoVentas.objects.get(id=datos["id"])
        self.assertEqual((archivo.origen_propuesta, archivo.asignacion), ("ia", CORRECTA_CAJA))
        ver = self.cliente.get(f"/api/ventas/archivos/{datos['id']}").json()
        self.assertEqual(ver["origen_propuesta"], "ia")
        self.assertEqual(ver["columnas_propuestas"], CORRECTA_CAJA)

    def test_lo_mandado_son_encabezados_y_hasta_5_valores(self):
        filas = [[f"2024-06-{d:02d}", str(1000 + d), f"Producto {d}", str(d), "768", "Pan", "0"]
                 for d in range(1, 29)]
        with Transporte(CORRECTA_CAJA) as t:
            self.subir(CAJA, filas)
        mandado = t.mensajes()
        self.assertEqual(set(mandado), {"encabezados", "ejemplos"})
        self.assertEqual(mandado["encabezados"], list(CAJA))
        self.assertEqual(mandado["ejemplos"]["Glosa"], [f"Producto {d}" for d in range(1, 6)])
        for columna, valores in mandado["ejemplos"].items():
            self.assertLessEqual(len(valores), 5, columna)
        # Valores repetidos van una vez.
        self.assertEqual(mandado["ejemplos"]["Bodega"], ["768"])
        texto = t.cuerpos[0]["messages"][1]["content"]
        self.assertNotIn("Producto 6", texto)
        self.assertNotIn("catalina", texto.lower())
        self.assertNotIn("La Espiga", texto)

    def test_columna_de_personas_no_se_manda_ni_se_propone(self):
        respuesta = {"fecha": "Fecha", "producto": "Glosa", "cantidad": "Cantidad", "local": None,
                     "categoria": None}
        with Transporte(respuesta) as t:
            datos = self.subir(CON_RUT, FILAS_RUT)
        mandado = t.mensajes()
        self.assertNotIn("Nombre Cliente", mandado["encabezados"])
        self.assertNotIn("Nombre Cliente", mandado["ejemplos"])
        self.assertNotIn("12.345.678-5", t.cuerpos[0]["messages"][1]["content"])
        self.assertEqual(datos["columnas_excluidas"], [{"columna": "Nombre Cliente", "motivo": "rut"}])
        self.assertNotIn("Nombre Cliente", datos["columnas_propuestas"].values())

    def test_respuestas_que_no_sirven_quedan_en_reglas(self):
        malas = {
            "no es JSON": "las columnas son fecha y glosa",
            "columna que no existe": {**CORRECTA_CAJA, "local": "Sucursal"},
            "columna repetida": {**CORRECTA_CAJA, "categoria": "Glosa"},
            "columna que no es texto": {**CORRECTA_CAJA, "cantidad": 3},
        }
        for caso, mala in malas.items():
            with self.subTest(caso), Transporte(siempre=mala) as t:
                datos = self.subir(CAJA, FILAS_CAJA)
            self.assertEqual(len(t.cuerpos), 2, caso)  # principal y respaldo
            self.assertEqual(datos["origen_propuesta"], "reglas", caso)
            self.assertEqual(datos["columnas_propuestas"]["cantidad"], "Cant. Vendida", caso)
            self.assertIsNone(datos["columnas_propuestas"]["producto"], caso)
            # Igual se mandaron datos: el aviso se muestra.
            self.assertIs(datos["ia"]["usada"], True, caso)

    def test_columna_excluida_en_la_respuesta_queda_en_reglas(self):
        mala = {"fecha": "Fecha", "producto": "Nombre Cliente", "cantidad": "Cantidad"}
        with Transporte(siempre=mala):
            datos = self.subir(CON_RUT, FILAS_RUT)
        self.assertEqual(datos["origen_propuesta"], "reglas")
        self.assertNotIn("Nombre Cliente", datos["columnas_propuestas"].values())

    def test_la_plantilla_no_se_pregunta(self):
        with Transporte() as t:
            datos = self.subir(("fecha", "local", "producto", "categoria", "cantidad"),
                               [["2024-06-25", "768", "116", "280", "3"]])
        self.assertEqual(t.cuerpos, [])
        self.assertEqual(datos["origen_propuesta"], "reglas")
        self.assertEqual(datos["ia"], {"usada": False, "aviso": None})
        self.assertEqual(datos["columnas_propuestas"]["producto"], "producto")

    def test_una_columna_con_el_nombre_exacto_es_ese_dato(self):
        # La IA deja «Producto» sin asignar (trae códigos) y usa «Categoría» como producto.
        respuesta = {"fecha": "Fecha", "producto": "Categoría", "cantidad": "Unid.", "local": None,
                     "categoria": None}
        with Transporte(respuesta):
            datos = self.subir(("Fecha", "Producto", "Categoría", "Unid."), [["2024-06-25", "116", "280", "3"]])
        self.assertEqual(datos["origen_propuesta"], "ia")
        self.assertEqual(datos["columnas_propuestas"], {
            "fecha": "Fecha", "producto": "Producto", "cantidad": "Unid.", "local": None, "categoria": "Categoría"})

    def test_claves_faltantes_son_null(self):
        with Transporte({"fecha": "Fec. Emisión", "producto": "Glosa", "cantidad": "Cant. Vendida"}):
            datos = self.subir(CAJA, FILAS_CAJA)
        self.assertEqual(datos["origen_propuesta"], "ia")
        self.assertIsNone(datos["columnas_propuestas"]["local"])

    def test_el_respaldo_propone_si_el_principal_falla(self):
        with Transporte("no", CORRECTA_CAJA) as t:
            datos = self.subir(CAJA, FILAS_CAJA)
        self.assertEqual(datos["origen_propuesta"], "ia")
        self.assertEqual([c["model"] for c in t.cuerpos], ["principal", "respaldo"])

    @con_ia(IA_PARTES=["duracion", "explicacion"])
    def test_parte_apagada(self):
        with Transporte() as t:
            datos = self.subir(CAJA, FILAS_CAJA)
        self.assertEqual(t.cuerpos, [])
        self.assertEqual(datos["origen_propuesta"], "reglas")
        self.assertEqual(datos["ia"], {"usada": False, "aviso": None})

    def test_al_revisar_solo_quedan_las_excluidas_asignadas(self):
        with Transporte({"fecha": "Fecha", "producto": "Glosa", "cantidad": "Cantidad"}):
            datos = self.subir(CON_RUT, FILAS_RUT)
        with self.settings(IA_PARTES=["columnas"]):
            self.cliente.post(f"/api/ventas/archivos/{datos['id']}/revision",
                              {"asignacion": datos["columnas_propuestas"]}, format="json")
        archivo = ArchivoVentas.objects.get(id=datos["id"])
        self.assertEqual(archivo.columnas_excluidas, [])  # RF-048: no quedan encabezados sin usar
        self.assertNotIn("Nombre Cliente", archivo.columnas)


class SinIaTest(BaseColumnas):
    def test_sin_ia_son_las_reglas_y_no_se_llama_a_nadie(self):
        with Transporte() as t:
            datos = self.subir(CAJA, FILAS_CAJA)
        self.assertEqual(t.cuerpos, [])
        self.assertEqual(datos["origen_propuesta"], "reglas")
        self.assertEqual(datos["ia"], {"usada": False, "aviso": None})

    def test_sin_ia_tampoco_se_proponen_columnas_de_personas(self):
        with Transporte() as t:
            datos = self.subir(CON_RUT, FILAS_RUT)
        self.assertEqual(t.cuerpos, [])
        self.assertIsNone(datos["columnas_propuestas"]["producto"])
        self.assertEqual(datos["columnas_excluidas"], [{"columna": "Nombre Cliente", "motivo": "rut"}])

    def test_la_persona_igual_puede_asignar_una_excluida(self):
        datos = self.subir(CON_RUT, FILAS_RUT)
        asignacion = {"fecha": "Fecha", "producto": "Nombre Cliente", "cantidad": "Cantidad"}
        respuesta = self.cliente.post(f"/api/ventas/archivos/{datos['id']}/vista",
                                      {"asignacion": asignacion}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)


@con_ia()
class ReglasDelCierreTest(TestCase):
    def test_por_reglas_no_llama_a_la_ia(self):
        # El archivo del cierre usa las reglas sin IA (RF-011), con el filtro (RF-007).
        with Transporte() as t:
            propuesta = ia_columnas.por_reglas(list(CON_RUT), FILAS_RUT)
        self.assertEqual(t.cuerpos, [])
        self.assertEqual(propuesta.origen, "reglas")
        self.assertIsNone(propuesta.asignacion["producto"])
