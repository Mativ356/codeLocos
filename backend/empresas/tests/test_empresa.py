"""Historia A: empresa, locales y panel (RF-004 a RF-007, RN-001, RN-004, T017)."""
from datetime import date, datetime, time
from unittest import mock
from zoneinfo import ZoneInfo

from django.test import TestCase
from rest_framework.test import APIClient

from cuentas.models import Usuario
from empresas.models import Empresa, Local
from empresas.panel import armar_panel
from ventas.models import ArchivoVentas, Producto, Venta

CHILE = ZoneInfo("America/Santiago")

EMPRESA = {
    "nombre": "Panadería La Espiga",
    "rubro": "panaderia_pasteleria",
    "modo": "produce",
    "locales": [{"nombre": "Providencia", "dias": [0, 1, 2, 3, 4, 5], "abre": "07:00", "cierra": "20:00"}],
}


def con(base, **cambios):
    return {**base, **cambios}


class EmpresaTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user("catalina@ejemplo.cl", "Catalina", "pan-amasado-2024")
        self.cliente = APIClient()
        self.cliente.force_authenticate(self.usuario)

    def guardar(self, cuerpo):
        return self.cliente.put("/api/empresa", cuerpo, format="json")

    def test_sin_empresa_get_y_panel_dan_409(self):
        for ruta in ["/api/empresa", "/api/panel"]:
            r = self.cliente.get(ruta)
            self.assertEqual(r.status_code, 409)
            self.assertEqual(r.json()["error"], "sin_empresa")

    def test_crear_y_leer(self):
        r = self.guardar(EMPRESA)
        self.assertEqual(r.status_code, 200)
        cuerpo = r.json()
        self.assertFalse(cuerpo["archivo_descartado"])
        local = cuerpo["locales"][0]
        self.assertEqual(
            {k: local[k] for k in ("nombre", "dias", "abre", "cierra")},
            {"nombre": "Providencia", "dias": [0, 1, 2, 3, 4, 5], "abre": "07:00", "cierra": "20:00"},
        )
        self.assertEqual(
            cuerpo["costos"],
            {
                "escenario": "Panadería: margen 60 %, lo que sobra se bota",
                "texto": "valor típico de tu rubro",
                "etiqueta": "supuesto",
            },
        )
        self.assertIsNone(cuerpo["vende_en_unidades"])
        self.assertTrue(cuerpo["editable"])
        leida = self.cliente.get("/api/empresa").json()
        self.assertEqual(leida["locales"], cuerpo["locales"])
        self.assertEqual(leida["nombre"], "Panadería La Espiga")

    def test_editar_actualiza_crea_y_borra_locales(self):
        creada = self.guardar(
            con(EMPRESA, locales=EMPRESA["locales"] + [
                {"nombre": "Ñuñoa", "dias": [5, 6], "abre": "08:00", "cierra": "14:00"}
            ])
        ).json()
        providencia, nunoa = creada["locales"]
        r = self.guardar(
            con(EMPRESA, nombre="La Espiga", rubro="frutas_verduras", locales=[
                {**providencia, "cierra": "21:30"},
                {"nombre": "Maipú", "dias": [0], "abre": "09:00", "cierra": "18:00"},
            ])
        )
        self.assertEqual(r.status_code, 200)
        cuerpo = r.json()
        self.assertEqual(cuerpo["nombre"], "La Espiga")
        self.assertEqual(cuerpo["costos"]["escenario"], "Frutas y verduras: margen 30 %, lo que sobra se bota")
        self.assertEqual([l["nombre"] for l in cuerpo["locales"]], ["Providencia", "Maipú"])
        self.assertEqual(cuerpo["locales"][0]["id"], providencia["id"])
        self.assertEqual(cuerpo["locales"][0]["cierra"], "21:30")
        self.assertFalse(Local.objects.filter(id=nunoa["id"]).exists())

    def test_intercambiar_nombres_de_locales(self):
        a, b = self.guardar(
            con(EMPRESA, locales=[
                {"nombre": "Norte", "dias": [0], "abre": "07:00", "cierra": "20:00"},
                {"nombre": "Sur", "dias": [0], "abre": "07:00", "cierra": "20:00"},
            ])
        ).json()["locales"]
        r = self.guardar(con(EMPRESA, locales=[{**a, "nombre": "Sur"}, {**b, "nombre": "Norte"}]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Local.objects.get(id=a["id"]).nombre, "Sur")

    def test_locales_repetidos_sin_distinguir_mayusculas_ni_espacios(self):
        r = self.guardar(
            con(EMPRESA, locales=[
                {"nombre": "Centro", "dias": [0], "abre": "07:00", "cierra": "20:00"},
                {"nombre": "  centro ", "dias": [1], "abre": "07:00", "cierra": "20:00"},
            ])
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["campos"]["locales"][1], {"nombre": ["Ya hay un local con este nombre."]})
        self.assertFalse(Empresa.objects.exists())

    def test_validaciones_de_los_locales(self):
        local = EMPRESA["locales"][0]
        casos = {
            "horas_al_reves": {**local, "abre": "20:00", "cierra": "07:00"},
            "misma_hora": {**local, "abre": "07:00", "cierra": "07:00"},
            "sin_dias": {**local, "dias": []},
            "dia_fuera_de_rango": {**local, "dias": [7]},
            "dia_repetido": {**local, "dias": [1, 1]},
            "hora_mal_escrita": {**local, "abre": "7am"},
        }
        for caso, malo in casos.items():
            with self.subTest(caso):
                r = self.guardar(con(EMPRESA, locales=[malo]))
                self.assertEqual(r.status_code, 400)
                self.assertEqual(r.json()["error"], "datos_invalidos")
        self.assertEqual(self.guardar(con(EMPRESA, locales=[])).status_code, 400)
        self.assertEqual(self.guardar(con(EMPRESA, rubro="ferreteria")).status_code, 400)
        self.assertFalse(Empresa.objects.exists())

    def test_local_de_otra_empresa_no_se_puede_tomar(self):
        otro = Usuario.objects.create_user("otro@ejemplo.cl", "Otro", "pan-amasado-2024")
        ajena = Empresa.objects.create(usuario=otro, nombre="Ajena", rubro="flores", modo="compra")
        local_ajeno = Local.objects.create(empresa=ajena, nombre="Ajeno", dias=[0], abre=time(7), cierra=time(20))
        self.guardar(EMPRESA)
        r = self.guardar(con(EMPRESA, locales=[{**EMPRESA["locales"][0], "id": local_ajeno.id}]))
        self.assertEqual(r.status_code, 400)
        local_ajeno.refresh_from_db()
        self.assertEqual((local_ajeno.nombre, local_ajeno.empresa_id), ("Ajeno", ajena.id))

    def test_escenario_de_cada_rubro(self):
        # RN-004
        esperado = {
            "panaderia_pasteleria": "panaderia",
            "comida_preparada": "panaderia",
            "frutas_verduras": "frutas",
            "carniceria": "frutas",
            "flores": "frutas",
        }
        for rubro, escenario in esperado.items():
            with self.subTest(rubro):
                self.assertEqual(Empresa(rubro=rubro).escenario, escenario)

    def test_bloqueada_con_productos_confirmados(self):
        self.guardar(EMPRESA)
        empresa = Empresa.objects.get()
        Producto.objects.create(empresa=empresa, nombre="280", confirmado=True)
        self.assertFalse(self.cliente.get("/api/empresa").json()["editable"])
        r = self.guardar(con(EMPRESA, nombre="Otro nombre"))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "empresa_bloqueada")
        self.assertEqual(Empresa.objects.get().nombre, "Panadería La Espiga")

    def armar_archivo_aprobado(self):
        empresa = Empresa.objects.get()
        local = empresa.locales.get()
        archivo = ArchivoVentas.objects.create(
            empresa=empresa, tipo="historia", extension=".csv", estado="revisado", veredicto="aprobado"
        )
        producto = Producto.objects.create(empresa=empresa, nombre="280")
        Venta.objects.create(empresa=empresa, local=local, producto=producto, fecha=date(2024, 6, 25), cantidad=4.0)
        empresa.vende_en_unidades = True
        empresa.save()
        return archivo

    def test_cambiar_los_locales_descarta_el_archivo_aprobado(self):
        creada = self.guardar(EMPRESA).json()
        archivo = self.armar_archivo_aprobado()
        r = self.guardar(con(EMPRESA, locales=[{**creada["locales"][0], "nombre": "Providencia Norte"}]))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["archivo_descartado"])
        self.assertIsNone(r.json()["vende_en_unidades"])
        archivo.refresh_from_db()
        self.assertEqual(archivo.estado, "reemplazado")
        self.assertFalse(Venta.objects.exists())
        self.assertFalse(Producto.objects.exists())
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "subir_ventas")

    def test_cambiar_solo_horas_no_descarta_el_archivo(self):
        creada = self.guardar(EMPRESA).json()
        self.armar_archivo_aprobado()
        r = self.guardar(con(EMPRESA, locales=[{**creada["locales"][0], "cierra": "22:00"}]))
        self.assertFalse(r.json()["archivo_descartado"])
        self.assertEqual(Venta.objects.count(), 1)


class PanelTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user("catalina@ejemplo.cl", "Catalina", "pan-amasado-2024")
        self.empresa = Empresa.objects.create(
            usuario=self.usuario, nombre="La Espiga", rubro="panaderia_pasteleria", modo="produce"
        )
        # Atiende de lunes a sábado (0 a 5), de 07:00 a 20:00.
        self.local = Local.objects.create(
            empresa=self.empresa, nombre="Providencia", dias=[0, 1, 2, 3, 4, 5], abre=time(7), cierra=time(20)
        )
        self.cliente = APIClient()
        self.cliente.force_authenticate(self.usuario)

    def test_empresa_recien_creada(self):
        r = self.cliente.get("/api/panel")
        self.assertEqual(r.status_code, 200)
        panel = r.json()
        self.assertEqual(panel["paso"], "subir_ventas")
        self.assertEqual(
            panel["disponible"], {"subir_ventas": True, "produccion": False, "resultados": False, "datos": False}
        )
        self.assertEqual(panel["requisitos"]["columnas"], ["fecha", "producto", "cantidad"])
        self.assertEqual(panel["requisitos"]["columnas_opcionales"], ["local", "categoria"])
        self.assertFalse(panel["requisitos"]["local_obligatorio"])
        self.assertEqual((panel["requisitos"]["dias_minimos"], panel["requisitos"]["dias_motor"]), (14, 90))
        self.assertEqual(
            panel["etiquetas"], {"requisitos.dias_minimos": "supuesto", "requisitos.dias_motor": "supuesto"}
        )
        self.assertEqual(panel["avisos"], [])

    def test_con_dos_locales_el_local_es_obligatorio(self):
        Local.objects.create(empresa=self.empresa, nombre="Ñuñoa", dias=[0], abre=time(7), cierra=time(20))
        self.assertTrue(self.cliente.get("/api/panel").json()["requisitos"]["local_obligatorio"])

    def vender(self, fecha):
        producto = Producto.objects.create(empresa=self.empresa, nombre=f"p{fecha}")
        Venta.objects.create(empresa=self.empresa, local=self.local, producto=producto, fecha=fecha, cantidad=1.0)

    def test_aviso_de_dia_incompleto_con_un_reloj_fijo(self):
        # 2024-06-25 es martes (1): el local atiende y cierra a las 20:00, hora de Chile.
        self.vender(date(2024, 6, 25))
        antes_del_cierre = datetime(2024, 6, 25, 15, 0, tzinfo=CHILE)
        despues_del_cierre = datetime(2024, 6, 25, 20, 30, tzinfo=CHILE)
        al_dia_siguiente = datetime(2024, 6, 26, 9, 0, tzinfo=CHILE)
        self.assertEqual(
            armar_panel(self.empresa, ahora=antes_del_cierre)["avisos"],
            ["Tus ventas llegan hasta hoy y el local Providencia todavía no cierra: el día puede estar incompleto."],
        )
        self.assertEqual(armar_panel(self.empresa, ahora=despues_del_cierre)["avisos"], [])
        self.assertEqual(armar_panel(self.empresa, ahora=al_dia_siguiente)["avisos"], [])

    def test_aviso_usa_la_hora_de_chile(self):
        # 23:30 UTC del 25-06 son las 19:30 del 25-06 en Chile (UTC-4 en junio): falta para cerrar.
        self.vender(date(2024, 6, 25))
        ahora_utc = datetime(2024, 6, 25, 23, 30, tzinfo=ZoneInfo("UTC"))
        with mock.patch("empresas.panel.timezone.now", return_value=ahora_utc):
            avisos = self.cliente.get("/api/panel").json()["avisos"]
        self.assertEqual(len(avisos), 1)

    def test_sin_aviso_si_el_local_no_atiende_ese_dia(self):
        # 2024-06-30 es domingo (6): el local no atiende.
        self.vender(date(2024, 6, 30))
        self.assertEqual(armar_panel(self.empresa, ahora=datetime(2024, 6, 30, 10, 0, tzinfo=CHILE))["avisos"], [])
