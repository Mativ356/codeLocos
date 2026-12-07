"""Cerrar el día (T051, RF-032 a RF-042).

Casi todo con una historia de 20 días (franja «método del dueño», el motor responde al tiro):
pan 3 y berlín 2 al día, torta (varios días) 1 al día, en el local 768. La producción es del día
20 y la empresa vende en unidades. La demo completa (26-06 → 27-06-2024) va en `DemoTest`.
"""
from datetime import date, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from jornadas.models import Cierre, Corrida, FilaCierre, Produccion
from justo.pruebas import (ConMediaTemporal, archivo_demo, confirmar_y_aprender, crear_cuenta, csv_ventas,
                           subir_historia)
from ventas.models import ArchivoVentas, LineaProblema, Producto, Venta

INICIO = date(2024, 4, 1)
DIA = INICIO + timedelta(days=20)  # el día que se cierra


def dia(i):
    return INICIO + timedelta(days=i)


def historia(locales=("768",)):
    filas = []
    for i in range(20):
        for local in locales:
            filas += [[dia(i).isoformat(), local, "pan", "1", 3], [dia(i).isoformat(), local, "berlin", "1", 2],
                      [dia(i).isoformat(), local, "torta", "2", 1]]
    return csv_ventas(filas)


def archivo_del_dia(filas, columnas=("fecha", "local", "producto", "categoria", "cantidad"), fecha=DIA):
    contenido = csv_ventas([[fecha.isoformat(), *f] for f in filas], columnas=columnas)
    return SimpleUploadedFile("dia.csv", contenido)


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class BaseCierre(ConMediaTemporal, TestCase):
    locales = ("768",)

    def setUp(self):
        self.usuario, self.empresa, self.cliente = crear_cuenta(locales=self.locales)
        subir_historia(self.cliente, historia(self.locales))
        Producto.objects.filter(nombre="torta").update(duracion="varios_dias")
        assert confirmar_y_aprender(self, self.cliente).status_code == 202
        self.local = self.empresa.locales.order_by("id").first()

    def ids(self, nombre):
        return Producto.objects.get(empresa=self.empresa, nombre=nombre).id

    def aprobar_todo(self):
        r = self.cliente.post("/api/produccion/aprobar", format="json")
        self.assertEqual(r.status_code, 200, r.content)

    def subir(self, archivo):
        return self.cliente.post("/api/cierre/archivo", {"archivo": archivo}, format="multipart")

    def subir_ok(self, filas, **kw):
        r = self.subir(archivo_del_dia(filas, **kw))
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def cuerpo(self, archivo_id, si=True, **extra):
        return {"archivo": archivo_id, "no_abrio": False, "produjo_lo_aprobado": si, **extra}

    def deducir(self, cuerpo):
        r = self.cliente.post("/api/cierre/deducir", cuerpo, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return {(p["local"]["nombre"], p["producto"]["nombre"]): p for p in r.json()["productos"]}, r.json()

    def cerrar(self, cuerpo):
        with self.captureOnCommitCallbacks(execute=True):
            return self.cliente.post("/api/cierre", cuerpo, format="json")

    def filas_normales(self):
        return [["768", "pan", "1", 3], ["768", "berlin", "1", 1], ["768", "torta", "2", 1]]


class CerrarTest(BaseCierre):
    def test_cerrar_con_si_y_aprender_el_dia_siguiente(self):
        self.aprobar_todo()
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "cerrar_dia")
        subida = self.subir_ok(self.filas_normales())
        self.assertEqual(subida["fecha"], DIA.isoformat())
        self.assertFalse(subida["faltan_columnas"])
        self.assertEqual(subida["lineas_del_dia"], 3)
        self.assertEqual(subida["productos_nuevos"], [])
        # El original ya no está (RF-048).
        self.assertEqual(self.archivos_en_media(), [])

        filas, datos = self.deducir(self.cuerpo(subida["id"]))
        pan, berlin, torta = filas[("768", "pan")], filas[("768", "berlin")], filas[("768", "torta")]
        self.assertEqual((pan["aprobada"], pan["producido"], pan["vendido"]["valor"]), (3.0, 3.0, 3.0))
        self.assertEqual(pan["estado"], "se_agoto")
        self.assertEqual((berlin["producido"], berlin["sobro"], berlin["estado"]), (2.0, 1.0, "sobro"))
        self.assertIsNone(berlin["acerto"])  # se aprobó la propuesta: no hay a quién comparar
        # Varios días: sin lo producido no hay estado (RF-035).
        self.assertEqual((torta["tipo"], torta["producido"], torta["estado"]), ("varios_dias", None, None))
        self.assertIn("Lo producido y lo agotado se guardan", datos["avisos"][-1])
        self.assertFalse(Cierre.objects.exists())  # deducir no guarda

        r = self.cerrar(self.cuerpo(subida["id"]))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["cierre"]["fecha"], DIA.isoformat())
        self.assertEqual(r.json()["corrida"]["motivo"], "cierre")
        self.assertEqual(Produccion.objects.get(fecha=DIA).estado, "cerrada")
        self.assertEqual(
            sorted(Venta.objects.filter(fecha=DIA).values_list("producto__nombre", "cantidad", "origen")),
            [("berlin", 1.0, "cierre"), ("pan", 3.0, "cierre"), ("torta", 1.0, "cierre")],
        )
        self.assertEqual(Corrida.objects.filter(empresa=self.empresa).first().estado, "listo")
        siguiente = Produccion.objects.filter(empresa=self.empresa).first()
        self.assertEqual(siguiente.fecha, DIA + timedelta(days=1))
        panel = self.cliente.get("/api/panel").json()
        self.assertEqual(panel["paso"], "aprobar")
        self.assertEqual(panel["ultimo_cierre"]["fecha"], DIA.isoformat())
        self.assertTrue(panel["ultimo_cierre"]["se_puede_volver_a_cerrar"])
        self.assertTrue(panel["disponible"]["resultados"])

    def test_producto_sin_lineas_vendio_cero_y_se_declara(self):
        self.aprobar_todo()
        subida = self.subir_ok([["768", "pan", "1", 3]])
        filas, datos = self.deducir(self.cuerpo(subida["id"]))
        berlin = filas[("768", "berlin")]
        self.assertEqual(berlin["vendido"], {"valor": 0.0, "etiqueta": "supuesto"})
        self.assertEqual(berlin["vendido_origen"], "sin_lineas")
        self.assertIn("2 productos no tuvieron líneas en el archivo: se tomó como venta 0 (supuesto).", datos["avisos"])
        self.cerrar(self.cuerpo(subida["id"]))
        self.assertEqual(Venta.objects.get(fecha=DIA, producto__nombre="berlin").origen, "cero_cierre")


class NoSeAceptaTest(BaseCierre):
    def test_sin_produccion_aprobada(self):
        r = self.subir(archivo_del_dia(self.filas_normales()))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "nada_que_cerrar")
        self.assertIn("Primero aprueba la producción del", r.json()["mensaje"])
        r = self.cliente.post("/api/cierre/deducir", {"no_abrio": True}, format="json")
        self.assertEqual(r.json()["error"], "nada_que_cerrar")

    def test_un_archivo_de_otro_dia(self):
        self.aprobar_todo()
        r = self.subir(archivo_del_dia(self.filas_normales(), fecha=DIA + timedelta(days=1)))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "sin_lineas_del_dia")
        self.assertEqual(r.json()["fechas"], [(DIA + timedelta(days=1)).isoformat()])
        self.assertFalse(ArchivoVentas.objects.filter(tipo="cierre").exists())
        self.assertEqual(self.archivos_en_media(), [])

    def test_otras_fechas_se_informan_y_no_se_usan(self):
        self.aprobar_todo()
        archivo = csv_ventas([[DIA.isoformat(), "768", "pan", "1", 3], [dia(19).isoformat(), "768", "pan", "1", 9]])
        subida = self.subir(SimpleUploadedFile("dia.csv", archivo)).json()
        self.assertEqual(subida["otras_fechas"], {"lineas": 1, "fechas": [dia(19).isoformat()]})
        filas, _ = self.deducir(self.cuerpo(subida["id"]))
        self.assertEqual(filas[("768", "pan")]["vendido"]["valor"], 3.0)

    def test_sin_respuesta_ni_archivo(self):
        self.aprobar_todo()
        r = self.cliente.post("/api/cierre/deducir", {"no_abrio": False}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("archivo", r.json()["campos"])
        subida = self.subir_ok(self.filas_normales())
        r = self.cliente.post("/api/cierre/deducir", {"archivo": subida["id"]}, format="json")
        self.assertIn("produjo_lo_aprobado", r.json()["campos"])

    def test_archivo_de_otra_empresa(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales())
        _, _, otro = crear_cuenta(correo="otra@ejemplo.cl")
        r = otro.post("/api/cierre/deducir", self.cuerpo(subida["id"]), format="json")
        self.assertEqual(r.json()["error"], "nada_que_cerrar")  # la otra no tiene qué cerrar


class NoAbrioTest(BaseCierre):
    def test_la_historia_avanza_un_dia_con_ventas_en_cero(self):
        self.aprobar_todo()
        filas, datos = self.deducir({"no_abrio": True})
        self.assertTrue(all(p["estado"] == "no_abrio" for p in filas.values()))
        self.assertTrue(all(p["vendido"]["valor"] == 0.0 for p in filas.values()))
        self.assertTrue(all(p["acerto"] is None and p["sobro"] is None for p in filas.values()))
        self.assertEqual(datos["avisos"][0], "El local no abrió: lo producido y lo vendido quedan en 0 (supuesto) y no se compara nada.")

        r = self.cerrar({"no_abrio": True, "produjo_lo_aprobado": True, "archivo": 999})
        self.assertEqual(r.status_code, 201, r.content)
        cierre = Cierre.objects.get()
        self.assertTrue(cierre.no_abrio)
        self.assertIsNone(cierre.archivo)
        self.assertIsNone(cierre.produjo_lo_aprobado)  # no se pregunta nada
        ventas = Venta.objects.filter(fecha=DIA)
        self.assertEqual(ventas.count(), 3)
        self.assertEqual(set(ventas.values_list("cantidad", "origen")), {(0.0, "no_abrio")})
        self.assertEqual(Produccion.objects.filter(empresa=self.empresa).first().fecha, DIA + timedelta(days=1))


class VolverACerrarTest(BaseCierre):
    def test_reemplaza_el_cierre(self):
        self.aprobar_todo()
        primera = self.subir_ok(self.filas_normales())
        self.cerrar(self.cuerpo(primera["id"]))
        primero = Cierre.objects.get()

        segunda = self.subir_ok([["768", "pan", "1", 2], ["768", "berlin", "1", 2]])
        self.assertEqual(segunda["fecha"], DIA.isoformat())  # el mismo día (RF-040)
        r = self.cerrar(self.cuerpo(segunda["id"], dia_raro="clima_extremo"))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertFalse(Cierre.objects.filter(pk=primero.pk).exists())
        self.assertEqual(Cierre.objects.count(), 1)
        self.assertEqual(Venta.objects.get(fecha=DIA, producto__nombre="pan").cantidad, 2.0)
        self.assertEqual(Venta.objects.get(fecha=DIA, producto__nombre="torta").origen, "cero_cierre")
        self.assertEqual(ArchivoVentas.objects.get(pk=primera["id"]).estado, "reemplazado")
        # La producción del día siguiente se recalculó con el nuevo cierre.
        siguiente = Produccion.objects.filter(empresa=self.empresa).first()
        self.assertEqual(siguiente.fecha, DIA + timedelta(days=1))
        self.assertEqual(siguiente.corrida, Corrida.objects.filter(empresa=self.empresa).first())

    def test_con_un_producto_del_dia_siguiente_aprobado_da_409(self):
        self.aprobar_todo()
        self.cerrar(self.cuerpo(self.subir_ok(self.filas_normales())["id"]))
        siguiente = Produccion.objects.filter(empresa=self.empresa).first()
        pan = siguiente.filas.get(producto__nombre="pan")
        self.cliente.post(f"/api/produccion/filas/{pan.id}/aprobar", format="json")
        r = self.subir(archivo_del_dia(self.filas_normales()))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "siguiente_aprobado")
        self.assertFalse(self.cliente.get("/api/panel").json()["ultimo_cierre"]["se_puede_volver_a_cerrar"])

    def test_con_una_corrida_en_curso_da_409(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales())
        self.cliente.post("/api/cierre", self.cuerpo(subida["id"]), format="json")  # on_commit no corre
        r = self.subir(archivo_del_dia(self.filas_normales()))
        self.assertEqual(r.json()["error"], "corrida_activa")


class ProductoNuevoTest(BaseCierre):
    def test_queda_en_propuesta_y_fuera_del_motor(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales() + [["768", "queque", "3", 4]])
        self.assertEqual(subida["productos_nuevos"], ["queque"])
        filas, datos = self.deducir(self.cuerpo(subida["id"]))
        queque = filas[("768", "queque")]
        self.assertTrue(queque["nuevo"])
        self.assertIsNone(queque["producto"]["id"])
        self.assertIsNone(queque["estado"])
        self.assertIn("1 producto nuevo en el archivo del día", " ".join(datos["avisos"]))

        r = self.cerrar(self.cuerpo(subida["id"]))
        self.assertEqual(r.json()["productos_nuevos"], ["queque"])
        queque = Producto.objects.get(nombre="queque")
        self.assertFalse(queque.confirmado)
        self.assertEqual((queque.categoria, queque.primera_fecha), ("3", DIA))
        self.assertEqual(Venta.objects.get(producto=queque).cantidad, 4.0)
        # Fuera del motor: la producción del día siguiente no lo trae.
        siguiente = Produccion.objects.filter(empresa=self.empresa).first()
        self.assertFalse(siguiente.filas.filter(producto=queque).exists())
        productos = {p["nombre"]: p for p in self.cliente.get("/api/productos").json()["productos"]}
        self.assertTrue(productos["queque"]["nuevo"])

    def test_se_corrige_por_su_nombre(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales() + [["768", "queque", "3", 4]])
        correccion = {"local": self.local.id, "producto": "queque", "vendido": 5}
        filas, _ = self.deducir(self.cuerpo(subida["id"], correcciones=[correccion]))
        self.assertEqual(filas[("768", "queque")]["vendido"]["valor"], 5.0)


class CorreccionesTest(BaseCierre):
    def test_no_con_correcciones(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales())
        correcciones = [
            {"local": self.local.id, "producto": self.ids("pan"), "producido": 5},
            {"local": self.local.id, "producto": self.ids("torta"), "producido": 2},
        ]
        filas, _ = self.deducir(self.cuerpo(subida["id"], si=False, correcciones=correcciones))
        pan, berlin, torta = filas[("768", "pan")], filas[("768", "berlin")], filas[("768", "torta")]
        self.assertEqual((pan["producido"], pan["producido_corregido"], pan["estado"]), (5.0, True, "sobro"))
        self.assertEqual((berlin["producido"], berlin["producido_corregido"]), (2.0, False))  # lo aprobado
        self.assertEqual((torta["producido"], torta["estado"], torta["sobro"]), (2.0, "sobro", 1.0))
        self.cerrar(self.cuerpo(subida["id"], si=False, correcciones=correcciones))
        self.assertFalse(Cierre.objects.get().produjo_lo_aprobado)
        self.assertTrue(FilaCierre.objects.get(producto__nombre="pan").producido_corregido)

    def test_lo_vendido_corregido_queda_marcado(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales())
        correcciones = [{"local": self.local.id, "producto": self.ids("berlin"), "vendido": 2}]
        filas, _ = self.deducir(self.cuerpo(subida["id"], correcciones=correcciones))
        berlin = filas[("768", "berlin")]
        self.assertEqual((berlin["vendido"]["valor"], berlin["vendido_origen"]), (2.0, "corregido"))
        self.assertEqual(berlin["estado"], "se_agoto")
        self.cerrar(self.cuerpo(subida["id"], correcciones=correcciones))
        venta = Venta.objects.get(fecha=DIA, producto__nombre="berlin")
        self.assertEqual((venta.cantidad, venta.corregida), (2.0, True))
        self.assertEqual(FilaCierre.objects.get(producto__nombre="berlin").vendido_origen, "corregido")

    def test_quien_acerto_con_un_cambio(self):
        berlin = Produccion.objects.get().filas.get(producto__nombre="berlin")
        self.cliente.patch(f"/api/produccion/filas/{berlin.id}", {"cantidad": 4, "motivo": "evento"}, format="json")
        self.aprobar_todo()
        subida = self.subir_ok([["768", "pan", "1", 3], ["768", "berlin", "1", 4]])
        filas, _ = self.deducir(self.cuerpo(subida["id"]))
        b = filas[("768", "berlin")]
        # Se aprobó 4 contra una propuesta de 2, se produjo lo aprobado y se vendió todo.
        self.assertEqual((b["sugerida"], b["aprobada"], b["estado"], b["acerto"]), (2.0, 4.0, "se_agoto", "cambio"))

    def test_correcciones_que_no_valen(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales())
        casos = [
            [{"local": self.local.id, "producto": self.ids("pan")}],  # nada que corregir
            [{"local": self.local.id, "producto": self.ids("pan"), "vendido": -1}],
            [{"local": 999, "producto": self.ids("pan"), "vendido": 1}],
            [{"local": self.local.id, "producto": "no_esta", "vendido": 1}],
        ]
        for correcciones in casos:
            with self.subTest(correcciones=correcciones):
                r = self.cliente.post("/api/cierre/deducir", self.cuerpo(subida["id"], correcciones=correcciones),
                                      format="json")
                self.assertEqual(r.status_code, 400, r.content)


class DosLocalesTest(BaseCierre):
    locales = ("Centro", "Norte")

    def test_correcciones_distintas_por_local(self):
        self.aprobar_todo()
        centro, norte = self.empresa.locales.order_by("id")
        subida = self.subir_ok([["Centro", "pan", "1", 3], ["Norte", "pan", "1", 1],
                                ["Centro", "berlin", "1", 2], ["Norte", "berlin", "1", 2]])
        correcciones = [
            {"local": centro.id, "producto": self.ids("pan"), "producido": 4},
            {"local": norte.id, "producto": self.ids("pan"), "vendido": 2},
        ]
        filas, _ = self.deducir(self.cuerpo(subida["id"], si=False, correcciones=correcciones))
        self.assertEqual(len(filas), 6)
        pc, pn = filas[("Centro", "pan")], filas[("Norte", "pan")]
        self.assertEqual((pc["producido"], pc["vendido"]["valor"], pc["estado"]), (4.0, 3.0, "sobro"))
        self.assertEqual((pn["producido"], pn["vendido"]["valor"], pn["vendido_origen"]), (3.0, 2.0, "corregido"))
        self.cerrar(self.cuerpo(subida["id"], si=False, correcciones=correcciones))
        self.assertEqual(Venta.objects.get(fecha=DIA, local=norte, producto__nombre="pan").cantidad, 2.0)
        self.assertEqual(Venta.objects.get(fecha=DIA, local=centro, producto__nombre="pan").cantidad, 3.0)


class ColumnasCambiadasTest(BaseCierre):
    def test_otro_encabezado_pide_reasignar(self):
        self.aprobar_todo()
        r = self.subir(archivo_del_dia([["768", "pan", "1", 3]], columnas=("dia", "sucursal", "articulo", "familia", "unidades")))
        self.assertEqual(r.status_code, 201)
        datos = r.json()
        self.assertTrue(datos["faltan_columnas"])
        self.assertEqual(datos["columnas"], ["dia", "sucursal", "articulo", "familia", "unidades"])
        self.assertEqual(datos["asignacion"]["cantidad"], "unidades")
        self.assertEqual(len(self.archivos_en_media()), 1)  # el original espera la asignación

        asignacion = {"fecha": "dia", "local": "sucursal", "producto": "articulo", "categoria": "familia",
                      "cantidad": "unidades"}
        r = self.cliente.post(f"/api/cierre/archivo/{datos['id']}/asignacion", {"asignacion": asignacion}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertFalse(r.json()["faltan_columnas"])
        self.assertEqual(r.json()["lineas_del_dia"], 1)
        self.assertEqual(self.archivos_en_media(), [])
        filas, _ = self.deducir(self.cuerpo(datos["id"]))
        self.assertEqual(filas[("768", "pan")]["vendido"]["valor"], 3.0)

    def test_lineas_con_problemas_del_dia(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales() + [["768", "pan", "1", -2]])
        self.assertEqual(subida["problemas"][0]["codigo"], "cantidad_negativa")
        self.cerrar(self.cuerpo(subida["id"]))
        self.assertEqual(LineaProblema.objects.filter(archivo_id=subida["id"]).count(), 1)
        siguiente = Produccion.objects.filter(empresa=self.empresa).first()
        self.assertEqual(siguiente.filas.get(producto__nombre="pan").lineas_descartadas, 1)


class DiaRaroTest(BaseCierre):
    def test_queda_guardado(self):
        self.aprobar_todo()
        subida = self.subir_ok(self.filas_normales())
        _, datos = self.deducir(self.cuerpo(subida["id"], dia_raro="evento_cerca"))
        self.assertIn("El día fuera de lo normal se guarda, pero el motor todavía no lo usa.", datos["avisos"])
        r = self.cerrar(self.cuerpo(subida["id"], dia_raro="evento_cerca"))
        self.assertEqual(r.json()["cierre"]["dia_raro"], "evento_cerca")
        self.assertEqual(Cierre.objects.get().dia_raro, "evento_cerca")
        r = self.cliente.post("/api/cierre/deducir", self.cuerpo(subida["id"], dia_raro="lluvia"), format="json")
        self.assertEqual(r.status_code, 400)  # sin texto libre


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class DemoTest(ConMediaTemporal, TestCase):
    """La demo: aprobar el 26-06-2024, cerrarlo con `dia_2024-06-26.csv` y «sí», y recibir la
    producción del 27-06-2024."""

    @classmethod
    def setUpTestData(cls):
        _, cls.empresa, cliente = crear_cuenta()
        subir_historia(cliente, archivo_demo("tienda_demo.csv"), nombre="tienda_demo.csv")
        confirmar_y_aprender(cls, cliente)
        p = cliente.get("/api/produccion").json()
        for fila_id in p["faltan_numeros"]:  # el 860, por encargo
            cliente.patch(f"/api/produccion/filas/{fila_id}", {"cantidad": 0.5}, format="json")
        cls.aprobada = cliente.post("/api/produccion/aprobar", format="json").json()
        archivo = SimpleUploadedFile("dia_2024-06-26.csv", archivo_demo("dia_2024-06-26.csv"))
        cls.subida = cliente.post("/api/cierre/archivo", {"archivo": archivo}, format="multipart").json()
        cuerpo = {"archivo": cls.subida["id"], "no_abrio": False, "produjo_lo_aprobado": True}
        cls.borrador = cliente.post("/api/cierre/deducir", cuerpo, format="json").json()
        with cls.captureOnCommitCallbacks(execute=True):
            cls.guardado = cliente.post("/api/cierre", cuerpo, format="json").json()
        cls.panel = cliente.get("/api/panel").json()
        cls.siguiente = cliente.get("/api/produccion").json()

    def test_el_archivo_del_dia(self):
        self.assertEqual(self.aprobada["estado"], "aprobada")
        self.assertEqual(self.subida["fecha"], "2024-06-26")
        self.assertEqual(self.subida["lineas_del_dia"], 33)
        self.assertEqual(self.subida["otras_fechas"], {"lineas": 0, "fechas": []})
        self.assertEqual(self.subida["productos_nuevos"], [])

    def test_33_productos_con_estado(self):
        productos = self.borrador["productos"]
        self.assertEqual(len(productos), 33)
        estados = {p["estado"] for p in productos}
        self.assertTrue(estados <= {"revisar_datos", "no_se_produjo", "se_agoto", "quedo_bien", "sobro"})
        self.assertTrue(all(p["producido"] == p["aprobada"] for p in productos))  # «sí»
        self.assertTrue(all(p["vendido_origen"] == "archivo" for p in productos))
        self.assertEqual(len(FilaCierre.objects.filter(cierre__produccion__empresa=self.empresa)), 33)

    def test_la_corrida_nueva_sugiere_el_27(self):
        self.assertEqual(self.guardado["cierre"]["fecha"], "2024-06-26")
        corrida = Corrida.objects.filter(empresa=self.empresa).first()
        self.assertEqual(corrida.estado, "listo", corrida.error)
        self.assertEqual(corrida.motivo, "cierre")
        self.assertEqual(corrida.resultado["manana"], "2024-06-27")
        self.assertEqual(corrida.resultado["dias_historia"], 91)
        self.assertEqual(self.siguiente["fecha"], "2024-06-27")
        self.assertEqual(self.siguiente["pestanas"]["todos"], 33)
        self.assertEqual(self.panel["paso"], "aprobar")
        self.assertEqual(self.panel["fecha"], "2024-06-27")
