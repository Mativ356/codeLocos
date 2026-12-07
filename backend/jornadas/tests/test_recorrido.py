"""El recorrido completo de la demo, solo con la API (T057, SC-001, principio VI).

Sigue `quickstart.md` de punta a punta: registrarse, la empresa, subir `tienda_demo.csv`,
confirmar columnas y productos, aprender, la producción del 26-06-2024, un cambio con motivo, un
número en la fila «sin sugerencia», aprobar, la planilla, cerrar con `dia_2024-06-26.csv`, cómo
resultó y la producción del 27-06-2024. Con sesión y CSRF de verdad, como un navegador.

En cada respuesta revisa dos cosas:
- **el paso del panel** esperado en esa etapa;
- **las etiquetas** (RN-011): cada número de la respuesta va como `{"valor", "etiqueta"}` o su
  campo está en el `etiquetas` de esa respuesta. Los identificadores no son cifras.
"""
import re
from unittest import TestCase as PruebaSimple

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from justo.pruebas import ConMediaTemporal, archivo_demo

ETIQUETAS = {"medido", "estimado", "supuesto", "ilustrativo"}
# Los números que no son cifras: identificadores, posiciones y días de la semana del local.
NO_SON_CIFRAS = re.compile(
    r"(^|\.)(id|orden|fila|archivo)$|^corrida$|^faltan_numeros\[\]$|^locales\[\]\.dias\[\]$"
)


def campos_numericos(dato, ruta=""):
    """Los números de una respuesta con su ruta («locales[].filas[].propuesta.valor»), menos los
    que van dentro de una cifra `{"valor", "etiqueta"}`."""
    if isinstance(dato, dict):
        if set(dato) >= {"valor", "etiqueta"}:
            return
        for clave, valor in dato.items():
            yield from campos_numericos(valor, f"{ruta}.{clave}" if ruta else clave)
    elif isinstance(dato, list):
        for valor in dato:
            yield from campos_numericos(valor, f"{ruta}[]")
    elif isinstance(dato, (int, float)) and not isinstance(dato, bool):
        yield ruta


def cifras(dato):
    """Las etiquetas de las cifras `{"valor", "etiqueta"}` de una respuesta."""
    if isinstance(dato, dict):
        if set(dato) >= {"valor", "etiqueta"}:
            yield dato["etiqueta"]
            return
        for valor in dato.values():
            yield from cifras(valor)
    elif isinstance(dato, list):
        for valor in dato:
            yield from cifras(valor)


def cubre(clave, ruta):
    """Si una clave de `etiquetas` cubre la ruta de un número.

    `resumen.*` cubre todo lo de `resumen`; `costos` cubre todo lo de `costos`. Lo que va después
    de « = » o entre paréntesis al final puede precisar un caso («productos[].vendido (origen
    sin_lineas)»), pero los paréntesis también son parte de nombres de columna («Lo que haría el
    dueño (medido)»): se prueba la clave tal cual y sin el caso."""
    for campo in {clave, re.sub(r"\s*\(.*\)$", "", clave).split(" = ")[0]}:
        if campo.endswith(".*") and ruta.startswith(campo[:-1]):
            return True
        if ruta == campo or ruta.startswith(campo + ".") or ruta.startswith(campo + "[]"):
            return True
    return False


def sin_etiqueta(cuerpo):
    etiquetas = cuerpo.get("etiquetas", {}) if isinstance(cuerpo, dict) else {}
    return sorted({
        ruta for ruta in campos_numericos(cuerpo)
        if not NO_SON_CIFRAS.search(ruta) and not any(cubre(clave, ruta) for clave in etiquetas)
    })


class RevisorTest(PruebaSimple):
    """El revisor de etiquetas, con respuestas a mano."""

    def test_encuentra_un_numero_sin_etiqueta(self):
        cuerpo = {"id": 3, "resumen": {"dias": 90}, "filas": [{"fila": 2, "cantidad": 1.5}],
                  "etiquetas": {"resumen.*": "medido"}}
        self.assertEqual(sin_etiqueta(cuerpo), ["filas[].cantidad"])

    def test_cifras_claves_con_caso_y_nombres_con_parentesis(self):
        cuerpo = {"venta_media": {"valor": 2.0, "etiqueta": "medido"},
                  "productos": [{"vendido": {"valor": 0.0, "etiqueta": "supuesto"}, "sobro": 1.0}],
                  "columnas": {"Lo que haría el dueño (medido)": 4.0, "Otra (x)": 1.0},
                  "costos": {"precio": 1.0},
                  "etiquetas": {"productos[].sobro (si sobró)": "medido", "costos": "supuesto",
                                "columnas.Lo que haría el dueño (medido)": "medido"}}
        self.assertEqual(sin_etiqueta(cuerpo), ["columnas.Otra (x)"])
        self.assertEqual(set(cifras(cuerpo)), {"medido", "supuesto"})


@override_settings(JUSTO_MOTOR_EN_HILO=False)
class RecorridoTest(ConMediaTemporal, TestCase):
    def setUp(self):
        self.cliente = APIClient(enforce_csrf_checks=True)
        self.respuestas = []

    # -- Peticiones como un navegador ---------------------------------------------------------

    def pedir(self, metodo, ruta, datos=None, esperado=200, formato="json"):
        token = self.cliente.cookies["csrftoken"].value if "csrftoken" in self.cliente.cookies else ""
        extra = {"HTTP_X_CSRFTOKEN": token}
        if datos is None:
            r = getattr(self.cliente, metodo)("/api" + ruta, **extra)
        else:
            r = getattr(self.cliente, metodo)("/api" + ruta, datos, format=formato, **extra)
        self.assertEqual(r.status_code, esperado, f"{metodo.upper()} {ruta}: {r.content[:500]}")
        if r["Content-Type"].startswith("application/json"):
            cuerpo = r.json()
            self.respuestas.append((f"{metodo.upper()} {ruta}", cuerpo))
            return cuerpo
        return r

    def paso(self, esperado):
        panel = self.pedir("get", "/panel")
        self.assertEqual(panel["paso"], esperado)
        return panel

    def aprender(self, metodo, ruta, datos=None, esperado=202):
        """Lanza la corrida y la corre en este hilo (D10), como la terminaría el hilo real."""
        with self.captureOnCommitCallbacks(execute=True):
            return self.pedir(metodo, ruta, datos, esperado=esperado)

    def subir(self, ruta, nombre):
        return self.pedir("post", ruta, {"archivo": SimpleUploadedFile(nombre, archivo_demo(nombre))},
                          esperado=201, formato="multipart")

    # -- El recorrido -------------------------------------------------------------------------

    def test_de_registrarse_a_la_produccion_del_27(self):
        # 1. Registrarse.
        self.pedir("get", "/csrf")
        cuenta = self.pedir("post", "/cuenta/registro", {
            "nombre": "Catalina", "correo": "catalina@ejemplo.cl", "contrasena": "pan-amasado-2024"}, esperado=201)
        self.assertEqual(cuenta["siguiente"], "empresa")

        # 2. La empresa con un local.
        self.pedir("put", "/empresa", {
            "nombre": "La Espiga", "rubro": "panaderia_pasteleria", "modo": "produce",
            "locales": [{"nombre": "768", "dias": [0, 1, 2, 3, 4, 5, 6], "abre": "07:00", "cierra": "20:00"}]})
        self.paso("subir_ventas")

        # 3 y 4. Subir la historia y revisarla con las columnas propuestas.
        subida = self.subir("/ventas/archivos", "tienda_demo.csv")
        self.assertEqual(subida["columnas_propuestas"], {
            "fecha": "fecha", "producto": "producto", "cantidad": "cantidad", "local": "local",
            "categoria": "categoria"})
        self.paso("confirmar_columnas")
        self.pedir("post", f"/ventas/archivos/{subida['id']}/vista", {"asignacion": subida["columnas_propuestas"]})
        revision = self.pedir("post", f"/ventas/archivos/{subida['id']}/revision",
                              {"asignacion": subida["columnas_propuestas"]})
        self.assertEqual(revision["veredicto"], "aprobado")
        resumen = revision["resumen"]
        self.assertEqual((resumen["desde"], resumen["hasta"], resumen["dias"], resumen["productos"], resumen["locales"]),
                         ("2024-03-28", "2024-06-25", 90, 33, 1))
        self.paso("revisar_productos")
        self.pedir("get", f"/ventas/archivos/{subida['id']}")
        self.pedir("get", "/ventas/archivos")

        # 5. Confirmar productos y aprender.
        productos = self.pedir("get", "/productos")
        self.assertEqual(productos["conteo"]["todos"], 33)
        corrida = self.aprender("post", "/productos/confirmar")
        self.assertEqual(corrida["corrida"]["estado"], "en_cola")
        self.assertEqual(self.pedir("get", "/corrida")["estado"], "listo")

        # 6. El diagnóstico: la mejora de la tienda 768 (docs/mejora-por-tienda.md).
        diagnostico = self.pedir("get", "/diagnostico")
        self.assertAlmostEqual(diagnostico["diagnostico"]["mejora"], 0.2009, places=4)

        # 7. La producción del 26-06-2024.
        self.paso("aprobar")
        produccion = self.pedir("get", "/produccion")
        self.assertEqual(produccion["fecha"], "2024-06-26")
        filas = produccion["locales"][0]["filas"]
        self.assertEqual(len(filas), 33)
        self.assertEqual(len(produccion["faltan_numeros"]), 1)  # el 860, por encargo
        fila = next(f for f in filas if f["producto"]["nombre"] == "280")
        self.pedir("get", f"/productos/{fila['producto']['id']}/serie")

        # 8. Un cambio con motivo, un número en la fila «sin sugerencia», aprobar y la planilla.
        self.pedir("patch", f"/produccion/filas/{fila['id']}", {"cantidad": 4.5, "motivo": "evento"})
        self.pedir("patch", f"/produccion/filas/{produccion['faltan_numeros'][0]}", {"cantidad": 0.5})
        self.assertEqual(self.pedir("post", "/produccion/aprobar")["estado"], "aprobada")
        planilla = self.pedir("get", "/produccion/planilla.csv")
        self.assertEqual(len(planilla.content.decode("utf-8-sig").splitlines()), 34)  # encabezado y 33
        self.paso("cerrar_dia")

        # 9. Cerrar el 26-06-2024 con «sí».
        dia = self.subir("/cierre/archivo", "dia_2024-06-26.csv")
        self.assertEqual(dia["lineas_del_dia"], 33)
        cierre = {"archivo": dia["id"], "no_abrio": False, "produjo_lo_aprobado": True}
        self.pedir("post", "/cierre/deducir", cierre)
        self.aprender("post", "/cierre", cierre, esperado=201)

        # 10. Cómo resultó y la producción del 27-06-2024.
        resultados = self.pedir("get", "/resultados")
        cambiada = next(p for p in resultados["productos"] if p["producto"]["nombre"] == "280")
        self.assertEqual((cambiada["estado"], cambiada["acerto"]), ("quedo_bien", "cambio"))
        self.assertEqual(self.pedir("get", "/corrida")["estado"], "listo")
        panel = self.paso("aprobar")
        self.assertEqual(panel["fecha"], "2024-06-27")
        self.assertEqual(self.pedir("get", "/produccion")["fecha"], "2024-06-27")
        self.pedir("get", "/diagnostico")

        # Cada número de cada respuesta del recorrido tiene su etiqueta, y es una de las 4 (o, en
        # `etiquetas`, una referencia a la de otro campo).
        self.assertGreater(len(self.respuestas), 25)
        for nombre, cuerpo in self.respuestas:
            with self.subTest(respuesta=nombre):
                self.assertEqual(sin_etiqueta(cuerpo), [])
                self.assertLessEqual(set(cifras(cuerpo)), ETIQUETAS)
                for valor in (cuerpo.get("etiquetas") or {}).values() if isinstance(cuerpo, dict) else ():
                    self.assertTrue(valor in ETIQUETAS or valor.startswith(("la de", "las mismas")), valor)

        # Y la etiqueta es la de la tabla «Etiquetas» del contrato.
        def etiquetas_de(ruta):
            return next(c for n, c in reversed(self.respuestas) if n == ruta)["etiquetas"]

        self.assertEqual(etiquetas_de("GET /panel")["requisitos.dias_minimos"], "supuesto")
        self.assertEqual(etiquetas_de(f"POST /ventas/archivos/{subida['id']}/revision")["resumen.dias"], "medido")
        self.assertEqual(etiquetas_de("GET /productos")["productos[].venta_media"], "medido")
        diag = etiquetas_de("GET /diagnostico")
        self.assertEqual((diag["diagnostico.mejora"], diag["costos"]), ("medido", "supuesto"))
        prod = etiquetas_de("GET /produccion")
        self.assertEqual((prod["locales[].filas[].redondeo"], prod["locales[].filas[].aprobada"], prod["costos"]),
                         ("supuesto", "medido", "supuesto"))
        for fila in filas:  # la propuesta lleva la etiqueta de la sugerida de su fila (RN-011)
            if fila.get("propuesta"):
                origen = fila["columnas"]["Origen de la sugerencia"]
                esperada = "estimado" if origen == "motor" else "medido"
                self.assertEqual((fila["etiqueta_sugerida"], fila["propuesta"]["etiqueta"]), (esperada, esperada))
        cierre_ = etiquetas_de("POST /cierre/deducir")
        self.assertEqual((cierre_["productos[].vendido"], cierre_["productos[].estado = se_agoto"],
                          cierre_["productos[].acerto (se agotó)"], cierre_["umbral_quedo_bien"]),
                         ("medido", "estimado", "estimado", "supuesto"))
        self.assertEqual(etiquetas_de("GET /resultados")["resumen.*"], "medido")
