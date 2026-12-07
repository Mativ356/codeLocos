"""Revisión de un archivo con tablas pequeñas armadas a mano (RF-012 a RF-015, RN-006, RF-034, T022)."""
from datetime import date, timedelta

from django.test import SimpleTestCase

from ventas.lectura import Tabla
from ventas.revision import CIERRE, revisar, vista_previa

HOY = date(2026, 12, 7)
INICIO = date(2024, 4, 1)
COLUMNAS = ["fecha", "local", "producto", "cantidad"]
ASIGNACION = {"fecha": "fecha", "local": "local", "producto": "producto", "cantidad": "cantidad"}


def tabla(filas, columnas=COLUMNAS, separador=","):
    """Una tabla leída; las filas van desde la 2, como en una planilla."""
    filas = [list(f) for f in filas]
    return Tabla(columnas, filas, list(range(2, len(filas) + 2)), separador, "csv", ".csv")


def dias(n, desde=INICIO, local="Centro", producto="pan", cantidad="3", saltar=()):
    """Una línea por día durante `n` días, menos los días de `saltar` (contados desde 0)."""
    return [
        [(desde + timedelta(days=i)).isoformat(), local, producto, cantidad]
        for i in range(n)
        if i not in saltar
    ]


def codigos(revision):
    return [m["codigo"] for m in revision.motivos]


class ProblemasPorLineaTest(SimpleTestCase):
    def test_cada_problema_con_su_conteo_ejemplo_y_fila(self):
        buenas = dias(20)
        malas = [
            ["25-06-24", "Centro", "pan", "3"],          # fila 22: fecha que no se lee
            ["2027-01-01", "Centro", "pan", "3"],        # fila 23: posterior a hoy
            ["2024-04-02", "Centro", "", "3"],           # fila 24: producto vacío
            ["2024-04-02", "", "pan", "3"],              # fila 25: local vacío
            ["2024-04-02", "Centro", "pan", "tres"],     # fila 26: cantidad que no es número
            ["2024-04-02", "Centro", "pan", "-3"],       # fila 27: negativa
            ["2024-04-02", "Centro", "pan", "-5"],       # fila 28: negativa
            buenas[0],                                   # fila 29: repetida de la fila 2
        ]
        r = revisar(tabla(buenas + malas), ASIGNACION, ["Centro"], HOY)
        problemas = {p["codigo"]: p for p in r.problemas}
        self.assertEqual(
            list(problemas),
            ["fecha_ilegible", "fecha_futura", "producto_vacio", "local_vacio",
             "cantidad_no_numero", "cantidad_negativa", "repetida"],
        )
        self.assertEqual(problemas["cantidad_negativa"]["lineas"], 2)
        self.assertEqual(
            problemas["cantidad_negativa"]["ejemplo"],
            {"fila": 27, "valores": {"fecha": "2024-04-02", "local": "Centro", "producto": "pan", "cantidad": "-3"}},
        )
        self.assertEqual(problemas["fecha_ilegible"]["ejemplo"]["fila"], 22)
        self.assertEqual(problemas["repetida"]["ejemplo"]["fila"], 29)
        self.assertTrue(all(p["titulo"] and p["explicacion"] for p in r.problemas))
        self.assertEqual(
            [(l["fila"], l["problema"]) for l in r.lineas_problema],
            [(22, "fecha_ilegible"), (23, "fecha_futura"), (24, "producto_vacio"), (25, "local_vacio"),
             (26, "cantidad_no_numero"), (27, "cantidad_negativa"), (28, "cantidad_negativa"), (29, "repetida")],
        )
        # Ninguna se usa, y el archivo sigue sirviendo con observaciones.
        self.assertEqual(r.resumen["lineas"], 28)
        self.assertEqual(r.resumen["lineas_usadas"], 20)
        self.assertEqual(r.veredicto, "aprobado_con_observaciones")
        self.assertIn("lineas_sin_usar", codigos(r))

    def test_una_linea_cuenta_en_su_primer_problema(self):
        r = revisar(tabla(dias(20) + [["ayer", "Centro", "", "-3"]]), ASIGNACION, ["Centro"], HOY)
        self.assertEqual([(p["codigo"], p["lineas"]) for p in r.problemas], [("fecha_ilegible", 1)])

    def test_repetidas_miran_tambien_las_columnas_sin_asignar(self):
        # Dos boletas iguales en lo asignado pero con distinto número de boleta: no son repetidas,
        # se suman (RF-012).
        columnas = COLUMNAS + ["boleta"]
        filas = [f + [str(i)] for i, f in enumerate(dias(20))]
        filas.append(["2024-04-01", "Centro", "pan", "3", "999"])
        filas.append(["2024-04-01", "Centro", "pan", "3", "999"])  # esta sí es repetida
        r = revisar(tabla(filas, columnas), ASIGNACION, ["Centro"], HOY)
        self.assertEqual([(p["codigo"], p["lineas"]) for p in r.problemas], [("repetida", 1)])
        self.assertEqual(r.resumen["lineas_sumadas"], 1)
        primer_dia = [v for v in r.ventas if v["fecha"] == INICIO]
        self.assertEqual(primer_dia, [{"fecha": INICIO, "local": "Centro", "producto": "pan", "cantidad": 6.0}])


class SumaTest(SimpleTestCase):
    def test_suma_de_boletas_del_mismo_dia_local_y_producto(self):
        filas = dias(20) + [["2024-04-03 10:15", "Centro", "pan", "2,5"]]
        r = revisar(tabla([[*f[:3], f[3]] for f in filas], separador=";"), ASIGNACION, ["Centro"], HOY)
        tercer_dia = [v for v in r.ventas if v["fecha"] == date(2024, 4, 3)]
        self.assertEqual(tercer_dia[0]["cantidad"], 5.5)
        self.assertEqual(r.resumen["lineas_sumadas"], 1)
        self.assertEqual(r.resumen["lineas_usadas"], 21)
        self.assertFalse(r.todas_enteras)

    def test_vende_en_unidades_mira_las_ventas_ya_sumadas(self):
        # 0,25 + 0,75 = 1: sumadas por día son enteras (RN-003).
        filas = dias(20, cantidad="1") + [["2024-04-01", "Centro", "pan", "0,25"], ["2024-04-01", "Centro", "pan", "0,75"]]
        filas[0][3] = "0"
        r = revisar(tabla(filas, separador=";"), ASIGNACION, ["Centro"], HOY)
        self.assertTrue(r.todas_enteras)

    def test_categoria_de_la_primera_linea_y_primera_venta(self):
        columnas = COLUMNAS + ["categoria"]
        filas = [
            ["2024-04-02", "Centro", "pan", "0", "Panes"],
            ["2024-04-01", "Centro", "pan", "0", "Bollería"],   # la más antigua manda
        ] + [f + ["Otra"] for f in dias(20, desde=date(2024, 4, 3))]
        r = revisar(tabla(filas, columnas), {**ASIGNACION, "categoria": "categoria"}, ["Centro"], HOY)
        self.assertEqual(r.productos, {"pan": {"categoria": "Bollería", "primera_fecha": date(2024, 4, 3)}})

    def test_resumen(self):
        filas = dias(30, saltar=(10,)) + dias(30, producto="queque")
        r = revisar(tabla(filas), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(
            r.resumen,
            {"desde": "2024-04-01", "hasta": "2024-04-30", "dias": 30, "semanas": 4, "productos": 2,
             "locales": 1, "dias_sin_venta": 0, "lineas": 59, "lineas_usadas": 59, "lineas_sumadas": 0,
             "etiqueta": "medido"},
        )


class VeredictosTest(SimpleTestCase):
    def test_10_dias_se_rechaza(self):
        r = revisar(tabla(dias(10)), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "rechazado")
        self.assertEqual(codigos(r), ["menos_de_14_dias"])
        texto = r.motivos[0]["texto"]
        self.assertIn("10 días", texto)
        self.assertIn("al menos 14", texto)
        self.assertIn("90 días", texto)
        self.assertEqual(r.ventas, [])

    def test_60_dias_aprobado_con_observaciones_y_semanas_que_faltan(self):
        r = revisar(tabla(dias(60)), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "aprobado_con_observaciones")
        self.assertEqual(codigos(r), ["menos_de_90_dias"])
        self.assertIn("faltan 5 semanas", r.motivos[0]["texto"])

    def test_agrupado_por_mes_se_rechaza(self):
        filas = [[f"2024-{mes:02d}-01", "Centro", "pan", "90"] for mes in range(1, 7)]
        r = revisar(tabla(filas), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "rechazado")
        self.assertEqual(codigos(r), ["dias_sin_venta"])
        self.assertIn("por semana o por mes", r.motivos[0]["texto"])

    def test_dias_sin_venta_como_supuesto(self):
        r = revisar(tabla(dias(95, saltar=(5, 6))), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "aprobado_con_observaciones")
        self.assertEqual(r.resumen["dias_sin_venta"], 2)
        self.assertEqual(r.observaciones[0]["codigo"], "dias_sin_venta")
        self.assertEqual(r.observaciones[0]["etiqueta"], "supuesto")

    def test_sin_columna_de_cantidad(self):
        r = revisar(tabla(dias(95)), {**ASIGNACION, "cantidad": None}, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "rechazado")
        self.assertEqual(codigos(r), ["faltan_columnas"])
        self.assertIn("la cantidad", r.motivos[0]["texto"])

    def test_sin_problemas(self):
        r = revisar(tabla(dias(95) + dias(95, producto="queque")), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "aprobado")
        self.assertEqual((r.motivos, r.observaciones, r.problemas), ([], [], []))
        self.assertTrue(r.aprobado)

    def test_ninguna_linea_sirve(self):
        r = revisar(tabla([["ayer", "Centro", "pan", "1"]]), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "rechazado")
        self.assertEqual(codigos(r), ["sin_lineas_validas"])


class LocalesTest(SimpleTestCase):
    """RN-006."""

    def test_empresa_con_un_local_y_archivo_con_uno_solo(self):
        # El nombre no tiene que coincidir: todo va al único local de la empresa.
        r = revisar(tabla(dias(95, local="Sucursal 1")), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "aprobado")
        self.assertEqual({v["local"] for v in r.ventas}, {"Centro"})

    def test_empresa_con_un_local_y_archivo_sin_columna_de_local(self):
        filas = [f[:1] + f[2:] for f in dias(95)]
        r = revisar(tabla(filas, ["fecha", "producto", "cantidad"]), {**ASIGNACION, "local": None}, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "aprobado")
        self.assertEqual({v["local"] for v in r.ventas}, {"Centro"})

    def test_empresa_con_un_local_y_archivo_con_varios_se_rechaza(self):
        r = revisar(tabla(dias(95) + dias(95, local="Ñuñoa")), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(r.veredicto, "rechazado")
        self.assertEqual(codigos(r), ["varios_locales"])
        self.assertEqual(r.ventas, [])

    def test_empresa_con_varios_locales_necesita_la_columna(self):
        filas = [f[:1] + f[2:] for f in dias(95)]
        r = revisar(tabla(filas, ["fecha", "producto", "cantidad"]), {**ASIGNACION, "local": None},
                    ["Centro", "Ñuñoa"], HOY)
        self.assertEqual(codigos(r), ["falta_columna_local"])

    def test_empresa_con_varios_locales_sin_distinguir_mayusculas_ni_espacios(self):
        filas = dias(95, local=" centro ") + dias(95, local="ÑUÑOA") + [["2024-04-01", "Maipú", "pan", "1"]]
        r = revisar(tabla(filas), ASIGNACION, ["Centro", "Ñuñoa"], HOY)
        self.assertEqual(r.veredicto, "aprobado_con_observaciones")
        self.assertEqual({v["local"] for v in r.ventas}, {"Centro", "Ñuñoa"})
        self.assertEqual([(p["codigo"], p["lineas"]) for p in r.problemas], [("local_no_coincide", 1)])

    def test_empresa_con_varios_locales_y_ninguno_coincide(self):
        r = revisar(tabla(dias(95, local="Maipú")), ASIGNACION, ["Centro", "Ñuñoa"], HOY)
        self.assertEqual(r.veredicto, "rechazado")
        self.assertEqual(codigos(r), ["locales_no_calzan"])


class CierreTest(SimpleTestCase):
    """RF-034: sin umbrales de días; solo las líneas del día."""

    DIA = date(2024, 6, 26)

    def test_con_una_linea_de_otra_fecha(self):
        filas = [
            ["2024-06-26", "Centro", "pan", "3"],
            ["2024-06-26", "Centro", "queque", "1"],
            ["2024-06-25", "Centro", "pan", "4"],
        ]
        r = revisar(tabla(filas), ASIGNACION, ["Centro"], HOY, modo=CIERRE, fecha_cierre=self.DIA)
        self.assertEqual(r.veredicto, "aprobado_con_observaciones")
        self.assertEqual(r.lineas_del_dia, 2)
        self.assertEqual(r.otras_fechas, [date(2024, 6, 25)])
        self.assertEqual([(p["codigo"], p["lineas"]) for p in r.problemas], [("otra_fecha", 1)])
        self.assertEqual(len(r.ventas), 2)
        self.assertEqual(r.motivos, [])  # un día no se rechaza por tener menos de 14 días

    def test_sin_ninguna_linea_del_dia(self):
        filas = [["2024-06-27", "Centro", "pan", "3"], ["2024-06-28", "Centro", "pan", "3"]]
        r = revisar(tabla(filas), ASIGNACION, ["Centro"], HOY, modo=CIERRE, fecha_cierre=self.DIA)
        self.assertEqual(r.lineas_del_dia, 0)
        self.assertEqual(r.otras_fechas, [date(2024, 6, 27), date(2024, 6, 28)])
        self.assertEqual(r.veredicto, "rechazado")

    def test_lineas_del_dia_cuenta_tambien_las_que_tienen_otro_problema(self):
        filas = [["2024-06-26", "Centro", "pan", "-3"]]
        r = revisar(tabla(filas), ASIGNACION, ["Centro"], HOY, modo=CIERRE, fecha_cierre=self.DIA)
        self.assertEqual(r.lineas_del_dia, 1)


class VistaPreviaTest(SimpleTestCase):
    def test_primeras_10_con_la_fecha_como_se_entendio(self):
        filas = [["03-04-2024", "Centro", "pan", "1,5"]] + [
            [f"{d:02d}-04-2024", "Centro", "pan", "-1" if d == 5 else "2"] for d in range(4, 20)
        ]
        filas_vista = vista_previa(tabla(filas, separador=";"), ASIGNACION, ["Centro"], HOY)
        self.assertEqual(len(filas_vista), 10)
        self.assertEqual(
            filas_vista[0],
            {"fila": 2, "fecha_original": "03-04-2024", "fecha": "2024-04-03", "producto": "pan",
             "cantidad": 1.5, "local": "Centro", "categoria": None, "problema": None},
        )
        self.assertEqual(filas_vista[2]["problema"], "cantidad_negativa")
