"""Privacidad y mis datos (T056, RF-045 a RF-047, SC-004, SC-005).

Dos empresas con datos de todo tipo: historia con una línea con problemas, productos, producción
aprobada, un día cerrado, la producción del día siguiente y un archivo del cierre que espera su
asignación (con su original en disco). `A` es «la propia»; `B`, «la otra».
"""
from datetime import date, timedelta
from unittest import mock

from django.apps import apps
from django.core import serializers
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.test import APIClient

from empresas.models import Empresa
from jornadas import motor
from jornadas.models import Corrida, FilaProduccion, Produccion
from justo.pruebas import (ConMediaTemporal, archivo_demo, confirmar_y_aprender, crear_cuenta, csv_ventas,
                           subir_historia)
from ventas.models import ArchivoVentas, Producto, Venta

INICIO = date(2024, 4, 1)
DIA = INICIO + timedelta(days=20)  # el día que se cierra
CONTRASENA = "pan-amasado-2024"  # la de `crear_cuenta`
NO_EXISTE = 10**6
APPS = ("cuentas", "empresas", "ventas", "jornadas", "sessions")


def historia(local, productos):
    filas = []
    for i in range(20):
        fecha = (INICIO + timedelta(days=i)).isoformat()
        filas += [[fecha, local, p, "1", 3 + j] for j, p in enumerate(productos)]
    filas.append([(INICIO + timedelta(days=5)).isoformat(), local, productos[0], "1", -2])  # cantidad_negativa
    return csv_ventas(filas)


def archivo_del_dia(local, productos, columnas=("fecha", "local", "producto", "categoria", "cantidad")):
    filas = [[DIA.isoformat(), local, p, "1", 2] for p in productos]
    return SimpleUploadedFile("dia.csv", csv_ventas(filas, columnas=columnas))


def cliente_de(usuario):
    """Un cliente con sesión. Se arma en `setUp`: un cliente que ya hizo peticiones no se puede
    copiar entre pruebas, y `setUpTestData` copia lo que guarda."""
    cliente = APIClient()
    cliente.force_authenticate(usuario)
    return cliente


def empresa_con_datos(prueba, correo, nombre, local, productos):
    """Una empresa con todo tipo de datos; devuelve (usuario, empresa, ids)."""
    usuario, empresa, cliente = crear_cuenta(correo=correo, locales=(local,))
    Empresa.objects.filter(pk=empresa.pk).update(nombre=nombre)
    revision = subir_historia(cliente, historia(local, productos))
    assert revision.status_code == 200, revision.content
    assert confirmar_y_aprender(prueba, cliente).status_code == 202
    assert cliente.post("/api/produccion/aprobar", format="json").status_code == 200
    subida = cliente.post("/api/cierre/archivo", {"archivo": archivo_del_dia(local, productos)}, format="multipart")
    assert subida.status_code == 201, subida.content
    with prueba.captureOnCommitCallbacks(execute=True):
        r = cliente.post("/api/cierre", {"archivo": subida.json()["id"], "no_abrio": False,
                                         "produjo_lo_aprobado": True}, format="json")
    assert r.status_code == 201, r.content
    # Para volver a cerrar, un archivo con otro encabezado: espera su asignación con el original.
    otro = archivo_del_dia(local, productos, columnas=("dia", "sucursal", "item", "familia", "unidades"))
    pendiente = cliente.post("/api/cierre/archivo", {"archivo": otro}, format="multipart")
    assert pendiente.status_code == 201 and pendiente.json()["faltan_columnas"], pendiente.content
    empresa.refresh_from_db()
    ids = {
        "archivo": revision.json()["id"],
        "archivo_cierre": pendiente.json()["id"],
        "producto": Producto.objects.filter(empresa=empresa).order_by("id").first().id,
        "local": empresa.locales.get().id,
        "fila": FilaProduccion.objects.filter(
            produccion__empresa=empresa, produccion__estado=Produccion.Estado.PENDIENTE
        ).order_by("id").first().id,
    }
    return usuario, empresa, ids


def foto():
    """Todas las filas de todos los modelos de la app, para ver que nada cambió."""
    return {
        modelo._meta.label: serializers.serialize("json", modelo.objects.order_by("pk"))
        for app in APPS
        for modelo in apps.get_app_config(app).get_models()
    }


def rutas(patrones=None, prefijo=""):
    for p in get_resolver().url_patterns if patrones is None else patrones:
        if isinstance(p, URLResolver):
            yield from rutas(p.url_patterns, prefijo + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefijo + str(p.pattern)


# Cada ruta que recibe un `id` en la dirección, con cómo se llama (método y cuerpo).
CON_ID = {
    "api/ventas/archivos/<int:id>": ("get", None, "archivo"),
    "api/ventas/archivos/<int:id>/vista": ("post", {"asignacion": {}}, "archivo"),
    "api/ventas/archivos/<int:id>/revision": ("post", {"asignacion": {}}, "archivo"),
    "api/ventas/archivos/<int:id>/problemas/<slug:codigo>.csv": ("get", None, "archivo"),
    "api/productos/<int:id>/serie": ("get", None, "producto"),
    "api/produccion/filas/<int:id>": ("patch", {"cantidad": 9, "motivo": "evento"}, "fila"),
    "api/produccion/filas/<int:id>/aprobar": ("post", None, "fila"),
    "api/cierre/archivo/<int:id>/asignacion": ("post", {"asignacion": {}}, "archivo_cierre"),
}
# Las que leen datos de la empresa sin `id`: deben traer solo lo propio.
LECTURAS = (
    "api/cuenta", "api/empresa", "api/panel", "api/productos", "api/corrida", "api/diagnostico",
    "api/produccion", "api/produccion/planilla.csv", "api/resultados", "api/ventas/archivos",
    "api/ventas/historia.csv",
)
# Las demás: sin datos de nadie, o que solo actúan sobre la empresa de la sesión (`empresa_de`).
# Las que reciben `id` en el cuerpo se prueban aparte (`IdsEnElCuerpoTest`).
OTRAS = (
    "api/csrf", "api/opciones", "api/ventas/plantilla.csv", "api/cuenta/registro", "api/cuenta/sesion",
    "api/cuenta/borrar", "api/productos/confirmar", "api/corrida/reintentar", "api/produccion/aprobar",
    "api/produccion/reabrir", "api/cierre", "api/cierre/archivo", "api/cierre/deducir",
)
# Las pantallas (spec 006): solo archivos de `frontend/dist`, iguales para todos y sin datos de
# ninguna empresa; no atiende `api/` (`justo/tests/test_frontend.py`).
ESTATICAS = (r"^(?!api/)(?P<ruta>.*)$",)


def llamar(cliente, ruta, id):
    metodo, cuerpo, _ = CON_ID[ruta]
    url = "/" + ruta.replace("<int:id>", str(id)).replace("<slug:codigo>", "cantidad_negativa")
    return getattr(cliente, metodo)(url, cuerpo, format="json") if cuerpo is not None else getattr(cliente, metodo)(url)


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class ConDosEmpresas(ConMediaTemporal, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario_a, cls.a, cls.ids_a = empresa_con_datos(
            cls, "alba@ejemplo.cl", "Panadería Alba", "Centro_A_1", ["hallulla_a", "dobladita_a"])
        cls.usuario_b, cls.b, cls.ids_b = empresa_con_datos(
            cls, "bravo@ejemplo.cl", "Panadería Bravo", "Norte_B_9", ["marraqueta_b", "coliza_b"])
        # Una empresa recién creada, sin nada: sus pasos no se adelantan a buscar el `id`.
        cls.usuario_c, cls.c, _ = crear_cuenta(correo="cielo@ejemplo.cl", locales=("Sur_C",))

    def setUp(self):
        self.cliente_a, self.cliente_b, self.cliente_c = (
            cliente_de(u) for u in (self.usuario_a, self.usuario_b, self.usuario_c))


class RutasTest(ConDosEmpresas):
    def test_todas_las_rutas_estan_revisadas(self):
        todas = set(rutas())
        self.assertEqual(todas, set(CON_ID) | set(LECTURAS) | set(OTRAS) | set(ESTATICAS))

    def test_un_id_de_otra_empresa_es_como_uno_que_no_existe(self):
        antes = foto()
        for ruta, (_, _, clave) in CON_ID.items():
            vistos = set()
            for nombre, cliente in (("A", self.cliente_a), ("C", self.cliente_c)):
                with self.subTest(ruta=ruta, desde=nombre):
                    de_otra = llamar(cliente, ruta, self.ids_b[clave])
                    no_existe = llamar(cliente, ruta, NO_EXISTE)
                    self.assertEqual(de_otra.status_code, no_existe.status_code)
                    self.assertEqual(de_otra.content, no_existe.content)
                    vistos.add(de_otra.status_code)
            with self.subTest(ruta=ruta):
                # Al menos desde una de las dos se llega a buscar el `id`.
                self.assertIn(404, vistos)
        self.assertEqual(foto(), antes)  # nada de B cambió

    def test_el_mismo_id_desde_la_propia_empresa_si_responde(self):
        self.assertEqual(llamar(self.cliente_b, "api/ventas/archivos/<int:id>", self.ids_b["archivo"]).status_code, 200)
        self.assertEqual(llamar(self.cliente_b, "api/productos/<int:id>/serie", self.ids_b["producto"]).status_code, 200)

    def test_las_lecturas_traen_solo_lo_propio(self):
        de_b = ("marraqueta_b", "coliza_b", "Norte_B_9", "Panadería Bravo", "bravo@ejemplo.cl")
        de_a = ("hallulla_a", "Centro_A_1")
        for ruta in LECTURAS:
            with self.subTest(ruta=ruta):
                r = self.cliente_a.get("/" + ruta)
                self.assertEqual(r.status_code, 200, r.content)
                texto = r.content.decode("utf-8-sig")
                for marca in de_b:
                    self.assertNotIn(marca, texto)
        # Las que traen productos o locales traen los de A.
        for ruta, marcas in (("api/productos", ["hallulla_a"]), ("api/produccion", de_a), ("api/resultados", de_a),
                             ("api/ventas/historia.csv", de_a), ("api/empresa", ["Centro_A_1", "Panadería Alba"])):
            texto = self.cliente_a.get("/" + ruta).content.decode("utf-8-sig")
            for marca in marcas:
                self.assertIn(marca, texto)
        archivos = {a["id"] for a in self.cliente_a.get("/api/ventas/archivos").json()["archivos"]}
        self.assertEqual(archivos, set(ArchivoVentas.objects.filter(empresa=self.a).values_list("id", flat=True)))


class IdsEnElCuerpoTest(ConDosEmpresas):
    """Los `id` que llegan en el cuerpo o en la consulta tampoco alcanzan a otra empresa."""

    def mismo(self, pedir):
        antes = foto()
        de_otra, no_existe = pedir(True), pedir(False)
        self.assertEqual((de_otra.status_code, de_otra.content), (no_existe.status_code, no_existe.content))
        self.assertEqual(foto(), antes)
        return de_otra

    def test_productos(self):
        r = self.mismo(lambda otra: self.cliente_a.patch(
            "/api/productos", {"ids": [self.ids_b["producto"] if otra else NO_EXISTE], "se_vende": False},
            format="json"))
        self.assertEqual(r.status_code, 404)

    def test_serie_con_el_local_de_otra(self):
        r = self.mismo(lambda otra: self.cliente_a.get(
            f"/api/productos/{self.ids_a['producto']}/serie",
            {"local": self.ids_b["local"] if otra else NO_EXISTE}))
        self.assertEqual(r.status_code, 404)

    def test_deducir_con_el_archivo_de_otra(self):
        r = self.mismo(lambda otra: self.cliente_a.post("/api/cierre/deducir", {
            "archivo": self.ids_b["archivo_cierre"] if otra else NO_EXISTE, "no_abrio": False,
            "produjo_lo_aprobado": True}, format="json"))
        self.assertEqual(r.status_code, 404)

    def test_correcciones_con_producto_y_local_de_otra(self):
        # El archivo del día propio, ya revisado, para llegar a las correcciones.
        subida = self.cliente_a.post("/api/cierre/archivo", {
            "archivo": archivo_del_dia("Centro_A_1", ["hallulla_a", "dobladita_a"])}, format="multipart")
        self.assertEqual(subida.status_code, 201, subida.content)
        for campo in ("producto", "local"):
            with self.subTest(campo=campo):
                def pedir(otra, campo=campo):
                    correccion = {"local": self.ids_a["local"], "producto": self.ids_a["producto"], "vendido": 1}
                    correccion[campo] = self.ids_b[campo] if otra else NO_EXISTE
                    return self.cliente_a.post("/api/cierre/deducir", {
                        "archivo": subida.json()["id"], "no_abrio": False, "produjo_lo_aprobado": True,
                        "correcciones": [correccion]}, format="json")
                self.assertEqual(self.mismo(pedir).status_code, 400)

    def test_empresa_con_el_local_de_otra(self):
        r = self.mismo(lambda otra: self.cliente_c.put("/api/empresa", {
            "nombre": "Cielo", "rubro": "panaderia_pasteleria", "modo": "produce",
            "locales": [{"id": self.ids_b["local"] if otra else NO_EXISTE, "nombre": "Sur_C", "dias": [0],
                         "abre": "07:00", "cierra": "20:00"}]}, format="json"))
        self.assertEqual(r.status_code, 400)


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class BorrarCuentaTest(ConMediaTemporal, TestCase):
    """Cada prueba arma sus dos empresas: borrar toca archivos en disco, que no se deshacen."""

    def setUp(self):
        self.usuario_b, self.b, _ = empresa_con_datos(
            self, "bravo@ejemplo.cl", "Panadería Bravo", "Norte_B_9", ["marraqueta_b", "coliza_b"])
        self.solo_b = foto()
        self.media_b = sorted(self.archivos_en_media())
        self.usuario_a, self.a, _ = empresa_con_datos(
            self, "alba@ejemplo.cl", "Panadería Alba", "Centro_A_1", ["hallulla_a", "dobladita_a"])
        # Dos sesiones de verdad (dos dispositivos), no `force_authenticate`.
        self.telefono, self.computador = APIClient(), APIClient()
        for cliente in (self.telefono, self.computador):
            r = cliente.post("/api/cuenta/sesion", {"correo": "alba@ejemplo.cl", "contrasena": CONTRASENA},
                             format="json")
            self.assertEqual(r.status_code, 200, r.content)

    def borrar(self, contrasena=CONTRASENA):
        with self.captureOnCommitCallbacks(execute=True):
            return self.telefono.post("/api/cuenta/borrar", {"contrasena": contrasena}, format="json")

    def test_no_queda_nada_de_la_empresa(self):
        self.assertGreater(len(self.archivos_en_media()), len(self.media_b))  # A tenía su original
        r = self.borrar()
        self.assertEqual(r.status_code, 204, r.content)
        # Cada fila de cada modelo es la de antes de crear A: no queda nada suyo ni se tocó nada de B.
        self.assertEqual(foto(), self.solo_b)
        self.assertEqual(sorted(self.archivos_en_media()), self.media_b)
        # Las dos sesiones quedaron cerradas.
        for cliente in (self.telefono, self.computador):
            self.assertEqual(cliente.get("/api/cuenta").status_code, 403)
        # Y se puede volver a crear una cuenta con ese correo.
        r = APIClient().post("/api/cuenta/registro", {"nombre": "Alba", "correo": "alba@ejemplo.cl",
                                                      "contrasena": CONTRASENA}, format="json")
        self.assertEqual(r.status_code, 201, r.content)

    def test_contrasena_equivocada_no_borra_nada(self):
        antes, media = foto(), sorted(self.archivos_en_media())
        r = self.borrar("otra-contrasena-1")
        self.assertEqual((r.status_code, r.json()["error"]), (400, "credenciales"))
        self.assertEqual(foto(), antes)
        self.assertEqual(sorted(self.archivos_en_media()), media)
        self.assertEqual(self.computador.get("/api/cuenta").status_code, 200)
        r = self.telefono.post("/api/cuenta/borrar", {}, format="json")
        self.assertEqual(r.status_code, 400)  # sin contraseña

    def test_una_corrida_en_cola_no_guarda_nada(self):
        # Como la que deja un cierre recién guardado, antes de que el hilo la tome.
        corrida = Corrida.objects.create(empresa=self.a, motivo=Corrida.Motivo.CIERRE, proceso=motor.PROCESO)
        self.borrar()
        motor.correr(corrida.id)
        self.assertEqual(foto(), self.solo_b)

    def test_una_corrida_aprendiendo_no_guarda_nada(self):
        corrida = Corrida.objects.create(empresa=self.a, motivo=Corrida.Motivo.CIERRE, proceso=motor.PROCESO)
        sugerir = motor.generico.sugerir

        def borrar_a_medio_camino(tabla, escenario):
            self.borrar()  # la persona borra su cuenta mientras el motor calcula
            return sugerir(tabla, escenario)

        with mock.patch.object(motor.generico, "sugerir", borrar_a_medio_camino), \
                self.assertLogs("justo.jornadas", "WARNING") as logs:
            motor.correr(corrida.id)
        self.assertIn("ya no está aprendiendo: no se guarda", logs.output[0])
        self.assertEqual(foto(), self.solo_b)


class HistoriaTest(ConMediaTemporal, TestCase):
    """`GET /api/ventas/historia.csv` con la demo (RF-045)."""

    @classmethod
    def setUpTestData(cls):
        _, cls.empresa, cliente = crear_cuenta()
        revision = subir_historia(cliente, archivo_demo("tienda_demo.csv"), nombre="tienda_demo.csv")
        assert revision.status_code == 200, revision.content
        # Otra empresa con ventas en la misma base.
        _, _, otro = crear_cuenta(correo="bravo@ejemplo.cl", locales=("Norte_B_9",))
        subir_historia(otro, historia("Norte_B_9", ["marraqueta_b"]))
        respuesta = cliente.get("/api/ventas/historia.csv")
        cls.estado, cls.contenido = respuesta.status_code, respuesta.content
        cls.descarga = respuesta["Content-Disposition"]

    def lineas(self):
        return self.contenido.decode("utf-8-sig").splitlines()

    def test_formato_de_d15(self):
        self.assertEqual(self.estado, 200)
        self.assertEqual(self.descarga, 'attachment; filename="historia_ventas.csv"')
        self.assertTrue(self.contenido.startswith(b"\xef\xbb\xbf"))  # UTF-8 con BOM
        self.assertEqual(self.lineas()[0], "fecha;local;producto;categoria;cantidad;origen")

    def test_trae_las_2970_ventas_de_la_demo_y_nada_mas(self):
        filas = [l.split(";") for l in self.lineas()[1:]]
        self.assertEqual(len(filas), 2970)
        self.assertEqual(len(filas), Venta.objects.filter(empresa=self.empresa).count())
        self.assertEqual({f[1] for f in filas}, {"768"})
        self.assertEqual({f[5] for f in filas}, {"archivo"})
        self.assertNotIn("marraqueta_b", self.contenido.decode("utf-8-sig"))

    def test_la_cantidad_va_sin_redondear(self):
        guardadas = {(v.fecha.isoformat(), v.local.nombre, v.producto.nombre): v.cantidad
                     for v in Venta.objects.filter(empresa=self.empresa).select_related("local", "producto")}
        for fecha, local, producto, _, cantidad, _ in (l.split(";") for l in self.lineas()[1:]):
            self.assertEqual(float(cantidad.replace(",", ".")), guardadas[(fecha, local, producto)])
        # Un valor de la demo que con 1 decimal sería 1,4 (y que pandas lee como 1,36).
        self.assertIn(";1,3599999999999999;", self.contenido.decode("utf-8-sig"))

    def test_se_puede_volver_a_subir_sin_perder_nada(self):
        _, otra, cliente = crear_cuenta(correo="copia@ejemplo.cl")
        revision = subir_historia(cliente, self.contenido, nombre="historia_ventas.csv")
        self.assertEqual(revision.status_code, 200, revision.content)
        self.assertNotEqual(revision.json()["veredicto"], "rechazado")

        def ventas(empresa):
            return sorted(Venta.objects.filter(empresa=empresa).values_list(
                "fecha", "local__nombre", "producto__nombre", "producto__categoria", "cantidad"))

        self.assertEqual(ventas(otra), ventas(self.empresa))
