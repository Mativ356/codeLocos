"""Historia A: registro, sesión y cuenta (RF-001 a RF-003, T016)."""
from datetime import time

from django.test import TestCase
from rest_framework.test import APIClient

from cuentas.models import Usuario
from empresas.models import Empresa, Local

CLAVE = "pan-amasado-2024"


def registrar(cliente, correo="catalina@ejemplo.cl", contrasena=CLAVE, nombre="Catalina Muñoz"):
    return cliente.post(
        "/api/cuenta/registro",
        {"nombre": nombre, "correo": correo, "contrasena": contrasena},
        format="json",
    )


class RegistroTest(TestCase):
    def setUp(self):
        self.cliente = APIClient()

    def test_registro_normaliza_el_correo_e_inicia_sesion(self):
        r = registrar(self.cliente, correo="  Catalina@Ejemplo.CL ")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(
            r.json(),
            {"usuario": {"nombre": "Catalina Muñoz", "correo": "catalina@ejemplo.cl"}, "siguiente": "empresa"},
        )
        usuario = Usuario.objects.get()
        self.assertEqual(usuario.correo, "catalina@ejemplo.cl")
        self.assertNotEqual(usuario.password, CLAVE)  # solo el hash (RF-002)
        self.assertTrue(usuario.check_password(CLAVE))
        self.assertEqual(self.cliente.get("/api/cuenta").json()["correo"], "catalina@ejemplo.cl")

    def test_correo_repetido_ofrece_iniciar_sesion(self):
        registrar(self.cliente)
        r = registrar(APIClient(), correo="CATALINA@ejemplo.cl")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(
            r.json(),
            {"error": "correo_existe", "mensaje": "Ya hay una cuenta con este correo.", "siguiente": "iniciar_sesion"},
        )
        self.assertEqual(Usuario.objects.count(), 1)

    def test_contrasenas_que_no_cumplen(self):
        casos = {
            "corta": "pan-123",
            "solo_numeros": "2024061299",
            "comun": "password",
        }
        for caso, contrasena in casos.items():
            with self.subTest(caso):
                r = registrar(self.cliente, contrasena=contrasena)
                self.assertEqual(r.status_code, 400)
                cuerpo = r.json()
                self.assertEqual(cuerpo["error"], "datos_invalidos")
                self.assertIn("contrasena", cuerpo["campos"])
        self.assertEqual(Usuario.objects.count(), 0)

    def test_mensajes_de_la_contrasena_en_espanol(self):
        r = registrar(self.cliente, contrasena="pan-123")
        self.assertIn("corta", " ".join(r.json()["campos"]["contrasena"]).lower())

    def test_correo_invalido_y_faltantes(self):
        r = registrar(self.cliente, correo="no-es-correo")
        self.assertIn("correo", r.json()["campos"])
        r = self.cliente.post("/api/cuenta/registro", {}, format="json")
        self.assertEqual(set(r.json()["campos"]), {"nombre", "correo", "contrasena"})


class SesionTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user("catalina@ejemplo.cl", "Catalina", CLAVE)
        self.cliente = APIClient()

    def entrar(self, correo="catalina@ejemplo.cl", contrasena=CLAVE):
        return self.cliente.post(
            "/api/cuenta/sesion", {"correo": correo, "contrasena": contrasena}, format="json"
        )

    def test_sin_empresa_el_siguiente_paso_es_la_empresa(self):
        r = self.entrar(correo=" Catalina@EJEMPLO.cl")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["siguiente"], "empresa")

    def test_con_empresa_el_siguiente_paso_es_el_panel(self):
        empresa = Empresa.objects.create(
            usuario=self.usuario, nombre="La Espiga", rubro="panaderia_pasteleria", modo="produce"
        )
        Local.objects.create(empresa=empresa, nombre="Centro", dias=[0], abre=time(7), cierra=time(20))
        self.assertEqual(self.entrar().json()["siguiente"], "panel")

    def test_credenciales_equivocadas(self):
        for correo, contrasena in [("catalina@ejemplo.cl", "otra-clave-999"), ("nadie@ejemplo.cl", CLAVE)]:
            r = self.entrar(correo, contrasena)
            self.assertEqual(r.status_code, 400)
            self.assertEqual(r.json()["error"], "credenciales")

    def test_despues_de_cerrar_sesion_nada_privado_responde(self):
        self.entrar()
        self.assertEqual(self.cliente.get("/api/cuenta").status_code, 200)
        self.assertEqual(self.cliente.delete("/api/cuenta/sesion").status_code, 204)
        for ruta in ["/api/cuenta", "/api/empresa", "/api/panel"]:
            with self.subTest(ruta):
                r = self.cliente.get(ruta)
                self.assertEqual(r.status_code, 403)
                self.assertEqual(r.json()["error"], "sin_sesion")
        self.assertEqual(self.cliente.put("/api/empresa", {}, format="json").status_code, 403)
        self.assertEqual(self.cliente.delete("/api/cuenta/sesion").status_code, 403)


class CsrfTest(TestCase):
    """El registro y el inicio de sesión también piden CSRF (contrato, «Reglas comunes»)."""

    def test_sin_token_no_se_registra(self):
        cliente = APIClient(enforce_csrf_checks=True)
        r = registrar(cliente)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["error"], "csrf")
        self.assertEqual(Usuario.objects.count(), 0)

    def test_con_el_token_de_api_csrf(self):
        cliente = APIClient(enforce_csrf_checks=True)
        token = cliente.get("/api/csrf").cookies["csrftoken"].value
        r = cliente.post(
            "/api/cuenta/registro",
            {"nombre": "Catalina", "correo": "catalina@ejemplo.cl", "contrasena": CLAVE},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(r.status_code, 201)
        # Con la sesión iniciada, cambiar algo sigue pidiendo el token.
        token = r.cookies["csrftoken"].value if "csrftoken" in r.cookies else token
        self.assertEqual(cliente.delete("/api/cuenta/sesion").status_code, 403)
        self.assertEqual(cliente.delete("/api/cuenta/sesion", HTTP_X_CSRFTOKEN=token).status_code, 204)
