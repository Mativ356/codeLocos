"""Historia C: la explicación de la revisión (spec 005, T015). Sin red."""
import json
import threading
from datetime import date, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from ia import explicacion as ia_explicacion
from ia.tests.falso import Transporte, con_ia
from justo.pruebas import ConMediaTemporal, crear_cuenta, csv_ventas
from ventas.middleware import LimpiezaOriginales
from ventas.models import ArchivoVentas

REVISION = {
    "veredicto": "aprobado_con_observaciones",
    "motivos": [{"codigo": "lineas_sin_usar", "texto": "3 líneas tienen problemas y no se usan."}],
    "resumen": {"desde": "2024-06-25", "hasta": "2024-07-24", "dias": 30, "semanas": 4, "productos": 12,
                "locales": 1, "dias_sin_venta": 0, "lineas": 1203, "lineas_usadas": 1200,
                "lineas_sumadas": 0, "etiqueta": "medido"},
    "problemas": [
        {"codigo": "cantidad_negativa", "titulo": "Cantidad negativa", "lineas": 2,
         "ejemplo": {"fila": 41, "valores": {"fecha": "26-06-2024", "producto": "Hallulla", "cantidad": "-3"}},
         "explicacion": "Estas líneas no se usan. Revísalas en tu caja (por ejemplo, devoluciones).",
         "descarga": "/api/ventas/archivos/9/problemas/cantidad_negativa.csv"},
        {"codigo": "producto_vacio", "titulo": "Producto vacío", "lineas": 1,
         "ejemplo": {"fila": 88, "valores": {"fecha": "27-06-2024", "producto": "", "cantidad": "5"}},
         "explicacion": "Estas líneas no se usan. No dicen qué producto se vendió."},
    ],
    "observaciones": [],
}
BUENO = ("Tu archivo sirve: revisamos 1.203 líneas de 30 días, desde el 25 de junio de 2024. "
         "No usaremos 2 líneas con cantidad negativa, como la fila 41, y 1 línea sin producto. "
         "Revisa las devoluciones en tu caja.")


def validar(texto, revision=REVISION):
    mandado = ia_explicacion.lo_que_se_manda(revision)
    return ia_explicacion.validador(mandado)({"texto": texto})


class ValidacionTest(SimpleTestCase):
    def test_texto_con_los_numeros_de_la_revision_pasa(self):
        self.assertEqual(validar(BUENO), BUENO)

    def test_numero_inventado(self):
        with self.assertRaisesRegex(ValueError, "no están"):
            validar(BUENO + " Eso es un 0,25% de tus ventas.")
        with self.assertRaisesRegex(ValueError, "no están"):
            validar(BUENO.replace("1.203", "1.300"))

    def test_fechas_en_palabras_se_validan_por_sus_partes(self):
        self.assertEqual(validar(BUENO.replace("25 de junio", "24 de julio")),
                         BUENO.replace("25 de junio", "24 de julio"))
        for mala in ("25 de agosto de 2024", "25 de junio de 2023", "31 de junio de 2024"):
            with self.subTest(mala), self.assertRaisesRegex(ValueError, "no están"):
                validar(BUENO.replace("25 de junio de 2024", mala))

    def test_numeros_en_palabras(self):
        validar(BUENO.replace("de 30 días", "de treinta días"))
        with self.assertRaisesRegex(ValueError, "no están"):
            validar(BUENO + " Faltan nueve semanas.")

    def test_conteo_de_uno_en_palabras(self):
        validar("No usaremos 2 líneas con cantidad negativa ni una línea sin producto.")

    def test_numeros_en_palabras_de_la_revision(self):
        # El motivo dice «tiene uno»: «tiene 1» no es un número inventado.
        revision = {**REVISION, "problemas": [], "motivos": [
            {"codigo": "varios_locales", "texto": "El archivo trae 2 locales y tu empresa tiene uno."}]}
        validar("Tu archivo trae 2 locales y tu empresa tiene 1.", revision)
        with self.assertRaisesRegex(ValueError, "no están"):
            validar("Tu archivo trae 2 locales y tu empresa tiene 3.", revision)

    def test_debe_nombrar_cada_problema_con_su_conteo(self):
        with self.assertRaisesRegex(ValueError, "producto_vacio"):
            validar("Tu archivo sirve. No usaremos 2 líneas con cantidad negativa.")

    def test_vacio_o_largo(self):
        for mala in ("", "   ", None, 12):
            with self.subTest(mala), self.assertRaises(ValueError):
                ia_explicacion.validador(ia_explicacion.lo_que_se_manda(REVISION))({"texto": mala})
        with self.assertRaisesRegex(ValueError, "largo"):
            validar(BUENO + " palabra" * 160)

    def test_lo_mandado_no_trae_descargas(self):
        mandado = ia_explicacion.lo_que_se_manda(REVISION)
        self.assertNotIn("descarga", json.dumps(mandado))
        self.assertEqual(set(mandado), {"veredicto", "resumen", "motivos", "problemas", "observaciones"})

    def test_por_reglas(self):
        texto = ia_explicacion.por_reglas(REVISION)
        self.assertTrue(texto.startswith("El archivo quedó aprobado con observaciones."))
        self.assertIn("Cantidad negativa (2 líneas): Estas líneas no se usan.", texto)
        self.assertIn("Producto vacío (1 línea)", texto)
        self.assertIn("3 líneas tienen problemas", texto)


def historia_con_problemas():
    inicio = date(2024, 4, 1)
    filas = [[(inicio + timedelta(days=d)).isoformat(), "768", "Marraqueta", "Pan", "5"] for d in range(20)]
    filas += [["2024-04-04", "768", "Hallulla", "Pan", "-2"], ["2024-04-05", "768", "Hallulla", "Pan", "-1"],
              ["2024-04-05", "768", "", "Pan", "1"]]
    return csv_ventas(filas)


def historia_corta():
    inicio = date(2024, 4, 1)
    return csv_ventas([[(inicio + timedelta(days=d)).isoformat(), "768", "Marraqueta", "Pan", "5"]
                       for d in range(5)])


def es_explicacion(cuerpo):
    return "Le explicas" in cuerpo["messages"][0]["content"]


class BaseExplicacion(ConMediaTemporal, TestCase):
    def setUp(self):
        LimpiezaOriginales.reiniciar()
        self.usuario, self.empresa, self.cliente = crear_cuenta()

    def subir_y_revisar(self, contenido):
        subida = self.cliente.post("/api/ventas/archivos",
                                   {"archivo": SimpleUploadedFile("ventas.csv", contenido)}, format="multipart")
        datos = subida.json()
        revision = self.cliente.post(f"/api/ventas/archivos/{datos['id']}/revision",
                                     {"asignacion": datos["columnas_propuestas"]}, format="json")
        self.assertEqual(revision.status_code, 200, revision.content)
        return revision.json()


@con_ia(IA_PARTES=["explicacion"])
class ExplicacionTest(BaseExplicacion):
    def test_la_ia_explica_con_las_cifras_de_la_revision(self):
        texto = ("Tu archivo sirve con observaciones. No usaremos 2 líneas con cantidad negativa ni 1 "
                 "línea sin producto. Revisa las devoluciones en tu caja.")
        with Transporte({"texto": texto}) as t:
            cuerpo = self.subir_y_revisar(historia_con_problemas())
        self.assertEqual(cuerpo["explicacion"], {"texto": texto, "origen": "ia", "aviso": ia_explicacion.AVISO})
        # Se guarda con la revisión y se devuelve donde hoy se devuelve (RF-018).
        archivo = ArchivoVentas.objects.get(id=cuerpo["id"])
        self.assertEqual(archivo.revision["explicacion"]["origen"], "ia")
        self.assertEqual(self.cliente.get(f"/api/ventas/archivos/{cuerpo['id']}").json()["explicacion"],
                         cuerpo["explicacion"])
        # Lo mandado: la revisión sin descargas ni datos de la cuenta (RF-006).
        mandado = t.mensajes()
        self.assertEqual(set(mandado), {"veredicto", "resumen", "motivos", "problemas", "observaciones"})
        texto_mandado = t.cuerpos[0]["messages"][1]["content"]
        for ajeno in ("descarga", "/api/", "La Espiga", "catalina", "pan-amasado"):
            self.assertNotIn(ajeno, texto_mandado)

    def test_numero_inventado_se_reemplaza_por_reglas(self):
        with Transporte(siempre={"texto": "No usaremos 2 líneas negativas y 1 vacía: es el 13% del archivo."}):
            cuerpo = self.subir_y_revisar(historia_con_problemas())
        explicacion = cuerpo["explicacion"]
        self.assertEqual((explicacion["origen"], explicacion["aviso"]), ("reglas", None))
        self.assertIn("Cantidad negativa (2 líneas)", explicacion["texto"])
        self.assertIn("Producto vacío (1 línea)", explicacion["texto"])

    def test_la_explicacion_no_usa_el_respaldo(self):
        with Transporte(siempre={"texto": "Inventé un 99."}) as t:
            cuerpo = self.subir_y_revisar(historia_con_problemas())
        self.assertEqual([c["model"] for c in t.cuerpos], ["principal"])
        self.assertEqual(cuerpo["explicacion"]["origen"], "reglas")

    def test_un_archivo_rechazado_tambien_trae_su_explicacion(self):
        texto = "Tu archivo trae 5 días de ventas y se necesitan al menos 14 para empezar. Sube más historia."
        with Transporte({"texto": texto}) as t:
            cuerpo = self.subir_y_revisar(historia_corta())
        self.assertEqual(cuerpo["veredicto"], "rechazado")
        self.assertEqual(cuerpo["explicacion"]["origen"], "ia")
        self.assertEqual(len(t.cuerpos), 1)  # rechazado: no se pide duración

    @con_ia(IA_PARTES=["duracion", "explicacion"])
    def test_duracion_y_explicacion_se_piden_a_la_vez(self):
        # Si se pidieran una tras otra, la barrera de 2 se agotaría y las dos caerían a reglas.
        barrera = threading.Barrier(2, timeout=5)

        def responder(cuerpo):
            barrera.wait()
            if es_explicacion(cuerpo):
                return {"texto": "No usaremos 2 líneas con cantidad negativa ni 1 sin producto."}
            return {"duraciones": {"Marraqueta": "un_dia", "Hallulla": "un_dia"}}

        with Transporte(siempre=responder) as t:
            cuerpo = self.subir_y_revisar(historia_con_problemas())
        self.assertEqual(len(t.cuerpos), 2)
        self.assertEqual(cuerpo["explicacion"]["origen"], "ia")
        productos = self.cliente.get("/api/productos").json()["productos"]
        self.assertEqual({p["duracion_origen"] for p in productos}, {"ia"})


class SinIaTest(BaseExplicacion):
    def test_sin_ia_la_explicacion_es_de_reglas(self):
        with Transporte() as t:
            cuerpo = self.subir_y_revisar(historia_con_problemas())
        self.assertEqual(t.cuerpos, [])
        self.assertEqual(cuerpo["explicacion"]["origen"], "reglas")
        self.assertIsNone(cuerpo["explicacion"]["aviso"])
        self.assertTrue(cuerpo["explicacion"]["texto"].startswith("El archivo quedó aprobado con observaciones."))

    def test_rechazado_sin_ia(self):
        cuerpo = self.subir_y_revisar(historia_corta())
        self.assertIn("se necesitan al menos 14", cuerpo["explicacion"]["texto"])
