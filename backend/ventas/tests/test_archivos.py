"""Vistas del archivo de historia (contracts/api.md, «Archivo de historia», T027)."""
import csv
import io
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from justo.pruebas import ConMediaTemporal, archivo_demo, crear_cuenta
from ventas.lectura import leer
from ventas.middleware import LimpiezaOriginales
from ventas.models import ArchivoVentas, LineaProblema, Producto, Venta
from ventas.revision import leer_lineas, revisar

DEMO = {"fecha": "fecha", "producto": "producto", "cantidad": "cantidad", "local": "local", "categoria": "categoria"}


def archivo_csv(filas, columnas=("fecha", "local", "producto", "cantidad"), nombre="ventas.csv"):
    salida = io.StringIO(newline="")
    escritor = csv.writer(salida)
    escritor.writerow(columnas)
    escritor.writerows(filas)
    return SimpleUploadedFile(nombre, salida.getvalue().encode("utf-8"), content_type="text/csv")


def dias(n, producto="pan", local="768", cantidad="3"):
    from datetime import date
    inicio = date(2024, 4, 1)
    return [[(inicio + timedelta(days=i)).isoformat(), local, producto, cantidad] for i in range(n)]


def leer_csv_descargado(respuesta):
    texto = b"".join(respuesta.streaming_content if respuesta.streaming else [respuesta.content])
    assert texto.startswith(b"\xef\xbb\xbf"), "la descarga va en UTF-8 con BOM (D15)"
    return list(csv.reader(io.StringIO(texto.decode("utf-8-sig")), delimiter=";"))


class BaseArchivos(ConMediaTemporal, TestCase):
    def setUp(self):
        LimpiezaOriginales.reiniciar()
        self.usuario, self.empresa, self.cliente = crear_cuenta()

    def subir(self, archivo, cliente=None):
        return (cliente or self.cliente).post("/api/ventas/archivos", {"archivo": archivo}, format="multipart")

    def revisar(self, id, asignacion, cliente=None):
        return (cliente or self.cliente).post(
            f"/api/ventas/archivos/{id}/revision", {"asignacion": asignacion}, format="json"
        )

    def subir_demo(self):
        return self.subir(SimpleUploadedFile("tienda_demo.csv", archivo_demo("tienda_demo.csv")))


class DemoDePuntaAPuntaTest(BaseArchivos):
    def test_subir_ver_y_revisar_la_demo(self):
        r = self.subir_demo()
        self.assertEqual(r.status_code, 201)
        subida = r.json()
        self.assertEqual(subida["columnas"], ["fecha", "local", "producto", "categoria", "cantidad"])
        self.assertEqual(subida["columnas_propuestas"], DEMO)
        self.assertEqual(
            subida["aviso_datos_personales"],
            "El producto, el local y la categoría no deben traer nombres ni datos de clientes.",
        )
        archivo = ArchivoVentas.objects.get(id=subida["id"])
        ruta_original = Path(archivo.original.path)
        self.assertTrue(ruta_original.exists())
        self.assertNotIn("tienda_demo", ruta_original.name)  # nombre aleatorio (RF-048)
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "confirmar_columnas")

        vista = self.cliente.post(f"/api/ventas/archivos/{archivo.id}/vista", {"asignacion": DEMO}, format="json")
        self.assertEqual(vista.status_code, 200)
        filas = vista.json()["filas"]
        self.assertEqual(len(filas), 10)
        self.assertEqual(filas[0]["fecha"], "2024-03-28")

        r = self.revisar(archivo.id, DEMO)
        self.assertEqual(r.status_code, 200)
        revision = r.json()
        self.assertEqual(revision["veredicto"], "aprobado")
        self.assertEqual(
            {k: revision["resumen"][k] for k in ("desde", "hasta", "dias", "semanas", "productos", "locales")},
            {"desde": "2024-03-28", "hasta": "2024-06-25", "dias": 90, "semanas": 12, "productos": 33, "locales": 1},
        )
        self.assertEqual(revision["siguiente"], "revisar_productos")
        self.assertEqual(revision["etiquetas"]["resumen.dias"], "medido")
        self.assertEqual(revision["etiquetas"]["problemas[].lineas"], "medido")

        self.assertEqual(Venta.objects.filter(empresa=self.empresa).count(), 2970)
        self.assertEqual(Producto.objects.filter(empresa=self.empresa, confirmado=False).count(), 33)
        self.empresa.refresh_from_db()
        self.assertFalse(self.empresa.vende_en_unidades)  # la demo trae decimales
        archivo.refresh_from_db()
        self.assertFalse(archivo.original)
        self.assertFalse(ruta_original.exists())
        self.assertEqual(self.archivos_en_media(), [])
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "revisar_productos")

        # La revisión guardada es la misma.
        guardada = self.cliente.get(f"/api/ventas/archivos/{archivo.id}").json()
        self.assertEqual(guardada, revision)
        lista = self.cliente.get("/api/ventas/archivos").json()["archivos"]
        self.assertEqual([(a["id"], a["veredicto"]) for a in lista], [(archivo.id, "aprobado")])

    def test_ventas_guardadas_iguales_a_la_revision_del_modulo(self):
        id = self.subir_demo().json()["id"]
        self.revisar(id, DEMO)
        tabla = leer(archivo_demo("tienda_demo.csv"), "tienda_demo.csv")
        esperado = revisar(tabla, DEMO, ["768"], timezone.localdate())
        guardadas = sorted(
            (v.fecha, v.local.nombre, v.producto.nombre, v.cantidad)
            for v in Venta.objects.select_related("local", "producto")
        )
        self.assertEqual(guardadas, sorted((v["fecha"], v["local"], v["producto"], v["cantidad"]) for v in esperado.ventas))
        p = Producto.objects.get(nombre="44")
        self.assertEqual((p.categoria, p.primera_fecha.isoformat()), ("20", "2024-03-28"))

    def test_ya_revisado_no_se_revisa_otra_vez(self):
        id = self.subir_demo().json()["id"]
        self.revisar(id, DEMO)
        r = self.revisar(id, DEMO)
        self.assertEqual((r.status_code, r.json()["error"]), (409, "ya_revisado"))


class RechazadoTest(BaseArchivos):
    def test_no_deja_ventas_ni_descarga_de_lineas(self):
        filas = dias(10) + [["2024-04-02", "768", "pan", "-1"]]
        id = self.subir(archivo_csv(filas)).json()["id"]
        r = self.revisar(id, DEMO | {"categoria": None})
        cuerpo = r.json()
        self.assertEqual(cuerpo["veredicto"], "rechazado")
        self.assertEqual(cuerpo["siguiente"], "subir_ventas")
        self.assertEqual([m["codigo"] for m in cuerpo["motivos"]], ["menos_de_14_dias"])
        self.assertEqual(cuerpo["problemas"][0]["codigo"], "cantidad_negativa")
        self.assertNotIn("descarga", cuerpo["problemas"][0])
        self.assertFalse(Venta.objects.exists())
        self.assertFalse(Producto.objects.exists())
        self.assertFalse(LineaProblema.objects.exists())
        self.assertEqual(self.archivos_en_media(), [])
        descarga = self.cliente.get(f"/api/ventas/archivos/{id}/problemas/cantidad_negativa.csv")
        self.assertEqual(descarga.status_code, 404)
        self.assertEqual(self.cliente.get("/api/panel").json()["paso"], "subir_ventas")


class ReemplazoTest(BaseArchivos):
    def test_subir_otro_archivo_reemplaza_al_anterior(self):
        primero = self.subir(archivo_csv(dias(20))).json()["id"]
        self.revisar(primero, DEMO | {"categoria": None})
        self.assertEqual(Venta.objects.count(), 20)
        segundo = self.subir(archivo_csv(dias(30, producto="queque"))).json()["id"]
        self.assertEqual(ArchivoVentas.objects.get(id=primero).estado, "reemplazado")
        self.assertFalse(Venta.objects.exists())
        self.assertFalse(Producto.objects.exists())
        self.revisar(segundo, DEMO | {"categoria": None})
        self.assertEqual(list(Producto.objects.values_list("nombre", flat=True)), ["queque"])

    def test_subir_sin_revisar_tambien_reemplaza_y_borra_el_original(self):
        primero = self.subir(archivo_csv(dias(20))).json()["id"]
        self.subir(archivo_csv(dias(20)))
        self.assertFalse(ArchivoVentas.objects.get(id=primero).original)
        self.assertEqual(len(self.archivos_en_media()), 1)

    def test_con_productos_confirmados_ya_no_se_reemplaza(self):
        Producto.objects.create(empresa=self.empresa, nombre="pan", confirmado=True)
        r = self.subir(archivo_csv(dias(20)))
        self.assertEqual((r.status_code, r.json()["error"]), (409, "productos_confirmados"))
        self.assertFalse(ArchivoVentas.objects.exists())


class OriginalVencidoTest(BaseArchivos):
    def test_uno_de_mas_de_24_horas_se_borra(self):
        id = self.subir(archivo_csv(dias(20))).json()["id"]
        ArchivoVentas.objects.filter(id=id).update(subido=timezone.now() - timedelta(hours=25))
        call_command("borrar_originales", stdout=io.StringIO())
        self.assertEqual(self.archivos_en_media(), [])
        r = self.revisar(id, DEMO | {"categoria": None})
        self.assertEqual((r.status_code, r.json()["error"]), (409, "original_vencido"))
        panel = self.cliente.get("/api/panel").json()
        self.assertEqual(panel["paso"], "subir_ventas")
        self.assertIn("24 horas", panel["avisos"][0])

    def test_uno_de_menos_de_24_horas_se_queda(self):
        id = self.subir(archivo_csv(dias(20))).json()["id"]
        ArchivoVentas.objects.filter(id=id).update(subido=timezone.now() - timedelta(hours=23))
        call_command("borrar_originales", stdout=io.StringIO())
        self.assertEqual(len(self.archivos_en_media()), 1)


class ProblemasYDatosGuardadosTest(BaseArchivos):
    """RF-013 y RF-048: la descarga trae la fila y solo lo asignado; no se guarda lo demás."""

    def setUp(self):
        super().setUp()
        columnas = ("fecha", "local", "producto", "cantidad", "cliente")
        filas = [f + ["Juan Pérez"] for f in dias(20)] + [["2024-04-02", "768", "pan", "-3", "María Soto"]]
        self.id = self.subir(archivo_csv(filas, columnas, nombre="ventas de Juan Pérez.csv")).json()["id"]
        self.revision = self.revisar(self.id, DEMO | {"categoria": None}).json()

    def test_descarga_con_fila_y_solo_las_columnas_asignadas(self):
        problema = self.revision["problemas"][0]
        self.assertEqual(problema["descarga"], f"/api/ventas/archivos/{self.id}/problemas/cantidad_negativa.csv")
        r = self.cliente.get(problema["descarga"])
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        self.assertEqual(
            leer_csv_descargado(r),
            [["fila", "fecha", "producto", "cantidad", "local"], ["22", "2024-04-02", "pan", "-3", "768"]],
        )

    def test_no_queda_el_nombre_del_archivo_ni_las_columnas_sin_asignar(self):
        archivo = ArchivoVentas.objects.get(id=self.id)
        self.assertEqual(archivo.columnas, ["fecha", "local", "producto", "cantidad"])
        self.assertEqual(archivo.extension, ".csv")
        guardado = repr(
            [archivo.columnas, archivo.asignacion, archivo.revision, archivo.original.name]
            + list(LineaProblema.objects.values_list("valores", flat=True))
        )
        for dato_personal in ("cliente", "Juan", "María", "Pérez"):
            self.assertNotIn(dato_personal, guardado)

    def test_codigo_sin_lineas_da_un_csv_vacio(self):
        r = self.cliente.get(f"/api/ventas/archivos/{self.id}/problemas/repetida.csv")
        self.assertEqual(leer_csv_descargado(r), [["fila", "fecha", "producto", "cantidad", "local"]])


class PlantillaTest(BaseArchivos):
    def test_trae_las_5_columnas_y_se_lee_con_las_mismas_reglas(self):
        r = self.cliente.get("/api/ventas/plantilla.csv")
        self.assertEqual(r.status_code, 200)
        filas = leer_csv_descargado(r)
        self.assertEqual(filas[0], ["fecha", "local", "producto", "categoria", "cantidad"])
        self.assertEqual(len(filas), 4)
        self.assertTrue(all("ejemplo" in f[2] for f in filas[1:]))
        tabla = leer(r.content, "plantilla.csv")
        lineas, _ = leer_lineas(tabla, DEMO, ["Providencia"], timezone.localdate())
        self.assertEqual([(l.problema, l.cantidad) for l in lineas], [(None, 132.0), (None, 98.5), (None, 120.0)])
        self.assertEqual(lineas[0].fecha.isoformat(), "2024-06-25")


class ErroresDeSubidaTest(BaseArchivos):
    def test_xls_no_se_guarda(self):
        antes = self.archivos_en_media()
        r = self.subir(SimpleUploadedFile("ventas.xls", b"\xd0\xcf\x11\xe0\xa1\xb1"))
        self.assertEqual(r.status_code, 400)
        cuerpo = r.json()
        self.assertEqual(cuerpo["error"], "formato_xls")
        self.assertTrue(cuerpo["mensaje"] and cuerpo["que_hacer"])
        self.assertFalse(ArchivoVentas.objects.exists())
        self.assertEqual(self.archivos_en_media(), antes)

    def test_mas_de_50_mb(self):
        # Se simula con un límite de 20 bytes, sin crear 50 MB.
        archivo = SimpleUploadedFile("ventas.csv", b"fecha,producto,cantidad\n2024-06-25,pan,1\n")
        with mock.patch("ventas.views.LIMITE_BYTES", 20), mock.patch("ventas.lectura.LIMITE_BYTES", 20):
            r = self.subir(archivo)
        self.assertEqual((r.status_code, r.json()["error"]), (400, "muy_grande"))
        self.assertFalse(ArchivoVentas.objects.exists())

    def test_sin_archivo(self):
        r = self.cliente.post("/api/ventas/archivos", {}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertIn("archivo", r.json()["campos"])

    def test_asignacion_con_una_columna_que_no_existe(self):
        id = self.subir(archivo_csv(dias(20))).json()["id"]
        r = self.revisar(id, {**DEMO, "categoria": "no_existe"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("categoria", r.json()["campos"])
        self.assertEqual(ArchivoVentas.objects.get(id=id).estado, "subido")

    def test_archivo_de_otra_empresa_no_existe(self):
        id = self.subir(archivo_csv(dias(20))).json()["id"]
        _, _, otro = crear_cuenta("otra@ejemplo.cl")
        for metodo, ruta, cuerpo in [
            ("get", f"/api/ventas/archivos/{id}", None),
            ("post", f"/api/ventas/archivos/{id}/vista", {"asignacion": DEMO}),
            ("post", f"/api/ventas/archivos/{id}/revision", {"asignacion": DEMO}),
            ("get", f"/api/ventas/archivos/{id}/problemas/repetida.csv", None),
        ]:
            with self.subTest(ruta):
                r = getattr(otro, metodo)(ruta, cuerpo, format="json")
                self.assertEqual((r.status_code, r.json()), (404, {"error": "no_existe", "mensaje": "No encontramos lo que buscas."}))
        self.assertEqual(otro.get("/api/ventas/archivos").json()["archivos"], [])


class LimpiezaTest(BaseArchivos):
    def test_el_middleware_no_limpia_dos_veces_en_la_misma_hora(self):
        ahora = timezone.now()
        LimpiezaOriginales.reiniciar()
        self.assertTrue(LimpiezaOriginales.limpiar_si_toca(ahora))
        self.assertFalse(LimpiezaOriginales.limpiar_si_toca(ahora + timedelta(minutes=59)))
        self.assertTrue(LimpiezaOriginales.limpiar_si_toca(ahora + timedelta(minutes=61)))

    def test_el_middleware_limpia_desde_las_peticiones_para_todas_las_empresas(self):
        _, _, otro = crear_cuenta("otra@ejemplo.cl")
        id = self.subir(archivo_csv(dias(20)), cliente=otro).json()["id"]
        ArchivoVentas.objects.filter(id=id).update(subido=timezone.now() - timedelta(hours=25))
        LimpiezaOriginales.reiniciar()
        with mock.patch("ventas.middleware.borrar_originales_vencidos", wraps=__import__(
            "ventas.limpieza", fromlist=["x"]).borrar_originales_vencidos) as limpiar:
            self.cliente.get("/api/panel")
            self.cliente.get("/api/panel")
        self.assertEqual(limpiar.call_count, 1)
        self.assertFalse(ArchivoVentas.objects.get(id=id).original)
