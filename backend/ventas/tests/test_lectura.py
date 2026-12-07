"""Lectura de archivos y propuesta de columnas (RF-008 a RF-011, SC-003, T021).

Los archivos con formato chileno se generan aquí desde `tienda_demo.csv` (D16): `.gitignore` no
deja subir CSV ni Excel.
"""
import csv
import io
import math
from datetime import date, datetime

from django.test import SimpleTestCase
from openpyxl import Workbook

from justo.pruebas import archivo_demo
from ventas.columnas import errores_asignacion, proponer
from ventas.lectura import ErrorLectura, LIMITE_BYTES, leer, leer_cantidad, leer_fecha
from ventas.revision import leer_lineas, revisar

HOY = date(2026, 12, 7)


def filas_demo():
    texto = archivo_demo("tienda_demo.csv").decode("utf-8")
    lector = csv.reader(io.StringIO(texto))
    encabezado = next(lector)
    return encabezado, list(lector)


def a_dma(iso, sep="-"):
    a, m, d = iso.split("-")
    return f"{d}{sep}{m}{sep}{a}"


def csv_bytes(encabezado, filas, sep, codificacion):
    salida = io.StringIO(newline="")
    escritor = csv.writer(salida, delimiter=sep)
    escritor.writerow(encabezado)
    escritor.writerows(filas)
    return salida.getvalue().encode(codificacion)


def xlsx_bytes(encabezado, filas):
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezado)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def variantes():
    """Las 8 variantes del mismo archivo (SC-003): nombre → (bytes, nombre del archivo)."""
    encabezado, filas = filas_demo()
    i_fecha, i_cantidad = encabezado.index("fecha"), encabezado.index("cantidad")

    def con(fecha=None, cantidad=None):
        nuevas = []
        for fila in filas:
            fila = list(fila)
            if fecha:
                fila[i_fecha] = fecha(fila[i_fecha])
            if cantidad:
                fila[i_cantidad] = cantidad(fila[i_cantidad])
            nuevas.append(fila)
        return nuevas

    coma = lambda c: c.replace(".", ",")
    # Encabezado con tilde, para que Latin-1 importe de verdad.
    encabezado_chileno = ["categoría" if c == "categoria" else c for c in encabezado]
    numeros = lambda fila: [int(v) if v.isdigit() else v for v in fila]

    def para_excel(fila, fecha):
        # Como lo deja Excel: códigos como número, cantidad como número, fecha como se pida.
        fila = numeros(fila)
        fila[i_fecha] = fecha(fila[i_fecha])
        fila[i_cantidad] = float(fila[i_cantidad])
        return fila

    return {
        "csv_coma_utf8": (csv_bytes(encabezado, filas, ",", "utf-8"), "ventas.csv"),
        "csv_punto_y_coma_latin1": (
            csv_bytes(encabezado_chileno, con(fecha=a_dma, cantidad=coma), ";", "latin-1"),
            "ventas.csv",
        ),
        "csv_con_bom": (csv_bytes(encabezado, filas, ",", "utf-8-sig"), "ventas.csv"),
        "fechas_dd-mm-aaaa": (csv_bytes(encabezado, con(fecha=a_dma), ",", "utf-8"), "ventas.csv"),
        "fechas_dd/mm/aaaa": (
            csv_bytes(encabezado, con(fecha=lambda f: a_dma(f, "/")), ",", "utf-8"), "ventas.csv"
        ),
        "fechas_con_hora": (
            csv_bytes(encabezado, con(fecha=lambda f: a_dma(f) + " 13:45:10"), ",", "utf-8"), "ventas.csv"
        ),
        "xlsx_fechas_de_excel": (
            xlsx_bytes(encabezado, [
                para_excel(f, lambda v: datetime.strptime(v, "%Y-%m-%d")) for f in filas
            ]),
            "ventas.xlsx",
        ),
        "xlsx_fechas_como_texto": (
            xlsx_bytes(encabezado, [para_excel(f, lambda v: a_dma(v, "/")) for f in filas]),
            "ventas.xlsx",
        ),
    }


def leida(contenido, nombre):
    """La tabla leída: cada línea con su fecha, producto, cantidad, local y categoría."""
    tabla = leer(contenido, nombre)
    asignacion = proponer(tabla.columnas)
    lineas, _ = leer_lineas(tabla, asignacion, ["768"], HOY)
    return tabla, asignacion, [
        (l.fila, l.fecha, l.producto, l.cantidad, l.local, l.categoria, l.problema) for l in lineas
    ]


class VariantesTest(SimpleTestCase):
    """SC-003: el mismo archivo en 8 formatos se lee igual."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.variantes = variantes()
        tabla, asignacion, cls.base = leida(*cls.variantes["csv_coma_utf8"])
        cls.revision_base = revisar(tabla, asignacion, ["768"], HOY)

    def test_la_base_es_la_demo(self):
        self.assertEqual(len(self.base), 2970)
        self.assertEqual(self.base[0], (2, date(2024, 3, 28), "44", 0.9, "768", "20", None))
        self.assertEqual(self.revision_base.veredicto, "aprobado")

    def test_las_8_variantes_dan_la_misma_tabla_leida(self):
        self.assertEqual(len(self.variantes), 8)
        for nombre, (contenido, archivo) in self.variantes.items():
            with self.subTest(nombre):
                tabla, asignacion, lineas = leida(contenido, archivo)
                self.assertEqual(
                    asignacion,
                    {"fecha": "fecha", "producto": "producto", "cantidad": "cantidad", "local": "local",
                     "categoria": tabla.columnas[3]},
                )
                revision = revisar(tabla, asignacion, ["768"], HOY)
                self.assertEqual(revision.resumen, self.revision_base.resumen)
                if tabla.formato == "csv":
                    self.assertEqual(lineas, self.base)
                    self.assertEqual(revision.ventas, self.revision_base.ventas)
                else:
                    # Excel guarda los números con 15 dígitos significativos: el CSV de la demo trae
                    # «1.3599999999999999» y Excel lo devuelve como 1.36. Todo lo demás es exacto.
                    self.assertMismasCantidades(lineas, self.base, posicion=3)
                    self.assertMismasCantidades(
                        [tuple(v.values()) for v in revision.ventas],
                        [tuple(v.values()) for v in self.revision_base.ventas],
                        posicion=3,
                    )

    def assertMismasCantidades(self, lineas, base, posicion):
        self.assertEqual(len(lineas), len(base))
        for linea, esperada in zip(lineas, base):
            self.assertEqual(linea[:posicion] + linea[posicion + 1:], esperada[:posicion] + esperada[posicion + 1:])
            self.assertTrue(math.isclose(linea[posicion], esperada[posicion], rel_tol=1e-12), (linea, esperada))

    def test_separador_detectado(self):
        self.assertEqual(leer(*self.variantes["csv_coma_utf8"]).separador, ",")
        self.assertEqual(leer(*self.variantes["csv_punto_y_coma_latin1"]).separador, ";")
        self.assertIsNone(leer(*self.variantes["xlsx_fechas_de_excel"]).separador)


class FechasTest(SimpleTestCase):
    def test_dia_mes_anio(self):
        self.assertEqual(leer_fecha("03-04-2024"), date(2024, 4, 3))  # 3 de abril, no 4 de marzo
        self.assertEqual(leer_fecha("3/4/2024"), date(2024, 4, 3))
        self.assertEqual(leer_fecha(" 25-06-2024 "), date(2024, 6, 25))

    def test_anio_mes_dia_y_hora(self):
        self.assertEqual(leer_fecha("2024-06-25"), date(2024, 6, 25))
        self.assertEqual(leer_fecha("2024/06/25"), date(2024, 6, 25))
        self.assertEqual(leer_fecha("25-06-2024 23:59"), date(2024, 6, 25))
        self.assertEqual(leer_fecha("2024-06-25T08:00:00.123"), date(2024, 6, 25))

    def test_fechas_de_excel(self):
        self.assertEqual(leer_fecha(datetime(2024, 6, 25, 14, 30)), date(2024, 6, 25))
        self.assertEqual(leer_fecha(date(2024, 6, 25)), date(2024, 6, 25))

    def test_no_se_leen(self):
        for valor in ["25-06-24", "31-02-2024", "2024-13-01", "03-04/2024", "ayer", "", None, 45467, 45467.0]:
            with self.subTest(valor=valor):
                self.assertIsNone(leer_fecha(valor))


class CantidadesTest(SimpleTestCase):
    def test_punto_y_coma_usa_coma_decimal_y_punto_de_miles(self):
        self.assertEqual(leer_cantidad("1.500,5", ";"), 1500.5)
        self.assertEqual(leer_cantidad("1.234.567", ";"), 1234567.0)
        self.assertEqual(leer_cantidad("4,25", ";"), 4.25)
        self.assertEqual(leer_cantidad("-3", ";"), -3.0)
        # El punto solo vale como miles: «12.5» no se lee como 125.
        self.assertIsNone(leer_cantidad("12.5", ";"))
        self.assertIsNone(leer_cantidad("1.50,5", ";"))

    def test_coma_usa_punto_decimal(self):
        self.assertEqual(leer_cantidad("0.9", ","), 0.9)
        self.assertEqual(leer_cantidad("132", ","), 132.0)
        self.assertIsNone(leer_cantidad("1,5", ","))
        self.assertIsNone(leer_cantidad("1.500,5", ","))

    def test_excel_toma_el_numero_de_la_celda(self):
        self.assertEqual(leer_cantidad(4, None), 4.0)
        self.assertEqual(leer_cantidad(0.95, None), 0.95)
        self.assertEqual(leer_cantidad("4,5", None), 4.5)
        self.assertIsNone(leer_cantidad(float("nan"), None))
        self.assertIsNone(leer_cantidad(True, None))

    def test_no_son_numeros(self):
        for valor in ["", "abc", "4 kg", "1e3", None]:
            with self.subTest(valor=valor):
                self.assertIsNone(leer_cantidad(valor, ";"))
                self.assertIsNone(leer_cantidad(valor, ","))

    def test_se_guardan_todos_los_decimales(self):
        self.assertTrue(math.isclose(leer_cantidad("0,123456", ";"), 0.123456))


class ArchivosQueNoSeLeenTest(SimpleTestCase):
    def assertError(self, codigo, contenido, nombre, **kwargs):
        with self.assertRaises(ErrorLectura) as error:
            leer(contenido, nombre, **kwargs)
        self.assertEqual(error.exception.codigo, codigo)
        self.assertTrue(error.exception.mensaje)
        self.assertTrue(error.exception.que_hacer)
        return error.exception

    def test_xls(self):
        error = self.assertError("formato_xls", b"\xd0\xcf\x11\xe0", "ventas.XLS")
        self.assertIn(".xlsx", " ".join(error.que_hacer))

    def test_danados(self):
        self.assertError("no_se_lee", b"esto no es un zip", "ventas.xlsx")
        self.assertError("no_se_lee", b"PK\x03\x04\x00\x00basura", "ventas.xlsx")
        self.assertError("no_se_lee", b"\x00\x01\x02binario", "ventas.csv")

    def test_vacios_y_sin_lineas(self):
        self.assertError("no_se_lee", b"", "ventas.csv")
        self.assertError("no_se_lee", b"fecha,producto,cantidad\r\n", "ventas.csv")

    def test_otro_formato(self):
        self.assertError("no_se_lee", b"fecha,producto", "ventas.txt")
        self.assertError("no_se_lee", b"fecha,producto", "ventas")

    def test_mas_de_50_mb_simulado_con_el_tamano(self):
        error = self.assertError("muy_grande", b"fecha,producto,cantidad\n", "ventas.csv", tamano=LIMITE_BYTES + 1)
        self.assertIn("50 MB", error.mensaje)
        leer(b"fecha,producto,cantidad\n2024-06-25,pan,1\n", "ventas.csv", tamano=LIMITE_BYTES)


class FormaDeLaTablaTest(SimpleTestCase):
    def test_numero_de_fila_como_en_una_planilla(self):
        contenido = b"fecha,producto,cantidad\n2024-06-24,pan,1\n\n2024-06-25,pan,2\n"
        tabla = leer(contenido, "v.csv")
        self.assertEqual(tabla.numeros, [2, 4])
        self.assertEqual(tabla.vacias, 1)

    def test_fila_corta_se_completa(self):
        tabla = leer(b"fecha,producto,cantidad\n2024-06-24,pan\n", "v.csv")
        self.assertEqual(tabla.filas[0], ["2024-06-24", "pan", ""])

    def test_encabezados_repetidos_o_vacios(self):
        tabla = leer(b"fecha,cantidad,,Cantidad\n2024-06-24,1,x,2\n", "v.csv")
        self.assertEqual(tabla.columnas, ["fecha", "cantidad", "columna 3", "Cantidad (2)"])

    def test_xlsx_numero_de_fila_y_codigos_como_texto(self):
        contenido = xlsx_bytes(["fecha", "producto", "cantidad"], [
            [datetime(2024, 6, 24), 280, 3],
            [None, None, None],
            [datetime(2024, 6, 25), 280, 2.5],
        ])
        tabla = leer(contenido, "v.xlsx")
        self.assertEqual(tabla.numeros, [2, 4])
        lineas, _ = leer_lineas(tabla, proponer(tabla.columnas), ["768"], HOY)
        self.assertEqual([(l.producto, l.cantidad) for l in lineas], [("280", 3.0), ("280", 2.5)])


class PropuestaTest(SimpleTestCase):
    def test_encabezados_de_la_demo(self):
        self.assertEqual(
            proponer(["fecha", "local", "producto", "categoria", "cantidad"]),
            {"fecha": "fecha", "producto": "producto", "cantidad": "cantidad", "local": "local",
             "categoria": "categoria"},
        )

    def test_nombres_de_otra_caja(self):
        self.assertEqual(
            proponer(["fecha_venta", "descripcion", "unidades", "sucursal"]),
            {"fecha": "fecha_venta", "producto": "descripcion", "cantidad": "unidades",
             "local": "sucursal", "categoria": None},
        )

    def test_tildes_y_mayusculas(self):
        self.assertEqual(
            proponer(["Día", "Artículo", "Kilos", "Tienda", "Familia"]),
            {"fecha": "Día", "producto": "Artículo", "cantidad": "Kilos", "local": "Tienda",
             "categoria": "Familia"},
        )

    def test_la_plata_no_es_cantidad(self):
        propuesta = proponer(["fecha", "producto", "monto_total", "precio unitario", "cantidad vendida"])
        self.assertEqual(propuesta["cantidad"], "cantidad vendida")
        self.assertIsNone(proponer(["fecha", "producto", "total cantidad"])["cantidad"])

    def test_una_columna_un_dato(self):
        # «producto» y «nombre producto» no pueden ser la misma columna para dos datos.
        propuesta = proponer(["fecha", "nombre producto"])
        self.assertEqual(propuesta["producto"], "nombre producto")
        self.assertEqual(list(propuesta.values()).count("nombre producto"), 1)

    def test_errores_de_asignacion(self):
        columnas = ["fecha", "producto", "cantidad"]
        self.assertEqual(errores_asignacion({"fecha": "fecha", "producto": "producto"}, columnas), {})
        self.assertIn("cantidad", errores_asignacion({"cantidad": "no_existe"}, columnas))
        self.assertIn("producto", errores_asignacion({"fecha": "fecha", "producto": "fecha"}, columnas))
        self.assertIn("asignacion", errores_asignacion({"precio": "fecha"}, columnas))
        self.assertIn("asignacion", errores_asignacion(["fecha"], columnas))
