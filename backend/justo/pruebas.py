"""Utilidades para las pruebas del backend (D16).

Las pruebas usan los datos reales de la demo (`salida/ejemplo/`). Si faltan, fallan con el mensaje
de cómo generarlos: no se saltan en silencio.
"""
import csv
import functools
import io
import shutil
import tempfile
from datetime import time
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from cuentas.models import Usuario
from empresas.models import Empresa, Local

EJEMPLO = Path(settings.RAIZ_REPO) / "salida" / "ejemplo"


def archivo_demo(nombre: str) -> bytes:
    ruta = EJEMPLO / nombre
    if not ruta.exists():
        raise AssertionError(
            f"Falta {ruta}. Genérala desde la raíz del repositorio con `python preparar_ejemplo.py` "
            "(necesita train.parquet y eval.parquet; ver «Datos» en el README)."
        )
    return ruta.read_bytes()


def crear_cuenta(correo="catalina@ejemplo.cl", locales=("768",), rubro="panaderia_pasteleria"):
    """Una cuenta con su empresa y sus locales; devuelve (usuario, empresa, cliente con sesión)."""
    usuario = Usuario.objects.create_user(correo, "Catalina", "pan-amasado-2024")
    empresa = Empresa.objects.create(usuario=usuario, nombre="La Espiga", rubro=rubro, modo="produce")
    for nombre in locales:
        Local.objects.create(
            empresa=empresa, nombre=nombre, dias=[0, 1, 2, 3, 4, 5, 6], abre=time(7), cierra=time(20)
        )
    cliente = APIClient()
    cliente.force_authenticate(usuario)
    return usuario, empresa, cliente


@functools.lru_cache(maxsize=None)
def motor_demo():
    """`(tabla, resultado)`: `generico.sugerir` sobre `tienda_demo.csv` leído directo como texto,
    con el escenario de panadería. Tarda unos 18 segundos, así que se calcula una sola vez por
    corrida de pruebas; quien lo usa no lo modifica."""
    import pandas as pd

    from produccion import generico

    archivo_demo("tienda_demo.csv")  # si falta, falla con el mensaje de cómo generarla
    tabla = pd.read_csv(EJEMPLO / "tienda_demo.csv", dtype=str)
    return tabla, generico.sugerir(tabla, "panaderia")


def csv_ventas(filas, columnas=("fecha", "local", "producto", "categoria", "cantidad")) -> bytes:
    """Un CSV con «,» y punto decimal, como el de la demo."""
    salida = io.StringIO(newline="")
    escritor = csv.writer(salida)
    escritor.writerow(columnas)
    escritor.writerows(filas)
    return salida.getvalue().encode("utf-8")


def subir_historia(cliente, contenido: bytes, nombre="ventas.csv", asignacion=None):
    """Sube un archivo de historia y lo revisa con la asignación propuesta (o la dada).

    Devuelve la respuesta de la revisión.
    """
    subida = cliente.post(
        "/api/ventas/archivos", {"archivo": SimpleUploadedFile(nombre, contenido)}, format="multipart"
    )
    assert subida.status_code == 201, subida.content
    datos = subida.json()
    return cliente.post(
        f"/api/ventas/archivos/{datos['id']}/revision",
        {"asignacion": asignacion or datos["columnas_propuestas"]},
        format="json",
    )


def confirmar_y_aprender(prueba, cliente):
    """`POST /api/productos/confirmar` con el motor en el mismo hilo y `on_commit` ejecutado
    (D10). Devuelve la respuesta."""
    with override_settings(JUSTO_MOTOR_EN_HILO=False), prueba.captureOnCommitCallbacks(execute=True):
        return cliente.post("/api/productos/confirmar", format="json")


class ConMediaTemporal:
    """Mezcla para `TestCase`: `MEDIA_ROOT` en una carpeta temporal que se borra al final."""

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.mkdtemp(prefix="justo-media-")
        cls._override_media = override_settings(MEDIA_ROOT=cls._media)
        cls._override_media.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._override_media.disable()
        shutil.rmtree(cls._media, ignore_errors=True)

    def archivos_en_media(self):
        return [p for p in Path(self._media).rglob("*") if p.is_file()]
