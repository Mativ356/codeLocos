"""Prueba de igualdad (SC-002, T036): la producción que guarda la app es la del motor genérico.

Con `tienda_demo.csv` subida y confirmada, la producción guardada es igual, fila por fila, a
`generico.sugerir(tabla_para_motor(empresa), "panaderia").filas` (las 9 columnas, el orden y el
local). Además se compara con `generico.sugerir` sobre `tienda_demo.csv` leído directo como
texto, para que un error de `tabla_para_motor` no pase en los dos lados.

**Si falla, se detiene todo** hasta encontrar la diferencia: no se ajustan tolerancias.
El motor corre 3 veces con la demo (unos 18 segundos cada una), una sola vez para toda la clase.
"""
import pandas as pd
from django.test import TestCase, override_settings

from jornadas import motor
from jornadas.models import Corrida, FilaProduccion, Produccion
from justo.pruebas import EJEMPLO, ConMediaTemporal, archivo_demo, crear_cuenta, subir_historia
from produccion import generico


def filas_guardadas(empresa):
    """La producción guardada como las filas de `generico.sugerir`: `Local` y las 9 columnas."""
    produccion = Produccion.objects.get(empresa=empresa)
    return [
        {"Local": fila.local.nombre, **fila.columnas}
        for fila in FilaProduccion.objects.filter(produccion=produccion, tipo="un_dia")
        .select_related("local")
        .order_by("local__nombre", "orden")
    ]


class IgualdadTest(ConMediaTemporal, TestCase):
    @classmethod
    def setUpTestData(cls):
        _, cls.empresa, cliente = crear_cuenta()
        revision = subir_historia(cliente, archivo_demo("tienda_demo.csv"), nombre="tienda_demo.csv")
        assert revision.json()["veredicto"] == "aprobado", revision.json()
        with override_settings(JUSTO_MOTOR_EN_HILO=False), cls.captureOnCommitCallbacks(execute=True):
            cls.confirmar = cliente.post("/api/productos/confirmar", format="json").status_code

        cls.tabla, cls.agregadas = motor.tabla_para_motor(cls.empresa)
        cls.con_tabla = generico.sugerir(cls.tabla, "panaderia")
        cls.directo = pd.read_csv(EJEMPLO / "tienda_demo.csv", dtype=str)
        cls.con_directo = generico.sugerir(cls.directo, "panaderia")

    def test_la_corrida_queda_lista(self):
        self.assertEqual(self.confirmar, 202)
        corrida = Corrida.objects.get(empresa=self.empresa)
        self.assertEqual(corrida.estado, Corrida.Estado.LISTO, corrida.error)
        self.assertEqual(corrida.resultado["franja"], "motor")
        self.assertEqual(corrida.resultado["manana"], "2024-06-26")
        self.assertEqual(corrida.resultado["dias_historia"], 90)
        self.assertEqual(corrida.resultado["filas_agregadas"], 0)
        self.assertEqual(corrida.resultado["conteo"]["motor"], 32)
        self.assertEqual(corrida.resultado["conteo"]["sin sugerencia"], 1)
        self.assertEqual(Produccion.objects.get(empresa=self.empresa).fecha.isoformat(), "2024-06-26")

    def test_igual_al_motor_con_tabla_para_motor(self):
        guardadas = filas_guardadas(self.empresa)
        self.assertEqual(len(guardadas), 33)
        for i, (guardada, esperada) in enumerate(zip(guardadas, self.con_tabla.filas)):
            with self.subTest(fila=i, producto=esperada["Producto"]):
                self.assertEqual(guardada, esperada)
        self.assertEqual(guardadas, self.con_tabla.filas)

    def test_igual_al_motor_con_el_csv_leido_directo(self):
        guardadas = filas_guardadas(self.empresa)
        for i, (guardada, esperada) in enumerate(zip(guardadas, self.con_directo.filas)):
            with self.subTest(fila=i, producto=esperada["Producto"]):
                self.assertEqual(guardada, esperada)
        self.assertEqual(guardadas, self.con_directo.filas)

    def test_el_orden_y_el_local(self):
        filas = list(FilaProduccion.objects.filter(produccion__empresa=self.empresa).order_by("orden"))
        self.assertEqual([f.orden for f in filas], list(range(33)))
        self.assertEqual({f.local.nombre for f in filas}, {"768"})
        self.assertEqual([f.producto.nombre for f in filas], [f["Producto"] for f in self.con_directo.filas])

    def test_la_tabla_es_la_del_archivo(self):
        """Si las dos de arriba fallan juntas, aquí se ve si la diferencia está en la tabla.

        La cantidad del archivo se lee con `float` de Python, que da el número exacto del texto
        (como `ventas/lectura.py`). `pd.to_numeric` no: ver la prueba siguiente.
        """
        def comparable(tabla):
            t = pd.DataFrame({
                "fecha": pd.to_datetime(tabla["fecha"], format="%Y-%m-%d").dt.date,
                "local": tabla["local"].astype(str),
                "producto": tabla["producto"].astype(str),
                "categoria": tabla["categoria"].astype(str),
                "cantidad": tabla["cantidad"].map(float),
            })
            return t.sort_values(["local", "producto", "fecha"]).reset_index(drop=True)

        self.assertEqual(self.agregadas, 0)
        pd.testing.assert_frame_equal(comparable(self.tabla), comparable(self.directo), check_exact=True)

    def test_pandas_lee_distinto_el_ultimo_digito_y_la_produccion_no_cambia(self):
        """`medido` (2026-12-07): el CSV de la demo trae 15 cantidades con 17 dígitos
        («1.3599999999999999»). `pd.to_numeric`, que usa el motor al leer el CSV directo, da
        1.36 en esa y se aleja en el último dígito en las 15; `float` da el número exacto del
        texto, y es lo que guarda la app. Las filas del motor salen iguales con las dos lecturas
        (las pruebas de igualdad de arriba), así que esta diferencia no cambia la producción.
        """
        texto = self.directo["cantidad"]
        distintas = pd.to_numeric(texto) != texto.map(float)
        self.assertEqual(int(distintas.sum()), 15)
        self.assertTrue(all(repr(float(s)) == s for s in texto[distintas]))

    def test_la_propuesta_es_la_sugerida_con_un_decimal(self):
        # La demo no vende en unidades (RN-003): la propuesta es la sugerida tal como se muestra.
        self.empresa.refresh_from_db()
        self.assertFalse(self.empresa.vende_en_unidades)
        for fila in FilaProduccion.objects.filter(produccion__empresa=self.empresa):
            with self.subTest(producto=fila.producto.nombre):
                self.assertEqual(fila.propuesta, fila.sugerida)
        sin_sugerencia = FilaProduccion.objects.filter(produccion__empresa=self.empresa, sugerida__isnull=True)
        self.assertEqual(sin_sugerencia.count(), 1)
        self.assertIsNone(sin_sugerencia.get().propuesta)
