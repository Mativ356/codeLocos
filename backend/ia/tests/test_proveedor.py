"""Cliente de la IA: principal, respaldo, extras y apagado (spec 005, T006). Sin red."""
from django.conf import settings
from django.test import SimpleTestCase, override_settings

from ia import proveedor
from ia.proveedor import ErrorProveedor
from ia.tests.falso import Crudo, Transporte, con_ia


def validar_ok(leido):
    if leido.get("ok") is not True:
        raise ValueError("no dice ok")
    return leido


@con_ia()
class ProveedorTest(SimpleTestCase):
    def pedir(self):
        return proveedor.pedir_json("sistema", {"pregunta": "ñandú"}, validar_ok)

    def test_principal_responde(self):
        with Transporte({"ok": True}) as t:
            r = self.pedir()
        self.assertEqual(r.modelo, "principal")
        self.assertEqual(r.valor, {"ok": True})
        self.assertEqual((r.fichas_entrada, r.fichas_salida), (100, 20))
        self.assertEqual(len(t.cuerpos), 1)
        url, clave, tiempo = t.llamadas[0]
        self.assertEqual(url, "https://ia.prueba/v1/chat/completions")
        self.assertEqual(clave, "clave-prueba")
        self.assertEqual(tiempo, 15)

    def test_cuerpo(self):
        with Transporte({"ok": True}) as t:
            self.pedir()
        cuerpo = t.cuerpos[0]
        self.assertEqual(cuerpo["model"], "principal")
        self.assertEqual(cuerpo["temperature"], 0)
        self.assertEqual(cuerpo["response_format"], {"type": "json_object"})
        self.assertEqual(cuerpo["messages"][0], {"role": "system", "content": "sistema"})
        # El texto va sin escapar: los nombres en español llegan como se escriben.
        self.assertIn("ñandú", cuerpo["messages"][1]["content"])
        self.assertEqual(t.mensajes(), {"pregunta": "ñandú"})

    def test_respaldo_si_el_principal_da_error(self):
        with Transporte(ErrorProveedor("HTTP 500"), {"ok": True}) as t:
            r = self.pedir()
        self.assertEqual(r.modelo, "respaldo")
        self.assertEqual([c["model"] for c in t.cuerpos], ["principal", "respaldo"])

    def test_respaldo_si_el_principal_se_pasa_del_tiempo(self):
        with Transporte(ErrorProveedor("TimeoutError: timed out"), {"ok": True}):
            self.assertEqual(self.pedir().modelo, "respaldo")

    def test_respaldo_si_la_respuesta_no_sirve(self):
        for mala in ("esto no es json", "[1, 2]", {"ok": False}, '{"ok": tru'):
            with self.subTest(mala=mala), Transporte(mala, {"ok": True}):
                self.assertEqual(self.pedir().modelo, "respaldo")

    def test_bloque_de_codigo(self):
        with Transporte('```json\n{"ok": true}\n```'):
            self.assertEqual(self.pedir().modelo, "principal")

    def test_respuesta_rota(self):
        for rota in ({}, {"choices": []}, {"choices": [{"message": {"content": None}}]}):
            with self.subTest(rota=rota), Transporte(Crudo(rota), {"ok": True}):
                self.assertEqual(self.pedir().modelo, "respaldo")

    def test_respuesta_segun_lo_mandado(self):
        def segun(cuerpo):
            return ErrorProveedor("x") if cuerpo["model"] == "principal" else {"ok": True}

        with Transporte(siempre=segun):
            self.assertEqual(self.pedir().modelo, "respaldo")

    def test_extras_solo_al_principal(self):
        with Transporte(ErrorProveedor("HTTP 500"), {"ok": True}) as t:
            self.pedir()
        self.assertIs(t.cuerpos[0]["enable_thinking"], False)
        self.assertNotIn("enable_thinking", t.cuerpos[1])

    def test_ninguno_sirve(self):
        with Transporte(ErrorProveedor("a"), ErrorProveedor("b")) as t:
            self.assertIsNone(self.pedir())
        self.assertEqual(len(t.cuerpos), 2)

    def test_sin_respaldo_si_se_pide(self):
        with Transporte(ErrorProveedor("a"), {"ok": True}) as t:
            self.assertIsNone(proveedor.pedir_json("s", {}, validar_ok, con_respaldo=False))
        self.assertEqual([c["model"] for c in t.cuerpos], ["principal"])

    @con_ia(IA_MODELO_RESPALDO="")
    def test_sin_respaldo(self):
        with Transporte(ErrorProveedor("a")) as t:
            self.assertIsNone(self.pedir())
        self.assertEqual(len(t.cuerpos), 1)

    def test_el_registro_no_guarda_lo_mandado(self):
        with Transporte("respuesta con un secreto", {"ok": True}), \
                self.assertLogs("justo.ia", level="WARNING") as registro:
            self.pedir()
        texto = "\n".join(registro.output)
        self.assertNotIn("ñandú", texto)
        self.assertIn("principal", texto)

    def test_partes(self):
        self.assertTrue(proveedor.activa("columnas"))
        with self.settings(IA_PARTES=["explicacion"]):
            self.assertFalse(proveedor.activa("columnas"))
            self.assertTrue(proveedor.activa("explicacion"))


class ApagadaTest(SimpleTestCase):
    def test_apagada_en_las_pruebas(self):
        # Aunque backend/.env tenga la clave, `manage.py test` no llama a nadie (D3).
        self.assertFalse(settings.IA_ACTIVA)
        self.assertFalse(proveedor.activa("columnas"))

    @override_settings(IA_ACTIVA=False, IA_PARTES=["columnas", "duracion", "explicacion"])
    def test_apagada_no_se_activa_ninguna_parte(self):
        for parte in ("columnas", "duracion", "explicacion"):
            self.assertFalse(proveedor.activa(parte))
