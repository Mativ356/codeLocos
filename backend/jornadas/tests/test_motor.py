"""El motor corriendo para una empresa: tabla, corridas, fallos y producción (T035, D9, D10).

Las historias son cortas (20 días, franja «método del dueño»), así que el motor responde al tiro.
La demo con el motor completo está en `test_igualdad.py`.
"""
from datetime import date, timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from jornadas import motor
from jornadas.models import Corrida, FilaProduccion, Produccion
from justo.pruebas import ConMediaTemporal, confirmar_y_aprender, crear_cuenta, csv_ventas, subir_historia
from produccion import generico
from ventas.models import Producto

INICIO = date(2024, 4, 1)


def dia(i):
    return INICIO + timedelta(days=i)


def historia(productos, dias=20, local="768"):
    """`productos`: nombre → (categoría, función día → cantidad o None si no hay línea)."""
    filas = []
    for i in range(dias):
        for nombre, (categoria, cantidad) in productos.items():
            valor = cantidad(i)
            if valor is not None:
                filas.append([dia(i).isoformat(), local, nombre, categoria, valor])
    return csv_ventas(filas)


def pan_y_torta():
    """El pan vende los días 0 a 18; la torta, todos los días: es la única que vende el día 19."""
    return historia({
        "pan": ("1", lambda i: 3 if i < 19 else None),
        "torta": ("2", lambda i: i % 3 + 1),
    })


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class BaseMotor(ConMediaTemporal, TestCase):
    def setUp(self):
        self.usuario, self.empresa, self.cliente = crear_cuenta()

    def cargar(self, contenido):
        revision = subir_historia(self.cliente, contenido)
        self.assertIn(revision.json()["veredicto"], ("aprobado", "aprobado_con_observaciones"), revision.json())

    def producto(self, nombre):
        return Producto.objects.get(empresa=self.empresa, nombre=nombre)

    def cambiar(self, nombres, **cambios):
        ids = [self.producto(n).id for n in nombres]
        r = self.cliente.patch("/api/productos", {"ids": ids, **cambios}, format="json")
        self.assertEqual(r.status_code, 200, r.content)


class TablaParaMotorTest(BaseMotor):
    def test_solo_entran_los_de_un_dia_confirmados_que_se_venden(self):
        self.cargar(historia({
            "pan": ("1", lambda i: 3),
            "torta": ("2", lambda i: 1),
            "queque": ("2", lambda i: 2),
            "propuesta": ("3", lambda i: 4),
        }))
        self.cambiar(["torta"], duracion="varios_dias")
        self.cambiar(["queque"], se_vende=False)
        Producto.objects.filter(empresa=self.empresa).exclude(nombre="propuesta").update(confirmado=True)

        tabla, agregadas = motor.tabla_para_motor(self.empresa)
        self.assertEqual(list(tabla.columns), ["fecha", "local", "producto", "categoria", "cantidad"])
        self.assertEqual(set(tabla["producto"]), {"pan"})
        self.assertEqual(len(tabla), 20)
        self.assertEqual(agregadas, 0)
        # Productos, locales y categorías como texto (D9).
        self.assertEqual(tabla["local"].iloc[0], "768")
        self.assertEqual(tabla["categoria"].iloc[0], "1")
        self.assertEqual(str(tabla["fecha"].dtype), "datetime64[ns]")

    def test_sin_categorias_no_va_la_columna(self):
        filas = [[dia(i).isoformat(), "768", "pan", 3] for i in range(20)]
        self.cargar(csv_ventas(filas, columnas=("fecha", "local", "producto", "cantidad")))
        Producto.objects.filter(empresa=self.empresa).update(confirmado=True)
        tabla, _ = motor.tabla_para_motor(self.empresa)
        self.assertNotIn("categoria", tabla.columns)

    def test_ninguno_entra(self):
        self.cargar(historia({"pan": ("1", lambda i: 3)}))
        with self.assertRaises(motor.SinProductosMotor):
            motor.tabla_para_motor(self.empresa)  # todavía es propuesta

    def test_rango_completo_con_filas_en_cero_en_los_extremos(self):
        # El pan no vende el primer día ni el último; la torta (varios días) sí.
        self.cargar(historia({
            "pan": ("1", lambda i: 3 if 0 < i < 19 else None),
            "torta": ("2", lambda i: 1),
        }))
        self.cambiar(["torta"], duracion="varios_dias")
        Producto.objects.filter(empresa=self.empresa).update(confirmado=True)
        tabla, agregadas = motor.tabla_para_motor(self.empresa)
        self.assertEqual(agregadas, 2)
        self.assertEqual(tabla["fecha"].min().date(), dia(0))
        self.assertEqual(tabla["fecha"].max().date(), dia(19))
        extremos = tabla[tabla["fecha"].dt.date.isin([dia(0), dia(19)])]
        self.assertEqual(extremos["cantidad"].tolist(), [0.0, 0.0])


class RangoCompletoTest(BaseMotor):
    """RN-015: un producto de varios días que es el único que vende el último día no cambia la
    fecha sugerida."""

    def test_la_fecha_sugerida_sigue_a_la_historia(self):
        self.cargar(pan_y_torta())
        self.cambiar(["torta"], duracion="varios_dias")
        r = confirmar_y_aprender(self, self.cliente)
        self.assertEqual(r.status_code, 202, r.content)

        corrida = Corrida.objects.get(empresa=self.empresa)
        self.assertEqual(corrida.estado, Corrida.Estado.LISTO, corrida.error)
        resultado = corrida.resultado
        self.assertEqual(resultado["manana"], dia(20).isoformat())  # no dia(19)
        self.assertEqual(resultado["dias_historia"], 20)
        self.assertEqual(resultado["franja"], "metodo del dueno")
        self.assertEqual(resultado["filas_agregadas"], 1)
        # El motor vio 20 filas del pan (19 + 1 agregada) y no contó ceros: son 1 (D9).
        self.assertEqual(resultado["ceros_asumidos"], 1)
        self.assertIn(
            "1 combinaciones de local, producto y día sin fila se tomaron como venta 0: sin fila = no se vendió.",
            resultado["supuestos"],
        )

        produccion = Produccion.objects.get(empresa=self.empresa)
        self.assertEqual(produccion.fecha, dia(20))
        self.assertEqual(produccion.corrida, corrida)
        self.assertEqual(produccion.estado, Produccion.Estado.PENDIENTE)

    def test_filas_de_un_dia_y_de_varios_dias(self):
        self.cargar(pan_y_torta())
        self.cambiar(["torta"], duracion="varios_dias")
        confirmar_y_aprender(self, self.cliente)
        pan, torta = FilaProduccion.objects.order_by("orden")
        # Un día: las 9 columnas del motor, la sugerida y la propuesta (vende en unidades).
        self.assertEqual(pan.tipo, "un_dia")
        self.assertEqual(pan.orden, 0)
        self.assertEqual(pan.columnas["Producto"], "pan")
        self.assertEqual(pan.columnas["Origen de la sugerencia"], "método del dueño")
        self.assertEqual(len(pan.columnas), 9)
        self.assertEqual(pan.sugerida, 3.0)  # lo del día 13, una semana antes del día 20
        self.assertEqual(pan.propuesta, 3.0)
        # Varios días (RF-026): sin cantidad, con lo vendido el mismo día de la semana anterior.
        self.assertEqual(torta.tipo, "varios_dias")
        self.assertEqual(torta.orden, 1)
        self.assertIsNone(torta.columnas)
        self.assertIsNone(torta.sugerida)
        self.assertIsNone(torta.propuesta)
        self.assertEqual(torta.vendido_semana_pasada, 13 % 3 + 1)

    def test_lineas_descartadas_por_producto(self):
        filas = [[dia(i).isoformat(), "768", "pan", "1", 3] for i in range(20)]
        filas += [[dia(2).isoformat(), "768", "pan", "1", -1], [dia(5).isoformat(), "768", "pan", "1", -2],
                  [dia(5).isoformat(), "768", "pan", "1", "x"]]
        self.cargar(csv_ventas(filas))
        confirmar_y_aprender(self, self.cliente)
        fila = FilaProduccion.objects.get()
        self.assertEqual((fila.lineas_descartadas, fila.dias_descartados), (3, 2))


class UnaCorridaActivaTest(BaseMotor):
    def setUp(self):
        super().setUp()
        self.cargar(pan_y_torta())

    def test_dos_lanzar_seguidos_dejan_una_sola(self):
        primera, nueva = motor.lanzar(self.empresa, Corrida.Motivo.PRODUCTOS_CONFIRMADOS)
        self.assertTrue(nueva)
        segunda, nueva = motor.lanzar(self.empresa, Corrida.Motivo.PRODUCTOS_CONFIRMADOS)
        self.assertFalse(nueva)
        self.assertEqual(segunda, primera)
        self.assertEqual(Corrida.objects.filter(empresa=self.empresa).count(), 1)

    def test_el_panel_dice_aprendiendo(self):
        self.cliente.post("/api/productos/confirmar", format="json")  # on_commit no corre
        panel = self.cliente.get("/api/panel").json()
        self.assertEqual(panel["paso"], "aprendiendo")
        self.assertEqual(panel["corrida"]["estado"], "en_cola")
        self.assertEqual(panel["corrida"]["pasos"], motor.PASOS)
        corrida = self.cliente.get("/api/corrida").json()
        self.assertEqual(corrida["estado"], "en_cola")
        self.assertEqual(corrida["motivo"], "productos_confirmados")
        self.assertIsNone(corrida["error"])

    def test_reintentar_con_una_activa(self):
        self.cliente.post("/api/productos/confirmar", format="json")
        r = self.cliente.post("/api/corrida/reintentar", format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "corrida_activa")


class CorridaAMediasTest(BaseMotor):
    def setUp(self):
        super().setUp()
        self.cargar(pan_y_torta())

    def test_de_otro_proceso_pasa_a_fallo_al_consultarla(self):
        Corrida.objects.create(empresa=self.empresa, motivo="productos_confirmados", proceso="otro")
        with self.assertLogs("justo.jornadas", "WARNING"):
            r = self.cliente.get("/api/corrida")
        self.assertEqual(r.json()["estado"], "fallo")
        self.assertEqual(r.json()["error"], motor.MENSAJE_A_MEDIAS)

    def test_de_mas_de_diez_minutos_pasa_a_fallo_al_consultarla(self):
        Corrida.objects.create(
            empresa=self.empresa, motivo="productos_confirmados", proceso=motor.PROCESO,
            estado=Corrida.Estado.APRENDIENDO, creada=timezone.now() - timedelta(minutes=11),
        )
        with self.assertLogs("justo.jornadas", "WARNING"):
            self.assertEqual(self.cliente.get("/api/corrida").json()["estado"], "fallo")

    def test_de_nueve_minutos_sigue_activa(self):
        Corrida.objects.create(
            empresa=self.empresa, motivo="productos_confirmados", proceso=motor.PROCESO,
            creada=timezone.now() - timedelta(minutes=9),
        )
        self.assertEqual(self.cliente.get("/api/corrida").json()["estado"], "en_cola")

    def test_al_lanzar_otra_la_vieja_pasa_a_fallo(self):
        vieja = Corrida.objects.create(empresa=self.empresa, motivo="productos_confirmados", proceso="otro")
        with self.assertLogs("justo.jornadas", "WARNING"):
            nueva, es_nueva = motor.lanzar(self.empresa, Corrida.Motivo.CIERRE)
        self.assertTrue(es_nueva)
        vieja.refresh_from_db()
        self.assertEqual(vieja.estado, Corrida.Estado.FALLO)
        self.assertEqual(nueva.estado, Corrida.Estado.EN_COLA)

    def test_correr_una_corrida_marcada_fallo_no_hace_nada(self):
        corrida, _ = motor.lanzar(self.empresa, Corrida.Motivo.PRODUCTOS_CONFIRMADOS)
        Corrida.objects.filter(pk=corrida.pk).update(estado=Corrida.Estado.FALLO)
        motor.correr(corrida.id)
        corrida.refresh_from_db()
        self.assertEqual(corrida.estado, Corrida.Estado.FALLO)
        self.assertFalse(Produccion.objects.exists())


class ReintentarTest(BaseMotor):
    def setUp(self):
        super().setUp()
        self.cargar(pan_y_torta())

    def test_falla_y_se_reintenta(self):
        with mock.patch("jornadas.motor.generico.sugerir", side_effect=RuntimeError("se cayó")), \
                self.assertLogs("justo.jornadas", "ERROR"):
            r = confirmar_y_aprender(self, self.cliente)
        self.assertEqual(r.status_code, 202)
        corrida = self.cliente.get("/api/corrida").json()
        self.assertEqual(corrida["estado"], "fallo")
        self.assertEqual(corrida["error"], motor.MENSAJE_FALLO)
        self.assertNotIn("se cayó", corrida["error"])  # el detalle va al log, no a la persona
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "fallo")
        self.assertFalse(Produccion.objects.exists())

        with self.captureOnCommitCallbacks(execute=True):
            r = self.cliente.post("/api/corrida/reintentar", format="json")
        self.assertEqual(r.status_code, 202, r.content)
        self.assertEqual(r.json()["corrida"]["motivo"], "reintento")
        self.assertEqual(self.cliente.get("/api/corrida").json()["estado"], "listo")
        panel = self.cliente.get("/api/panel").json()
        self.assertEqual(panel["paso"], "aprobar")
        self.assertEqual(panel["fecha"], dia(20).isoformat())
        self.assertEqual(panel["produccion"]["fecha"], dia(20).isoformat())
        self.assertTrue(panel["disponible"]["produccion"])

        r = self.cliente.post("/api/corrida/reintentar", format="json")
        self.assertEqual(r.json()["error"], "nada_que_reintentar")

    def test_sin_corrida(self):
        self.assertEqual(self.cliente.get("/api/corrida").json()["error"], "sin_corrida")
        self.assertEqual(self.cliente.post("/api/corrida/reintentar").json()["error"], "sin_corrida")

    def test_poca_historia_tiene_su_mensaje(self):
        resultado = generico.Resultado(
            franja="no alcanza", dias_historia=10, semanas_faltantes=12, manana=dia(20),
            escenario="panaderia", quiebres_corregidos=False, ceros_asumidos=0, supuestos=[],
            avisos=[], filas=[], conteo={},
        )
        with mock.patch("jornadas.motor.generico.sugerir", return_value=resultado), \
                self.assertLogs("justo.jornadas", "ERROR"):
            confirmar_y_aprender(self, self.cliente)
        self.assertIn("menos de 14 días", self.cliente.get("/api/corrida").json()["error"])


class CuentaBorradaTest(BaseMotor):
    def test_no_se_guarda_nada(self):
        self.cargar(pan_y_torta())
        sugerir = generico.sugerir

        def borrar_y_sugerir(tabla, escenario):
            self.usuario.delete()  # la persona borra su cuenta mientras el motor corre
            return sugerir(tabla, escenario)

        with mock.patch("jornadas.motor.generico.sugerir", side_effect=borrar_y_sugerir),                 self.assertLogs("justo.jornadas", "WARNING"):
            confirmar_y_aprender(self, self.cliente)
        self.assertFalse(Corrida.objects.exists())
        self.assertFalse(Produccion.objects.exists())
        self.assertFalse(FilaProduccion.objects.exists())


class ProductosQueNoEntranTest(BaseMotor):
    def test_si_no_entra_ninguno_confirmar_da_409_y_no_confirma_nada(self):
        self.cargar(pan_y_torta())
        self.cambiar(["pan"], duracion="varios_dias")
        self.cambiar(["torta"], se_vende=False)
        r = self.cliente.post("/api/productos/confirmar", format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "sin_productos_motor")
        self.assertFalse(Producto.objects.filter(confirmado=True).exists())
        self.assertFalse(Corrida.objects.exists())

    def test_los_que_ya_no_se_venden_no_tienen_fila(self):
        self.cargar(pan_y_torta())
        self.cambiar(["torta"], se_vende=False)
        confirmar_y_aprender(self, self.cliente)
        self.assertEqual([f.producto.nombre for f in FilaProduccion.objects.all()], ["pan"])
