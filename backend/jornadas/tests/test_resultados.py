"""Cómo resultó (T053, RF-042 a RF-044, RN-009, RN-010).

`ArmadoTest` cierra a mano un día con números elegidos para que cada regla se vea: 20 días de
historia con 10 ventas diarias de cada producto (franja «método del dueño», propuesta 10), una
cantidad cambiada con su motivo y la respuesta «no», con lo producido escrito producto por
producto. `DemoTest` cierra el 26-06-2024 de la demo con un cambio hecho a mano.
"""
from datetime import date, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from jornadas.models import FilaCierre
from jornadas.tests.test_cierre import archivo_del_dia
from justo.pruebas import (ConMediaTemporal, archivo_demo, confirmar_y_aprender, crear_cuenta, csv_ventas,
                           subir_historia)
from ventas.models import Producto

INICIO = date(2024, 4, 1)
DIA = INICIO + timedelta(days=20)  # el día que se cierra
# Los de un día. «116» y «44» van por texto: «116» antes que «44» (RF-024).
PRODUCTOS = ("alfajor", "berlin", "116", "44", "empanada", "facturas", "galleta", "hallulla")

# Lo producido y lo vendido el día que se cierra, y lo que debe salir (RN-009), a mano.
DIA_CERRADO = {
    #             producido, vendido, sobró, estado
    "alfajor":   (10, 4, 6.0, "sobro"),
    "berlin":    (10, 6, 4.0, "sobro"),
    "116":       (10, 6, 4.0, "sobro"),
    "44":        (10, 6, 4.0, "sobro"),
    "empanada":  (10, 10, 0.0, "se_agoto"),
    "facturas":  (10, 9, 1.0, "quedo_bien"),  # sobró justo el 10 %
    "galleta":   (0, 0, 0.0, "no_se_produjo"),
    "hallulla":  (5, 7, None, "revisar_datos"),  # se vendió más de lo producido
}


def historia():
    filas = []
    for i in range(20):
        fecha = (INICIO + timedelta(days=i)).isoformat()
        filas += [[fecha, "768", p, "1", 10] for p in PRODUCTOS]
        filas.append([fecha, "768", "torta", "2", 1])
    return csv_ventas(filas)


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class BaseResultados(ConMediaTemporal, TestCase):
    def setUp(self):
        self.usuario, self.empresa, self.cliente = crear_cuenta()
        subir_historia(self.cliente, historia())
        Producto.objects.filter(nombre="torta").update(duracion="varios_dias")
        assert confirmar_y_aprender(self, self.cliente).status_code == 202
        self.local = self.empresa.locales.get()

    def id_de(self, nombre):
        return Producto.objects.get(empresa=self.empresa, nombre=nombre).id

    def fila_produccion(self, nombre):
        filas = self.cliente.get("/api/produccion").json()["locales"][0]["filas"]
        return next(f for f in filas if f["producto"]["nombre"] == nombre)

    def cerrar(self, filas, **cuerpo):
        r = self.cliente.post("/api/cierre/archivo", {"archivo": archivo_del_dia(filas)}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        cuerpo = {"archivo": r.json()["id"], "no_abrio": False, "produjo_lo_aprobado": True, **cuerpo}
        with self.captureOnCommitCallbacks(execute=True):
            r = self.cliente.post("/api/cierre", cuerpo, format="json")
        self.assertEqual(r.status_code, 201, r.content)

    def resultados(self):
        r = self.cliente.get("/api/resultados")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()


class ArmadoTest(BaseResultados):
    def setUp(self):
        super().setUp()
        facturas = self.fila_produccion("facturas")
        self.assertEqual(facturas["propuesta"]["valor"], 10.0)
        r = self.cliente.patch(f"/api/produccion/filas/{facturas['id']}", {"cantidad": 12, "motivo": "evento"},
                               format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.cliente.post("/api/produccion/aprobar", format="json").status_code, 200)
        filas = [["768", p, "1", vendido] for p, (_, vendido, _, _) in DIA_CERRADO.items() if vendido]
        filas.append(["768", "torta", "2", 1])
        correcciones = [{"local": self.local.id, "producto": self.id_de(p), "producido": producido}
                        for p, (producido, _, _, _) in DIA_CERRADO.items()]
        self.cerrar(filas, produjo_lo_aprobado=False, correcciones=correcciones, dia_raro="clima_extremo")
        self.datos = self.resultados()
        self.por_nombre = {p["producto"]["nombre"]: p for p in self.datos["productos"]}

    def test_el_dia_y_sus_filas(self):
        self.assertEqual(self.datos["fecha"], DIA.isoformat())
        self.assertFalse(self.datos["no_abrio"])
        self.assertFalse(self.datos["produjo_lo_aprobado"])
        self.assertEqual(self.datos["dia_raro"], "clima_extremo")
        self.assertEqual(len(self.datos["productos"]), 9)
        for nombre, (producido, vendido, sobro, estado) in DIA_CERRADO.items():
            with self.subTest(nombre=nombre):
                p = self.por_nombre[nombre]
                self.assertEqual(p["producido"], producido)
                self.assertEqual(p["vendido"]["valor"], vendido)
                self.assertEqual(p["sobro"], sobro)
                self.assertEqual(p["estado"], estado)
        # «galleta» no tuvo líneas: vendió 0, supuesto.
        self.assertEqual(self.por_nombre["galleta"]["vendido"], {"valor": 0.0, "etiqueta": "supuesto"})
        # Varios días sin lo producido: sin estado.
        torta = self.por_nombre["torta"]
        self.assertEqual((torta["tipo"], torta["producido"], torta["estado"]), ("varios_dias", None, None))

    def test_el_orden_es_el_de_la_produccion(self):
        orden = [p["producto"]["nombre"] for p in self.datos["productos"]]
        produccion = [f["producto"]["nombre"] for f in self.cliente.get("/api/produccion").json()["locales"][0]["filas"]]
        # La producción ya es la del día siguiente, con los mismos productos y en el mismo orden.
        self.assertEqual(orden, produccion)

    def test_resumen(self):
        self.assertEqual(self.datos["resumen"], {
            "quedaron_bien": 1, "sobraron": 4, "se_agotaron": 1, "no_se_produjo": 1, "revisar_datos": 1,
            "sin_estado": 1,
            "total_sobro": 19.0,  # 6 + 4 + 4 + 4 + 0 + 1 + 0; «revisar datos» no suma
        })

    def test_destacados_con_desempate_por_nombre(self):
        mas = [(p["producto"]["nombre"], p["sobro"]) for p in self.datos["destacados"]["mas_sobraron"]]
        # Tres empatan en 4: van «116», «44» y «berlin», y solo caben los dos primeros.
        self.assertEqual(mas, [("alfajor", 6.0), ("116", 4.0), ("44", 4.0)])
        agotados = [p["producto"]["nombre"] for p in self.datos["destacados"]["se_agotaron"]]
        self.assertEqual(agotados, ["empanada"])
        # Los destacados traen la misma fila que `productos`.
        self.assertEqual(self.datos["destacados"]["se_agotaron"][0], self.por_nombre["empanada"])

    def test_quien_acerto_donde_hubo_cambio(self):
        facturas = self.por_nombre["facturas"]
        # Propuesta 10, aprobado 12, producido 10 y vendido 9: sin agotar, la más cercana a 9 es la
        # propuesta (a 1 contra 3) (RN-010).
        self.assertEqual((facturas["sugerida"], facturas["aprobada"]), (10.0, 12.0))
        self.assertTrue(facturas["producido_corregido"])
        self.assertEqual((facturas["cambiada"], facturas["motivo"], facturas["acerto"]), (True, "evento", "sugerencia"))
        for nombre in ("alfajor", "empanada", "hallulla"):
            with self.subTest(nombre=nombre):
                p = self.por_nombre[nombre]
                self.assertEqual((p["cambiada"], p["motivo"], p["acerto"]), (False, None, None))

    def test_aviso_motor_y_etiquetas(self):
        self.assertEqual(
            self.datos["aviso_motor"],
            "Lo producido y lo agotado se guardan, pero el motor todavía no los usa: sin la hora del "
            "agotado no se sabe cuánto faltó.",
        )
        etiquetas = self.datos["etiquetas"]
        self.assertEqual(etiquetas["resumen.*"], "medido")
        self.assertEqual(etiquetas["productos[].vendido"], "medido")
        self.assertEqual(etiquetas["productos[].vendido (origen sin_lineas)"], "supuesto")
        self.assertEqual(etiquetas["productos[].estado = se_agoto"], "estimado")
        self.assertEqual(etiquetas["productos[].acerto"], "medido")
        self.assertEqual(etiquetas["productos[].acerto (se agotó)"], "estimado")
        self.assertEqual(etiquetas["umbral_quedo_bien"], "supuesto")


class UltimoDiaTest(BaseResultados):
    def test_sin_cierre(self):
        r = self.cliente.get("/api/resultados")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "sin_cierre")

    def test_es_el_ultimo_dia_cerrado(self):
        self.cliente.post("/api/produccion/aprobar", format="json")
        self.cerrar([["768", p, "1", 10] for p in PRODUCTOS])
        self.assertEqual(self.resultados()["fecha"], DIA.isoformat())
        # Se aprueba y cierra el día siguiente: ahora es ese.
        self.assertEqual(self.cliente.post("/api/produccion/aprobar", format="json").status_code, 200)
        filas = [["768", p, "1", 3] for p in PRODUCTOS]
        r = self.cliente.post("/api/cierre/archivo", {"archivo": archivo_del_dia(filas, fecha=DIA + timedelta(days=1))},
                              format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        with self.captureOnCommitCallbacks(execute=True):
            self.cliente.post("/api/cierre", {"archivo": r.json()["id"], "no_abrio": False,
                                              "produjo_lo_aprobado": True}, format="json")
        datos = self.resultados()
        self.assertEqual(datos["fecha"], (DIA + timedelta(days=1)).isoformat())
        self.assertEqual(datos["resumen"]["sobraron"], 8)

    def test_volver_a_cerrar_muestra_el_cierre_nuevo(self):
        self.cliente.post("/api/produccion/aprobar", format="json")
        self.cerrar([["768", p, "1", 10] for p in PRODUCTOS])
        self.assertEqual(self.resultados()["resumen"]["se_agotaron"], 8)
        self.cerrar([["768", p, "1", 2] for p in PRODUCTOS])
        self.assertEqual(self.resultados()["resumen"]["sobraron"], 8)
        self.assertEqual(self.resultados()["resumen"]["total_sobro"], 64.0)

    def test_el_local_no_abrio(self):
        self.cliente.post("/api/produccion/aprobar", format="json")
        with self.captureOnCommitCallbacks(execute=True):
            r = self.cliente.post("/api/cierre", {"no_abrio": True}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        datos = self.resultados()
        self.assertTrue(datos["no_abrio"])
        self.assertIsNone(datos["produjo_lo_aprobado"])
        self.assertEqual({p["estado"] for p in datos["productos"]}, {"no_abrio"})
        self.assertEqual(datos["destacados"], {"mas_sobraron": [], "se_agotaron": []})
        self.assertEqual(sum(v for k, v in datos["resumen"].items() if k != "total_sobro"), 0)

    def test_otra_empresa_no_lo_ve(self):
        self.cliente.post("/api/produccion/aprobar", format="json")
        self.cerrar([["768", p, "1", 10] for p in PRODUCTOS])
        _, _, otro = crear_cuenta(correo="otra@ejemplo.cl")
        self.assertEqual(otro.get("/api/resultados").json()["error"], "sin_cierre")


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class DemoTest(ConMediaTemporal, TestCase):
    """La demo: el 26-06-2024 con dos cantidades cambiadas a mano, cerrado con
    `dia_2024-06-26.csv` y «sí». La empresa no vende en unidades: se compara con 1 decimal.

    - El 280: propuesta 2,2; se aprueban 4,5 (evento) y se venden 4,1.
    - El 834: propuesta 1,8; se aprueban 1,2 (clima) y se venden 1,2.
    """

    CAMBIOS = {"280": (4.5, "evento"), "834": (1.2, "clima")}

    @classmethod
    def setUpTestData(cls):
        _, cls.empresa, cliente = crear_cuenta()
        subir_historia(cliente, archivo_demo("tienda_demo.csv"), nombre="tienda_demo.csv")
        confirmar_y_aprender(cls, cliente)
        produccion = cliente.get("/api/produccion").json()
        for fila_id in produccion["faltan_numeros"]:  # el 860, por encargo
            cliente.patch(f"/api/produccion/filas/{fila_id}", {"cantidad": 0.5}, format="json")
        for fila in produccion["locales"][0]["filas"]:
            if fila["producto"]["nombre"] in cls.CAMBIOS:
                cantidad, motivo = cls.CAMBIOS[fila["producto"]["nombre"]]
                cliente.patch(f"/api/produccion/filas/{fila['id']}", {"cantidad": cantidad, "motivo": motivo},
                              format="json")
        cliente.post("/api/produccion/aprobar", format="json")
        archivo = SimpleUploadedFile("dia_2024-06-26.csv", archivo_demo("dia_2024-06-26.csv"))
        subida = cliente.post("/api/cierre/archivo", {"archivo": archivo}, format="multipart").json()
        cuerpo = {"archivo": subida["id"], "no_abrio": False, "produjo_lo_aprobado": True}
        with cls.captureOnCommitCallbacks(execute=True):
            cliente.post("/api/cierre", cuerpo, format="json")
        cls.datos = cliente.get("/api/resultados").json()
        cls.por_nombre = {p["producto"]["nombre"]: p for p in cls.datos["productos"]}

    def test_el_cambio_que_acerto(self):
        p = self.por_nombre["280"]
        self.assertEqual((p["sugerida"], p["aprobada"], p["producido"], p["vendido"]["valor"]), (2.2, 4.5, 4.5, 4.1))
        # Sobró 0,4 de 4,5 (8,9 %): quedó bien. Sin agotar, 4,5 queda a 0,4 de lo vendido y 2,2 a 1,9.
        self.assertEqual((p["sobro"], p["estado"]), (0.4, "quedo_bien"))
        self.assertEqual((p["cambiada"], p["motivo"], p["acerto"]), (True, "evento", "cambio"))

    def test_agotado_con_menos_de_lo_sugerido_no_se_sabe(self):
        p = self.por_nombre["834"]
        self.assertEqual((p["sugerida"], p["aprobada"], p["vendido"]["valor"]), (1.8, 1.2, 1.2))
        self.assertEqual((p["sobro"], p["estado"]), (0.0, "se_agoto"))
        self.assertEqual((p["cambiada"], p["motivo"], p["acerto"]), (True, "clima", "no_se_sabe"))

    def test_sin_cambio_no_hay_acierto(self):
        sin_cambio = [p for n, p in self.por_nombre.items() if n not in self.CAMBIOS]
        self.assertEqual(len(sin_cambio), 31)
        self.assertTrue(all(not p["cambiada"] and p["acerto"] is None and p["motivo"] is None for p in sin_cambio))
        # El 860 no tenía propuesta: se escribió 0,5 sin que cuente como cambio.
        self.assertEqual((self.por_nombre["860"]["sugerida"], self.por_nombre["860"]["aprobada"]), (None, 0.5))

    def test_resumen_y_destacados(self):
        self.assertEqual(self.datos["fecha"], "2024-06-26")
        # Contado a mano desde el archivo del día y la producción aprobada.
        self.assertEqual(self.datos["resumen"], {
            "quedaron_bien": 1, "sobraron": 20, "se_agotaron": 7, "no_se_produjo": 1, "revisar_datos": 4,
            "sin_estado": 0, "total_sobro": 7.9,
        })
        mas = [(p["producto"]["nombre"], p["sobro"]) for p in self.datos["destacados"]["mas_sobraron"]]
        # El 541 sobró 1,3; el 120 y el 188 empatan en 0,6 y van por nombre.
        self.assertEqual(mas, [("541", 1.3), ("120", 0.6), ("188", 0.6)])
        agotados = [p["producto"]["nombre"] for p in self.datos["destacados"]["se_agotaron"]]
        self.assertEqual(agotados, ["191", "229", "44", "666", "834", "836", "860"])

    def test_aviso_motor(self):
        self.assertIn("el motor todavía no los usa", self.datos["aviso_motor"])
        self.assertEqual(FilaCierre.objects.filter(cierre__produccion__empresa=self.empresa).count(), 33)
