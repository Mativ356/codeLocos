"""Cuánto tarda en aprender con la demo (T058, SC-006): menos de 60 s desde `confirmar`.

Con el hilo real del motor (D10), como en el servidor: `TransactionTestCase` confirma de verdad,
así `on_commit` lanza el hilo, y la prueba consulta `GET /api/corrida` como lo haría la pantalla.
"""
import threading
import time

from django.test import TransactionTestCase, override_settings

from justo.pruebas import ConMediaTemporal, archivo_demo, crear_cuenta, subir_historia

LIMITE = 60  # segundos (SC-006)


@override_settings(JUSTO_MOTOR_EN_HILO=True)
class TiempoDeAprenderTest(ConMediaTemporal, TransactionTestCase):
    def test_la_demo_aprende_en_menos_de_60_segundos(self):
        _, _, cliente = crear_cuenta()
        revision = subir_historia(cliente, archivo_demo("tienda_demo.csv"), nombre="tienda_demo.csv")
        self.assertEqual(revision.status_code, 200, revision.content)

        inicio = time.monotonic()
        r = cliente.post("/api/productos/confirmar", format="json")
        self.assertEqual(r.status_code, 202, r.content)
        corrida = r.json()["corrida"]
        hilo = next(h for h in threading.enumerate() if h.name == f"motor-{corrida['id']}")
        while time.monotonic() - inicio < LIMITE:
            corrida = cliente.get("/api/corrida").json()
            if corrida["estado"] in ("listo", "fallo"):
                break
            time.sleep(0.5)
        segundos = time.monotonic() - inicio
        hilo.join(timeout=LIMITE)  # que termine de cerrar sus conexiones antes de limpiar la base

        self.assertEqual(corrida["estado"], "listo", corrida.get("error"))
        self.assertLess(segundos, LIMITE)
        print(f"\nSC-006: la demo aprendió en {segundos:.1f} s (límite {LIMITE} s).")
