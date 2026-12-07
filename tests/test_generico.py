"""Pruebas del motor genérico (spec 003, research D10).

Todas usan datos reales de FreshRetailNet. Si falta un archivo de datos, la prueba FALLA (no se
salta). La puerta es TestIgualdad: con FreshRetailNet el motor genérico debe dar exactamente lo
mismo que el cliente A (RN-002, SC-001).
"""
import copy
import dataclasses
import unittest
import warnings
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import preparar_ejemplo
from produccion import cliente_a, generico
from produccion import tabla as tabla_spec002

RAIZ = Path(__file__).resolve().parent.parent
HOY = date(2024, 6, 25)
MANANA = pd.Timestamp(2024, 6, 26)


@lru_cache(maxsize=None)
def datos():
    try:
        return cliente_a.cargar(RAIZ)
    except FileNotFoundError as e:
        raise AssertionError(f'Las pruebas del motor genérico no se pueden correr sin datos: {e}') from e


@lru_cache(maxsize=None)
def empresa():
    """Las 40 tiendas hasta hoy, con todas las columnas, y lo planificado para mañana."""
    return preparar_ejemplo.tabla_freshretailnet(RAIZ, HOY, datos())


def tienda(columnas=('fecha', 'local', 'producto', 'categoria', 'cantidad'), cual=0):
    """La tabla de una tienda de la muestra (la primera, por defecto), con las columnas pedidas."""
    tabla, _ = empresa()
    local = datos().tiendas[cual]
    return tabla.loc[tabla['local'] == local, list(columnas)].reset_index(drop=True)


def sin_avisos(funcion, *args, **kwargs):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)      # el notebook también los silencia
        return funcion(*args, **kwargs)


class TestIgualdad(unittest.TestCase):
    """T006 a T008 (y T017): el genérico con FreshRetailNet reproduce al cliente A."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.a = sin_avisos(cliente_a.correr_motor, RAIZ)
        except FileNotFoundError as e:
            raise AssertionError(f'La puerta no se puede pasar sin datos: {e}') from e
        tabla, manana = empresa()
        cls.m = generico.armar_matrices(tabla, manana)
        cls.g = sin_avisos(generico.correr_motor, cls.m)

    def test_dimensiones(self):
        self.assertEqual(self.m.D, 90)
        self.assertEqual(self.m.venta.shape, (2481, 91))
        self.assertEqual(self.m.manana, MANANA)
        self.assertEqual(self.m.ceros_asumidos, 0)

    def test_orden_de_las_series(self):
        np.testing.assert_array_equal(self.m.series[['local', 'producto']].to_numpy(),
                                      self.a.series[['store_id', 'product_id']].to_numpy())

    def test_clases_eleccion_y_encargo(self):
        c = self.g.corrida
        np.testing.assert_array_equal(c.clase_a, self.a.clase_a)
        np.testing.assert_array_equal(c.clase_final, self.a.clase_final)
        np.testing.assert_array_equal(c.eleccion_final, self.a.eleccion_final)
        np.testing.assert_array_equal(c.encargo_final, self.a.encargo_final)
        np.testing.assert_array_equal(c.F_sel, self.a.F_sel)

    def test_pronostico_de_manana_igual_al_primer_dia(self):
        """PUERTA (T008, SC-001)."""
        np.testing.assert_array_equal(self.g.corrida.F_final[:, 0], self.a.F_final[:, 0])
        for k in self.a.pron_final:
            np.testing.assert_array_equal(self.g.corrida.pron_final[k][:, 0], self.a.pron_final[k][:, 0], err_msg=k)

    def test_diagnostico_igual_a_la_celda_42(self):
        """T017: WAPE de evaluación que guarda la celda 42 (3 decimales)."""
        d = generico.diagnostico(self.g, self.m.fechas)
        self.assertEqual(round(d['wape_agente'], 3), 0.314)
        self.assertEqual(round(d['wape_dueno'], 3), 0.421)
        self.assertEqual(round(d['mejora'], 3), 0.254)
        self.assertEqual(d['calibracion'], (date(2024, 5, 1), date(2024, 5, 28)))
        self.assertEqual(d['evaluacion'], (date(2024, 5, 29), HOY))
        modelos = {t['tipo']: t['modelo'] for t in d['por_tipo']}
        for tipo in ('pareja', 'errática', 'intermitente', 'esporádica'):    # salida guardada de la celda 42
            self.assertEqual(modelos[tipo], 'Modelo global (boosting)')


class TestEntrada(unittest.TestCase):
    """T009: cada error de contracts/modulo.md, con filas reales."""

    @classmethod
    def setUpClass(cls):
        cls.tabla = tienda()

    def error(self, tabla, escenario='panaderia'):
        with self.assertRaises(ValueError) as cm:
            generico.validar(tabla, escenario)
        return str(cm.exception)

    def test_tabla_valida(self):
        generico.validar(self.tabla, 'panaderia')

    def test_falta_columna_obligatoria(self):
        for c in generico.OBLIGATORIAS:
            self.assertIn(c, self.error(self.tabla.drop(columns=c)))

    def test_valores_vacios(self):
        t = self.tabla.copy()
        t['cantidad'] = t['cantidad'].astype(object)
        t.loc[3, 'cantidad'] = None
        self.assertIn('vacíos', self.error(t))

    def test_fecha_que_no_se_lee(self):
        t = self.tabla.copy()
        t['fecha'] = t['fecha'].dt.strftime('%Y-%m-%d').astype(object)
        generico.validar(t, 'panaderia')                     # el texto AAAA-MM-DD se acepta
        t.loc[5, 'fecha'] = 'mañana'
        self.assertIn('fechas', self.error(t))

    def test_cantidad_negativa(self):
        t = self.tabla.copy()
        t.loc[0, 'cantidad'] = -1
        self.assertIn('negativas', self.error(t))

    def test_cantidad_no_numerica(self):
        t = self.tabla.copy()
        t['cantidad'] = t['cantidad'].astype(object)
        t.loc[0, 'cantidad'] = 'diez'
        self.assertIn('números', self.error(t))

    def test_filas_repetidas(self):
        t = pd.concat([self.tabla, self.tabla.iloc[[7]]], ignore_index=True)
        self.assertIn('repetidas', self.error(t))

    def test_escenario_desconocido(self):
        self.assertIn('Escenario', self.error(self.tabla, 'pasteleria'))


class TestSugerencia(unittest.TestCase):
    """T013: la sugerencia de mañana con la tabla de una tienda (solo obligatorias más categoría)."""

    @classmethod
    def setUpClass(cls):
        cls.tabla = tienda()
        cls.copia = cls.tabla.copy()
        cls.r = sin_avisos(generico.sugerir, cls.tabla, 'panaderia')

    def test_manana_franja_y_una_fila_por_producto(self):
        self.assertEqual(self.r.manana, date(2024, 6, 26))
        self.assertEqual(self.r.franja, 'motor')
        self.assertEqual(self.r.dias_historia, 90)
        self.assertEqual(self.r.semanas_faltantes, 0)
        self.assertEqual(len(self.r.filas), self.tabla['producto'].nunique())
        self.assertEqual(sorted(f['Producto'] for f in self.r.filas), sorted(self.tabla['producto'].unique()))

    def test_columnas_en_orden(self):
        for f in self.r.filas:
            self.assertEqual(list(f), ['Local'] + tabla_spec002.COLUMNAS)

    def test_origen_y_conteo(self):
        origenes = [f['Origen de la sugerencia'] for f in self.r.filas]
        self.assertTrue(set(origenes) <= set(generico.ORIGENES))
        self.assertEqual(self.r.conteo, {o: origenes.count(o) for o in generico.ORIGENES})

    def test_sin_stock_no_se_corrige_y_se_avisa(self):
        self.assertFalse(self.r.quiebres_corregidos)
        self.assertTrue(any('quiebres no se corrigieron' in a for a in self.r.avisos))

    def test_supuestos(self):
        self.assertTrue(self.r.supuestos[0].startswith('Escenario de costos: Panadería'))
        columnas = ('fecha', 'local', 'producto', 'categoria', 'cantidad', 'descuento', 'feriado', 'promo')
        con_plan = tienda(columnas)
        _, manana = empresa()
        manana = manana[manana['local'] == con_plan['local'].iat[0]]
        r = sin_avisos(generico.sugerir, con_plan, 'frutas', manana)
        self.assertTrue(any('lo entregó el negocio' in s for s in r.supuestos))
        r = sin_avisos(generico.sugerir, con_plan, 'frutas')
        self.assertTrue(any('lo trata como desconocido' in s for s in r.supuestos))

    def test_diagnostico(self):
        """T018."""
        d = self.r.diagnostico
        self.assertEqual(d['etiqueta'], 'medido')
        self.assertAlmostEqual(d['mejora'], 1 - d['wape_agente'] / d['wape_dueno'])
        self.assertEqual(d['evaluacion'][1], HOY)
        self.assertEqual(sum(t['series'] for t in d['por_tipo']), len(self.r.filas))

    def test_series(self):
        """T023: una serie por producto, cuatro arreglos de 57 y la venta de mañana vacía."""
        self.assertEqual(len(self.r.series), len(self.r.filas))
        for s in self.r.series:
            self.assertEqual([len(s[k]) for k in ('fechas', 'venta', 'agente', 'dueno')], [57] * 4)
            self.assertEqual((s['fechas'][0], s['fechas'][-1]), (date(2024, 5, 1), date(2024, 6, 26)))
            self.assertIsNone(s['venta'][-1])
            self.assertNotIn(None, s['venta'][:-1] + s['agente'] + s['dueno'])
        # el último punto del dueño es la venta de hace una semana
        s = self.r.series[0]
        self.assertEqual(s['dueno'][-1], s['venta'][-8])

    def test_no_cambia_la_tabla(self):
        pd.testing.assert_frame_equal(self.tabla, self.copia)

    def test_sin_columna_local(self):
        r = sin_avisos(generico.sugerir, self.tabla.drop(columns='local'), 'panaderia')
        self.assertEqual({f['Local'] for f in r.filas}, {generico.LOCAL_UNICO})
        self.assertEqual([{k: v for k, v in f.items() if k != 'Local'} for f in r.filas],
                         [{k: v for k, v in f.items() if k != 'Local'} for f in self.r.filas])

    def test_sin_fila_es_venta_cero(self):
        """RN-005: borrar las filas con venta 0 no cambia nada y se cuenta."""
        t = self.tabla
        claves = ['local', 'producto']
        self.assertTrue((t[t['cantidad'] > 0].groupby(claves).size() > 0).all())
        self.assertEqual(t[t['cantidad'] > 0].groupby(claves).ngroups, t.groupby(claves).ngroups,
                         'premisa: ninguna serie queda sin filas')
        con_venta = t[t['cantidad'] > 0]
        self.assertEqual((con_venta['fecha'].min(), con_venta['fecha'].max()), (t['fecha'].min(), t['fecha'].max()),
                         'premisa: el primer y el último día siguen en la tabla')
        primera = con_venta.sort_values('fecha').drop_duplicates(claves).set_index(claves)['categoria']
        self.assertTrue((t.groupby(claves)['categoria'].nunique() == 1).all() and len(primera) > 0,
                        'premisa: la categoría de la primera fila no cambia')
        r = sin_avisos(generico.sugerir, con_venta, 'panaderia')
        self.assertEqual(r.filas, self.r.filas)
        self.assertEqual(self.r.ceros_asumidos, 0)
        self.assertEqual(r.ceros_asumidos, len(t) - len(con_venta))
        self.assertGreater(r.ceros_asumidos, 0)
        self.assertTrue(any('sin fila = no se vendió' in s for s in r.supuestos))


class TestSinFuturo(unittest.TestCase):
    """T014 (SC-002, research D3): la columna de mañana no la lee ningún modelo, y no se toca la entrada."""

    @classmethod
    def setUpClass(cls):
        columnas = ('fecha', 'local', 'producto', 'categoria', 'cantidad', 'dia_completo', 'fraccion_con_stock',
                    'descuento', 'feriado', 'promo')
        _, manana = empresa()
        t = tienda(columnas)
        cls.m = generico.armar_matrices(t, manana[manana['local'] == t['local'].iat[0]])
        cls.antes = copy.deepcopy(cls.m)
        cls.g1 = sin_avisos(generico.correr_motor, cls.m)
        cls.g2 = sin_avisos(generico.correr_motor, cls.m)
        venta = cls.m.venta.copy()
        venta[:, cls.m.D] = np.random.default_rng(7).uniform(0, 500, len(venta))
        cls.g3 = sin_avisos(generico.correr_motor, dataclasses.replace(cls.m, venta=venta))

    def test_no_modifica_las_matrices(self):
        for campo in dataclasses.fields(self.m):
            a, b = getattr(self.m, campo.name), getattr(self.antes, campo.name)
            if isinstance(a, np.ndarray):
                np.testing.assert_array_equal(a, b, err_msg=campo.name)
            elif isinstance(a, pd.DataFrame):
                pd.testing.assert_frame_equal(a, b)
            elif isinstance(a, pd.Index):
                self.assertTrue(a.equals(b), campo.name)
            else:
                self.assertEqual(a, b, campo.name)

    def test_dos_corridas_iguales(self):
        np.testing.assert_array_equal(self.g1.corrida.F_final, self.g2.corrida.F_final)
        np.testing.assert_array_equal(self.g1.corrida.problema_descuento, self.g2.corrida.problema_descuento)

    def test_la_venta_de_manana_no_cambia_nada(self):
        a, b = self.g1.corrida, self.g3.corrida
        np.testing.assert_array_equal(a.F_final, b.F_final)
        np.testing.assert_array_equal(a.eleccion_final, b.eleccion_final)
        np.testing.assert_array_equal(a.encargo_final, b.encargo_final)
        for escenario in ('frutas', 'panaderia', 'panaderia-recupera'):
            np.testing.assert_array_equal(cliente_a.cantidades(a, escenario), cliente_a.cantidades(b, escenario))

    def test_ningun_pronostico_vacio(self):
        self.assertFalse(np.isnan(self.g1.corrida.F_final).any())


def ultimos(t: pd.DataFrame, dias: int) -> pd.DataFrame:
    """Los últimos `dias` días de la tabla, hasta hoy."""
    return t[t['fecha'] > pd.Timestamp(HOY) - pd.Timedelta(days=dias)].reset_index(drop=True)


class TestFranjas(unittest.TestCase):
    """T020 y T021: franjas de historia en sus bordes, con recortes reales de una tienda."""

    @classmethod
    def setUpClass(cls):
        cls.tabla = tienda()
        cls.r = {dias: sin_avisos(generico.sugerir, ultimos(cls.tabla, dias), 'panaderia')
                 for dias in (13, 14, 42, 89, 90)}

    def test_dias_de_cada_recorte(self):
        for dias, r in self.r.items():
            self.assertEqual(r.dias_historia, dias)
            self.assertEqual(r.manana, date(2024, 6, 26))

    def test_no_alcanza(self):
        r = self.r[13]
        self.assertEqual(r.franja, 'no alcanza')
        self.assertEqual(r.filas, [])
        self.assertIsNone(r.diagnostico)
        self.assertTrue(any('al menos 14' in a for a in r.avisos))

    def test_franja_del_dueno(self):
        for dias, faltan in ((14, 11), (42, 7), (89, 1)):
            r = self.r[dias]
            self.assertEqual(r.franja, 'metodo del dueno', dias)
            self.assertEqual(r.semanas_faltantes, faltan, dias)
            self.assertIsNone(r.diagnostico)
            self.assertEqual(r.conteo['método del dueño'], len(r.filas))
            self.assertEqual(len(r.filas), ultimos(self.tabla, dias)['producto'].nunique())
            for f in r.filas:
                self.assertEqual(list(f), ['Local'] + tabla_spec002.COLUMNAS)
                self.assertEqual(f['Origen de la sugerencia'], 'método del dueño')
                self.assertTrue(f['Explicación'].startswith(generico.TEXTO_POCA_HISTORIA))
                self.assertEqual(f['Cantidad sugerida (estimado)'], f['Lo que haría el dueño (medido)'])
                self.assertIsNone(f['Por encargo'])

    def test_lo_que_haria_el_dueno(self):
        """La sugerida de la franja del dueño es la venta de hace una semana (2024-06-19)."""
        t = ultimos(self.tabla, 42)
        hace_una_semana = t[t['fecha'] == pd.Timestamp(2024, 6, 19)].set_index('producto')['cantidad']
        for f in self.r[42].filas:
            esperado = hace_una_semana.get(f['Producto'], 0.0)
            primera = t.loc[(t['producto'] == f['Producto']) & (t['cantidad'] > 0), 'fecha'].min()
            if pd.isna(primera) or primera > pd.Timestamp(2024, 6, 19):
                self.assertIsNone(f['Lo que haría el dueño (medido)'])
            else:
                self.assertEqual(f['Lo que haría el dueño (medido)'], round(max(0.0, esperado), 1))

    def test_motor(self):
        r = self.r[90]
        self.assertEqual(r.franja, 'motor')
        self.assertEqual(r.semanas_faltantes, 0)
        self.assertIsNotNone(r.diagnostico)

    def test_producto_que_empieza_tarde(self):
        """T021: se borran los primeros 40 días del producto que más vende."""
        t = self.tabla
        producto = t.groupby('producto')['cantidad'].sum().idxmax()
        inicio = pd.Timestamp(HOY) - pd.Timedelta(days=89)
        recortada = t[~((t['producto'] == producto) & (t['fecha'] < inicio + pd.Timedelta(days=40)))]
        r = sin_avisos(generico.sugerir, recortada, 'panaderia')
        self.assertEqual(r.franja, 'motor')
        fila = next(f for f in r.filas if f['Producto'] == producto)
        self.assertIsNone(fila['Por encargo'], 'premisa: el producto no quedó «por encargo»')
        self.assertEqual(fila['Origen de la sugerencia'], 'historia insuficiente')
        self.assertTrue(fila['Explicación'].startswith(tabla_spec002.TEXTO_HISTORIA))


class TestAvisos(unittest.TestCase):
    """T013b (RF-015): las limitaciones de la tabla quedan en `avisos`."""

    def test_categoria_que_cambia(self):
        t = ultimos(tienda(), 42)
        producto = t['producto'].iat[0]
        filas_producto = t.index[t['producto'] == producto]
        original = t.loc[filas_producto[0], 'categoria']
        t.loc[filas_producto[-1], 'categoria'] = original + 1000        # no es la primera fila de su serie
        r = sin_avisos(generico.sugerir, t, 'panaderia')
        self.assertTrue(any('la categoría cambia' in a for a in r.avisos))
        fila = next(f for f in r.filas if f['Producto'] == producto)
        self.assertEqual(fila['Categoría'], original)

    def test_mas_de_255_categorias(self):
        tabla, manana = empresa()
        t = tabla[['fecha', 'local', 'producto', 'cantidad']].assign(categoria=tabla['producto'])
        self.assertGreater(t['categoria'].nunique(), generico.MAX_CATEGORIAS)
        m = generico.armar_matrices(t)
        self.assertIsNone(m.categoria_modelo)
        self.assertTrue(any('pronostica sin la categoría' in a for a in m.avisos))
        g = sin_avisos(generico.correr_motor, m)                      # el motor corre igual, sin categoría
        self.assertFalse(np.isnan(g.corrida.F_final).any())

    def test_dias_sin_dato_de_stock(self):
        t = tienda(('fecha', 'local', 'producto', 'categoria', 'cantidad', 'dia_completo', 'fraccion_con_stock'))
        t['dia_completo'] = t['dia_completo'].astype(object)
        t.loc[[3, 50, 400], 'dia_completo'] = None
        m = generico.armar_matrices(t)
        self.assertTrue(m.con_stock)
        self.assertTrue(any('3 filas sin dato de stock' in a for a in m.avisos))


class TestEjemplo(unittest.TestCase):
    """T028: los archivos que escribe `python preparar_ejemplo.py` (si faltan, la prueba falla)."""

    SALIDA = RAIZ / 'salida' / 'ejemplo'

    def leer(self, nombre):
        ruta = self.SALIDA / nombre
        if not ruta.exists():
            raise AssertionError(f'Falta {ruta}: corra primero `python preparar_ejemplo.py`.')
        return pd.read_csv(ruta, encoding='utf-8')

    def test_tienda_demo_termina_hoy(self):
        t = self.leer('tienda_demo.csv')
        self.assertEqual(list(t.columns), preparar_ejemplo.COLUMNAS_NEGOCIO)
        self.assertEqual(t['fecha'].max(), HOY.isoformat())
        self.assertEqual(t['local'].nunique(), 1)

    def test_cada_archivo_diario_trae_solo_su_dia(self):
        demo = self.leer('tienda_demo.csv')['local'].iat[0]
        for dia in preparar_ejemplo.DIAS_DEMO:
            t = self.leer(f'dia_{dia:%Y-%m-%d}.csv')
            self.assertEqual(list(t.columns), preparar_ejemplo.COLUMNAS_NEGOCIO)
            self.assertEqual(set(t['fecha']), {f'{dia:%Y-%m-%d}'})
            self.assertEqual(set(t['local']), {demo})

    def test_la_demo_es_la_mediana(self):
        mejora = self.leer('mejora_por_tienda.csv')
        self.assertEqual(len(mejora), 40)
        orden = mejora.sort_values('mejora', kind='stable').reset_index(drop=True)
        demo = self.leer('tienda_demo.csv')['local'].iat[0]
        self.assertEqual(orden.loc[preparar_ejemplo.POSICION_MEDIANA - 1, 'local'], demo)

    def test_la_empresa_se_lee_con_el_motor(self):
        t = self.leer('empresa_ejemplo.csv')
        self.assertEqual(t['fecha'].max(), HOY.isoformat())
        m = generico.armar_matrices(t, self.leer('empresa_ejemplo_manana.csv'))
        self.assertEqual((m.D, m.ceros_asumidos, m.con_stock), (90, 0, True))
        self.assertFalse(any('sin dato de stock' in a for a in m.avisos))


if __name__ == '__main__':
    unittest.main()
