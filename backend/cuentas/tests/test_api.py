"""Pruebas de las reglas comunes del contrato (`justo/api.py`, T012).

Todavía no hay rutas privadas, así que las funciones se llaman directamente.
"""
from datetime import time
from types import SimpleNamespace

from django.http import Http404
from django.test import TestCase
from rest_framework import exceptions
from rest_framework.test import APIClient

from cuentas.models import Usuario
from empresas.models import Empresa, Local
from ventas.models import ArchivoVentas, LineaProblema
from justo.api import Conflicto, ErrorApi, NoExiste, buscar, cifra, empresa_de, manejar_excepcion


def crear_empresa(correo, nombre_local="Providencia"):
    usuario = Usuario.objects.create_user(correo, "Persona", "clave-larga-123")
    empresa = Empresa.objects.create(
        usuario=usuario, nombre="Panadería", rubro="panaderia_pasteleria", modo="produce"
    )
    local = Local.objects.create(
        empresa=empresa, nombre=nombre_local, dias=[0, 1, 2, 3, 4, 5], abre=time(7), cierra=time(20)
    )
    return usuario, empresa, local


def respuesta(exc):
    r = manejar_excepcion(exc, {})
    return r.status_code, r.data


class BuscarTest(TestCase):
    def setUp(self):
        _, self.empresa_a, self.local_a = crear_empresa("a@ejemplo.cl")
        _, self.empresa_b, self.local_b = crear_empresa("b@ejemplo.cl")

    def test_encuentra_lo_de_su_empresa(self):
        self.assertEqual(buscar(Local, self.empresa_a, self.local_a.id), self.local_a)
        self.assertEqual(buscar(Local, self.empresa_a, str(self.local_a.id)), self.local_a)

    def test_otra_empresa_da_el_mismo_404_que_un_id_que_no_existe(self):
        with self.assertRaises(NoExiste) as de_otra:
            buscar(Local, self.empresa_a, self.local_b.id)
        with self.assertRaises(NoExiste) as inexistente:
            buscar(Local, self.empresa_a, 999_999)
        with self.assertRaises(NoExiste) as no_numero:
            buscar(Local, self.empresa_a, "abc")
        esperado = (404, {"error": "no_existe", "mensaje": "No encontramos lo que buscas."})
        self.assertEqual(respuesta(de_otra.exception), esperado)
        self.assertEqual(respuesta(inexistente.exception), esperado)
        self.assertEqual(respuesta(no_numero.exception), esperado)

    def test_camino_a_la_empresa(self):
        # Un modelo que llega a la empresa a través de otro: la línea, a través de su archivo.
        archivo = ArchivoVentas.objects.create(empresa=self.empresa_b, tipo="historia", extension=".csv")
        linea = LineaProblema.objects.create(archivo=archivo, fila=2, problema="producto_vacio")
        self.assertEqual(
            buscar(LineaProblema, self.empresa_b, linea.id, campo_empresa="archivo__empresa"), linea
        )
        with self.assertRaises(NoExiste):
            buscar(LineaProblema, self.empresa_a, linea.id, campo_empresa="archivo__empresa")


class EmpresaDeTest(TestCase):
    def test_sin_empresa_da_409(self):
        usuario = Usuario.objects.create_user("sin@ejemplo.cl", "Persona", "clave-larga-123")
        with self.assertRaises(Conflicto) as error:
            empresa_de(SimpleNamespace(user=usuario))
        self.assertEqual(
            respuesta(error.exception),
            (409, {"error": "sin_empresa", "mensaje": "Primero define tu empresa."}),
        )

    def test_con_empresa_la_devuelve(self):
        usuario, empresa, _ = crear_empresa("con@ejemplo.cl")
        self.assertEqual(empresa_de(SimpleNamespace(user=usuario)), empresa)


class ManejadorTest(TestCase):
    def test_sin_sesion(self):
        estado, cuerpo = respuesta(exceptions.NotAuthenticated())
        self.assertEqual(estado, 403)
        self.assertEqual(cuerpo["error"], "sin_sesion")

    def test_csrf(self):
        estado, cuerpo = respuesta(exceptions.PermissionDenied("CSRF Failed: CSRF token missing."))
        self.assertEqual(estado, 403)
        self.assertEqual(cuerpo["error"], "csrf")

    def test_validacion_por_campo(self):
        estado, cuerpo = respuesta(exceptions.ValidationError({"correo": ["Correo inválido."]}))
        self.assertEqual(
            (estado, cuerpo),
            (400, {"error": "datos_invalidos", "campos": {"correo": ["Correo inválido."]}}),
        )

    def test_validacion_general(self):
        estado, cuerpo = respuesta(exceptions.ValidationError("Falta un dato."))
        self.assertEqual(
            (estado, cuerpo), (400, {"error": "datos_invalidos", "campos": {"general": ["Falta un dato."]}})
        )

    def test_validacion_anidada(self):
        # Los locales vienen en una lista; sus errores conservan la posición.
        detalle = {"locales": [{}, {"nombre": ["Repetido."]}]}
        _, cuerpo = respuesta(exceptions.ValidationError(detalle))
        self.assertEqual(cuerpo["campos"], {"locales": [{}, {"nombre": ["Repetido."]}]})

    def test_404(self):
        self.assertEqual(respuesta(Http404())[1]["error"], "no_existe")
        self.assertEqual(respuesta(exceptions.NotFound())[1]["error"], "no_existe")

    def test_conflicto_con_datos_extra(self):
        estado, cuerpo = respuesta(Conflicto("faltan_numeros", "Faltan números.", filas=[51, 77]))
        self.assertEqual(
            (estado, cuerpo), (409, {"error": "faltan_numeros", "mensaje": "Faltan números.", "filas": [51, 77]})
        )

    def test_error_con_otro_estado(self):
        estado, cuerpo = respuesta(ErrorApi("credenciales", "No coinciden.", status_code=400))
        self.assertEqual((estado, cuerpo), (400, {"error": "credenciales", "mensaje": "No coinciden."}))

    def test_metodo_no_permitido(self):
        estado, cuerpo = respuesta(exceptions.MethodNotAllowed("PUT"))
        self.assertEqual(estado, 405)
        self.assertEqual(cuerpo["error"], "method_not_allowed")

    def test_cifra(self):
        self.assertEqual(cifra(4.2, "medido"), {"valor": 4.2, "etiqueta": "medido"})


class RutasPublicasTest(TestCase):
    def test_csrf_deja_la_cookie(self):
        cliente = APIClient(enforce_csrf_checks=True)
        r = cliente.get("/api/csrf")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {})
        self.assertIn("csrftoken", r.cookies)

    def test_ruta_que_no_existe(self):
        r = APIClient().get("/api/no-hay-tal-ruta")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["error"], "no_existe")
