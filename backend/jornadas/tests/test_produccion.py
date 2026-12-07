"""Ver, cambiar, aprobar, reabrir y descargar la producción (T044, RF-024 a RF-031).

Historia de 60 días (franja «método del dueño», así que el motor responde al tiro):
- pan (cat. 1): 3 al día, con 2 líneas descartadas en días distintos → pestaña «revisar»;
- berlín (cat. 1): vende desde el día 55; hace una semana no vendía → sin propuesta;
- torta (cat. 2): de varios días, 1 al día.
La producción es para el día 60. La empresa vende en unidades.
"""
import csv
import io
from datetime import date, timedelta

from django.test import TestCase, override_settings

from jornadas.models import FilaProduccion, Produccion
from justo.pruebas import ConMediaTemporal, confirmar_y_aprender, crear_cuenta, csv_ventas, subir_historia
from ventas.models import Producto

INICIO = date(2024, 4, 1)


def dia(i):
    return INICIO + timedelta(days=i)


def historia():
    filas = []
    for i in range(60):
        filas.append([dia(i).isoformat(), "768", "pan", "1", 3])
        filas.append([dia(i).isoformat(), "768", "torta", "2", 1])
        if i >= 55:
            filas.append([dia(i).isoformat(), "768", "berlin", "1", 2])
    filas += [[dia(10).isoformat(), "768", "pan", "1", -1], [dia(20).isoformat(), "768", "pan", "1", -2]]
    return csv_ventas(filas)


def leer_planilla(respuesta):
    assert respuesta.content.startswith(b"\xef\xbb\xbf"), "UTF-8 con BOM (D15)"
    return list(csv.reader(io.StringIO(respuesta.content.decode("utf-8-sig")), delimiter=";"))


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class BaseProduccion(ConMediaTemporal, TestCase):
    def setUp(self):
        self.usuario, self.empresa, self.cliente = crear_cuenta()
        subir_historia(self.cliente, historia())
        Producto.objects.filter(nombre="torta").update(duracion="varios_dias")
        r = confirmar_y_aprender(self, self.cliente)
        assert r.status_code == 202, r.content
        self.produccion = Produccion.objects.get(empresa=self.empresa)
        self.pan, self.berlin, self.torta = (
            FilaProduccion.objects.get(produccion=self.produccion, producto__nombre=n)
            for n in ("pan", "berlin", "torta")
        )

    def produccion_api(self):
        r = self.cliente.get("/api/produccion")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def fila(self, fila):
        datos = self.produccion_api()
        return next(f for l in datos["locales"] for f in l["filas"] if f["id"] == fila.id)

    def patch(self, fila, cuerpo):
        return self.cliente.patch(f"/api/produccion/filas/{fila.id}", cuerpo, format="json")

    def aprobar(self, fila, cuerpo=None):
        return self.cliente.post(f"/api/produccion/filas/{fila.id}/aprobar", cuerpo or {}, format="json")


class VerTest(BaseProduccion):
    def test_la_produccion_por_local(self):
        datos = self.produccion_api()
        self.assertEqual(datos["fecha"], dia(60).isoformat())
        self.assertEqual(datos["estado"], "pendiente")
        self.assertTrue(datos["vende_en_unidades"])
        self.assertFalse(datos["aviso_dia_incompleto"])  # la historia es de 2024
        self.assertEqual(len(datos["locales"]), 1)
        self.assertEqual(datos["locales"][0]["local"]["nombre"], "768")
        # El orden del motor (spec 002, RN-010): por producto, alfabético; después los de varios días.
        self.assertEqual([f["producto"]["nombre"] for f in datos["locales"][0]["filas"]], ["berlin", "pan", "torta"])
        self.assertEqual(datos["pestanas"], {"todos": 3, "revisar": 1, "por_encargo": 0, "varios_dias": 1})
        self.assertEqual(datos["faltan_numeros"], [self.berlin.id])
        self.assertEqual(datos["costos"]["etiqueta"], "supuesto")
        self.assertEqual(datos["etiquetas"]["pestanas.*"], "medido")

    def test_fila_de_un_dia(self):
        pan = self.fila(self.pan)
        self.assertEqual(pan["tipo"], "un_dia")
        self.assertEqual(pan["categoria"], "1")
        self.assertEqual(len(pan["columnas"]), 9)
        self.assertEqual(pan["columnas"]["Origen de la sugerencia"], "método del dueño")
        self.assertEqual(pan["columnas"]["Cantidad sugerida (estimado)"], 3.0)
        # Origen distinto del motor: la sugerida es «medido» (spec 002, RN-008).
        self.assertEqual(pan["etiqueta_sugerida"], "medido")
        self.assertEqual(pan["propuesta"], {"valor": 3.0, "etiqueta": "medido"})
        self.assertEqual(pan["redondeo"], "a la unidad")
        self.assertIsNone(pan["aprobada"])
        self.assertFalse(pan["necesita_numero"])
        self.assertFalse(pan["cambiada"])

    def test_lineas_descartadas(self):
        """RF-025: 2 líneas con problema del pan en días distintos."""
        pan = self.fila(self.pan)
        self.assertEqual((pan["lineas_descartadas"], pan["dias_descartados"]), (2, 2))
        self.assertEqual(pan["pestana"], "revisar")

    def test_fila_sin_propuesta(self):
        berlin = self.fila(self.berlin)
        self.assertIsNone(berlin["columnas"]["Cantidad sugerida (estimado)"])
        self.assertIsNone(berlin["propuesta"])
        self.assertTrue(berlin["necesita_numero"])
        self.assertIsNone(berlin["pestana"])

    def test_fila_de_varios_dias(self):
        """RF-026: sin cantidad, sin aprobación y con lo vendido una semana antes."""
        torta = self.fila(self.torta)
        self.assertEqual(torta["tipo"], "varios_dias")
        self.assertIsNone(torta["columnas"])
        self.assertEqual(torta["texto"], "Dura varios días; por ahora Justo solo sugiere productos de un día.")
        self.assertEqual(torta["vendido_semana_pasada"], {"valor": 1.0, "etiqueta": "medido"})
        self.assertEqual(torta["pestana"], "varios_dias")
        self.assertNotIn("aprobada", torta)
        r = self.aprobar(self.torta)
        self.assertEqual(r.json()["error"], "fila_varios_dias")
        self.assertEqual(self.patch(self.torta, {"cantidad": 2}).json()["error"], "fila_varios_dias")

    def test_sin_produccion_y_otra_empresa(self):
        _, _, otro = crear_cuenta(correo="otra@ejemplo.cl")
        self.assertEqual(otro.get("/api/produccion").json()["error"], "sin_produccion")
        r = otro.patch(f"/api/produccion/filas/{self.pan.id}", {"cantidad": 9, "motivo": "otro"}, format="json")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(otro.post(f"/api/produccion/filas/{self.pan.id}/aprobar").status_code, 404)
        self.assertEqual(otro.get(f"/api/productos/{self.pan.producto_id}/serie").status_code, 404)
        self.pan.refresh_from_db()
        self.assertIsNone(self.pan.aprobada)


class CambiarTest(BaseProduccion):
    def test_con_motivo(self):
        r = self.patch(self.pan, {"cantidad": 5})
        self.assertEqual(r.status_code, 400)
        self.assertIn("motivo", r.json()["campos"])
        r = self.patch(self.pan, {"cantidad": 5, "motivo": "evento"})
        self.assertEqual(r.status_code, 200, r.content)
        fila = r.json()
        self.assertEqual(fila["cantidad"], 5.0)
        self.assertEqual(fila["motivo"], "evento")
        self.assertTrue(fila["cambiada"])
        self.assertIsNone(fila["aprobada"])  # cambiar no es aprobar
        # La fila guarda la sugerencia original (RF-028).
        self.assertEqual(fila["columnas"]["Cantidad sugerida (estimado)"], 3.0)
        self.assertEqual(fila["propuesta"]["valor"], 3.0)

    def test_sin_motivo_en_una_fila_sin_propuesta(self):
        r = self.patch(self.berlin, {"cantidad": 4})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["cantidad"], 4.0)
        self.assertIsNone(r.json()["motivo"])
        self.assertFalse(r.json()["cambiada"])
        self.assertFalse(r.json()["necesita_numero"])

    def test_volver_a_la_propuesta_no_es_un_cambio(self):
        self.patch(self.pan, {"cantidad": 5, "motivo": "clima"})
        r = self.patch(self.pan, {"cantidad": 3, "motivo": "clima"})
        self.assertFalse(r.json()["cambiada"])
        self.assertIsNone(r.json()["motivo"])
        r = self.patch(self.pan, {"cantidad": None})
        self.assertIsNone(r.json()["cantidad"])

    def test_cantidades_que_no_valen(self):
        casos = [
            {"cantidad": -1, "motivo": "otro"},
            {"cantidad": 5.5, "motivo": "otro"},  # vende en unidades
            {"cantidad": "mucho", "motivo": "otro"},
            {"cantidad": 5, "motivo": "porque_si"},  # sin texto libre (principio VIII)
            {"motivo": "otro"},
        ]
        for cuerpo in casos:
            with self.subTest(cuerpo=cuerpo):
                self.assertEqual(self.patch(self.pan, cuerpo).status_code, 400)
        self.pan.refresh_from_db()
        self.assertIsNone(self.pan.aprobada)

    def test_sin_unidades_acepta_un_decimal(self):
        self.empresa.vende_en_unidades = False
        self.empresa.save()
        self.assertEqual(self.patch(self.pan, {"cantidad": 5.25, "motivo": "otro"}).status_code, 400)
        r = self.patch(self.pan, {"cantidad": 5.5, "motivo": "otro"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["cantidad"], 5.5)


class AprobarFilaTest(BaseProduccion):
    def test_fila_por_fila_hasta_aprobar_el_dia(self):
        r = self.aprobar(self.pan)
        self.assertEqual(r.status_code, 200, r.content)
        pan = r.json()
        self.assertEqual(pan["aprobada"], {"valor": 3.0, "etiqueta": "medido"})  # la propuesta
        self.assertEqual(pan["aprobada_por"], "Catalina")
        self.assertIsNotNone(pan["aprobada_en"])
        self.assertEqual(Produccion.objects.get().estado, "pendiente")

        r = self.aprobar(self.berlin)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "necesita_numero")
        r = self.aprobar(self.berlin, {"cantidad": 0})  # puede ser 0
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["aprobada"]["valor"], 0.0)

        # La torta (varios días) no lleva aprobación: el día ya está aprobado (RF-030).
        self.assertEqual(Produccion.objects.get().estado, "aprobada")
        panel = self.cliente.get("/api/panel").json()
        self.assertEqual(panel["paso"], "cerrar_dia")
        self.assertEqual(panel["fecha"], dia(60).isoformat())

    def test_aprueba_lo_que_se_escribio(self):
        self.patch(self.pan, {"cantidad": 6, "motivo": "pedido_grande"})
        pan = self.aprobar(self.pan).json()
        self.assertEqual(pan["aprobada"]["valor"], 6.0)
        self.assertEqual(pan["motivo"], "pedido_grande")
        self.assertTrue(pan["cambiada"])

    def test_una_fila_aprobada_no_se_cambia(self):
        self.aprobar(self.pan)
        r = self.patch(self.pan, {"cantidad": 9, "motivo": "otro"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "fila_aprobada")
        self.assertEqual(self.aprobar(self.pan).json()["error"], "fila_aprobada")


class AprobarTodoTest(BaseProduccion):
    def test_falla_por_la_fila_sin_numero_y_pasa_despues(self):
        r = self.cliente.post("/api/produccion/aprobar", format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "faltan_numeros")
        self.assertEqual(r.json()["filas"], [self.berlin.id])
        self.assertFalse(FilaProduccion.objects.filter(aprobada_en__isnull=False).exists())  # nada

        self.patch(self.berlin, {"cantidad": 2})
        r = self.cliente.post("/api/produccion/aprobar", format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["estado"], "aprobada")
        filas = {f["producto"]["nombre"]: f for f in r.json()["locales"][0]["filas"]}
        self.assertEqual(filas["pan"]["aprobada"]["valor"], 3.0)
        self.assertEqual(filas["berlin"]["aprobada"]["valor"], 2.0)
        self.assertEqual(filas["pan"]["aprobada_por"], "Catalina")
        self.assertNotIn("aprobada", filas["torta"])


class ReabrirTest(BaseProduccion):
    def test_reabrir(self):
        self.patch(self.pan, {"cantidad": 5, "motivo": "evento"})
        self.patch(self.berlin, {"cantidad": 2})
        self.cliente.post("/api/produccion/aprobar", format="json")

        r = self.cliente.post("/api/produccion/reabrir", format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["estado"], "pendiente")
        filas = {f["producto"]["nombre"]: f for f in r.json()["locales"][0]["filas"]}
        self.assertIsNone(filas["pan"]["aprobada"])
        # Lo que escribió la persona queda; solo se quitan las aprobaciones.
        self.assertEqual((filas["pan"]["cantidad"], filas["pan"]["motivo"]), (5.0, "evento"))
        self.assertEqual(filas["berlin"]["cantidad"], 2.0)
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "aprobar")

    def test_lo_aprobado_con_la_propuesta_vuelve_a_ser_propuesta(self):
        self.aprobar(self.pan)
        self.cliente.post("/api/produccion/reabrir", format="json")
        pan = self.fila(self.pan)
        self.assertIsNone(pan["cantidad"])
        self.assertFalse(pan["cambiada"])

    def test_un_dia_cerrado_no_se_reabre_ni_se_cambia(self):
        Produccion.objects.filter(pk=self.produccion.pk).update(estado="cerrada")
        self.assertEqual(self.cliente.post("/api/produccion/reabrir").json()["error"], "dia_cerrado")
        self.assertEqual(self.patch(self.pan, {"cantidad": 4, "motivo": "otro"}).json()["error"], "dia_cerrado")
        self.assertEqual(self.cliente.post("/api/produccion/aprobar").json()["error"], "dia_cerrado")


class PlanillaTest(BaseProduccion):
    def test_solo_las_filas_aprobadas(self):
        self.patch(self.pan, {"cantidad": 5, "motivo": "evento"})
        self.aprobar(self.pan)
        r = self.cliente.get("/api/produccion/planilla.csv")
        self.assertEqual(r.status_code, 200)
        self.assertIn(f"produccion_{dia(60).isoformat()}.csv", r["Content-Disposition"])
        filas = leer_planilla(r)
        self.assertEqual(filas[0], [
            "Local", "Producto", "Categoría", "Cantidad aprobada", "Cantidad sugerida (estimado)",
            "Motivo del cambio", "Aprobada por", "Aprobada a las",
        ])
        self.assertEqual(len(filas), 2)  # el berlín no está aprobado y la torta no se aprueba
        local, producto, categoria, aprobada, sugerida, motivo, por, hora = filas[1]
        self.assertEqual((local, producto, categoria), ("768", "pan", "1"))
        self.assertEqual((aprobada, sugerida), ("5,0", "3,0"))  # coma decimal
        self.assertEqual((motivo, por), ("Evento", "Catalina"))
        self.assertRegex(hora, r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")

    def test_todo_aprobado(self):
        self.patch(self.berlin, {"cantidad": 2})
        self.cliente.post("/api/produccion/aprobar", format="json")
        filas = leer_planilla(self.cliente.get("/api/produccion/planilla.csv"))
        self.assertEqual([f[1] for f in filas[1:]], ["berlin", "pan"])
        self.assertEqual(filas[1][4], "")  # el berlín no tenía sugerida
        self.assertEqual(filas[1][5], "")  # ni motivo: no era un cambio


class SerieTest(BaseProduccion):
    def test_sin_motor_completo_trae_ocho_semanas_de_venta(self):
        r = self.cliente.get(f"/api/productos/{self.berlin.producto_id}/serie")
        self.assertEqual(r.status_code, 200, r.content)
        datos = r.json()
        self.assertFalse(datos["con_pronosticos"])
        self.assertEqual((datos["producto"], datos["local"]), ("berlin", "768"))
        self.assertEqual(len(datos["fechas"]), 56)
        self.assertEqual(datos["fechas"][-1], dia(59).isoformat())
        self.assertEqual(datos["venta"], [0.0] * 51 + [2.0] * 5)
        self.assertEqual(datos["etiquetas"], {"venta": "medido"})
        self.assertEqual(datos["supuestos"], ["51 días sin línea se tomaron como venta 0 (supuesto)."])
        self.assertNotIn("agente", datos)

    def test_varios_dias_y_local(self):
        local = self.empresa.locales.get()
        r = self.cliente.get(f"/api/productos/{self.torta.producto_id}/serie?local={local.id}")
        self.assertFalse(r.json()["con_pronosticos"])
        self.assertEqual(r.json()["venta"], [1.0] * 56)
        self.assertEqual(self.cliente.get(f"/api/productos/{self.torta.producto_id}/serie?local=999").status_code, 404)
