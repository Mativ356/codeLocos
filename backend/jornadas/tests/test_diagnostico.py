"""¿Me sirve? `GET /api/diagnostico` (T038, RF-022, RF-023).

La demo es la tienda 768, la mediana de `docs/mejora-por-tienda.md`: mejora 20,1 %, WAPE 0,491
contra 0,614 del dueño.
"""
from django.test import TestCase

from jornadas.models import Corrida
from jornadas.motor import a_json
from justo.pruebas import (ConMediaTemporal, archivo_demo, confirmar_y_aprender, crear_cuenta, motor_demo,
                           subir_historia)
from produccion.nucleo import NOMBRES


def demo_desde(fecha):
    """`tienda_demo.csv` solo desde `fecha` (las fechas van como AAAA-MM-DD al comienzo de la línea)."""
    lineas = archivo_demo("tienda_demo.csv").decode("utf-8").splitlines(keepends=True)
    return "".join([lineas[0]] + [l for l in lineas[1:] if l[:10] >= fecha]).encode("utf-8")


class DemoTest(ConMediaTemporal, TestCase):
    @classmethod
    def setUpTestData(cls):
        _, cls.empresa, cliente = crear_cuenta()
        revision = subir_historia(cliente, archivo_demo("tienda_demo.csv"), nombre="tienda_demo.csv")
        assert revision.json()["veredicto"] == "aprobado", revision.json()
        confirmar_y_aprender(cls, cliente)
        cls.respuesta = cliente.get("/api/diagnostico")
        cls.datos = cls.respuesta.json()

    def test_la_mejora_de_la_demo(self):
        self.assertEqual(self.respuesta.status_code, 200)
        d = self.datos["diagnostico"]
        self.assertEqual(round(d["mejora"], 4), 0.2009)
        self.assertEqual(round(d["mejora"], 3), 0.201)
        self.assertEqual(round(d["wape_agente"], 3), 0.491)
        self.assertEqual(round(d["wape_dueno"], 3), 0.614)
        self.assertEqual(d["calibracion"], ["2024-05-01", "2024-05-28"])
        self.assertEqual(d["evaluacion"], ["2024-05-29", "2024-06-25"])
        self.assertEqual(d["etiqueta"], "medido")

    def test_franja_dias_y_conteo(self):
        self.assertEqual(self.datos["franja"], "motor")
        self.assertEqual(self.datos["dias_historia"], 90)
        self.assertEqual(self.datos["semanas_faltantes"], 0)
        self.assertEqual(self.datos["manana"], "2024-06-26")
        self.assertEqual(
            self.datos["conteo"],
            {"motor": 32, "método del dueño": 0, "historia insuficiente": 0, "sin sugerencia": 1},
        )

    def test_las_cifras_son_las_del_motor(self):
        _, resultado = motor_demo()
        self.assertEqual(self.datos["diagnostico"], a_json(resultado.diagnostico))
        self.assertEqual(self.datos["conteo"], resultado.conteo)

    def test_tipos_de_demanda_que_no_le_ganan_al_dueno(self):
        """La demo no trae ninguno (`medido`): los 3 tipos le ganan al dueño en las 4 semanas de
        evaluación y ningún producto queda con «método del dueño». No se inventa el caso: se
        verifica con los `por_tipo` y el conteo que entrega el motor."""
        por_tipo = self.datos["diagnostico"]["por_tipo"]
        self.assertEqual([t["tipo"] for t in por_tipo], ["errática", "intermitente", "pareja"])
        self.assertEqual(sum(t["series"] for t in por_tipo), 33)
        for tipo in por_tipo:
            with self.subTest(tipo=tipo["tipo"]):
                self.assertNotEqual(tipo["modelo"], NOMBRES["dueno"])
                self.assertLess(tipo["wape_agente"], tipo["wape_dueno"])
        self.assertEqual(self.datos["conteo"]["método del dueño"], 0)

    def test_costos_supuestos_y_etiquetas(self):
        self.assertEqual(
            self.datos["costos"],
            {"escenario": "Panadería: margen 60 %, lo que sobra se bota",
             "texto": "valor típico de tu rubro", "etiqueta": "supuesto"},
        )
        self.assertEqual(self.datos["supuestos"], ["Escenario de costos: Panadería: margen 60 %, lo que sobra se bota."])
        self.assertEqual(
            self.datos["avisos"],
            ["La tabla no trae día completo y fracción con stock: los quiebres no se corrigieron."],
        )
        etiquetas = self.datos["etiquetas"]
        for campo in ("dias_historia", "semanas_faltantes", "diagnostico.mejora", "diagnostico.wape_agente",
                      "diagnostico.por_tipo[].wape_dueno", "conteo.*"):
            self.assertEqual(etiquetas[campo], "medido", campo)
        self.assertEqual(etiquetas["costos"], "supuesto")


class HistoriaCortaTest(ConMediaTemporal, TestCase):
    def setUp(self):
        _, self.empresa, self.cliente = crear_cuenta()

    def test_sesenta_dias_sin_diagnostico_y_cinco_semanas_faltantes(self):
        revision = subir_historia(self.cliente, demo_desde("2024-04-27"))
        self.assertEqual(revision.json()["resumen"]["dias"], 60)
        confirmar_y_aprender(self, self.cliente)
        datos = self.cliente.get("/api/diagnostico").json()
        self.assertEqual(datos["franja"], "metodo del dueno")
        self.assertEqual(datos["dias_historia"], 60)
        self.assertEqual(datos["semanas_faltantes"], 5)  # ⌈(90 − 60) / 7⌉
        self.assertIsNone(datos["diagnostico"])
        self.assertEqual(datos["conteo"]["método del dueño"], 33)

    def test_sin_corrida_lista(self):
        r = self.cliente.get("/api/diagnostico")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "sin_diagnostico")
        Corrida.objects.create(empresa=self.empresa, motivo="productos_confirmados", proceso="x",
                               estado=Corrida.Estado.FALLO)
        self.assertEqual(self.cliente.get("/api/diagnostico").json()["error"], "sin_diagnostico")

    def test_cada_empresa_ve_el_suyo(self):
        subir_historia(self.cliente, demo_desde("2024-04-27"))
        confirmar_y_aprender(self, self.cliente)
        _, _, otro = crear_cuenta(correo="otra@ejemplo.cl")
        self.assertEqual(otro.get("/api/diagnostico").json()["error"], "sin_diagnostico")
