"""Utilidades para las pruebas del backend (D16).

Las pruebas usan los datos reales de la demo (`salida/ejemplo/`). Si faltan, fallan con el mensaje
de cómo generarlos: no se saltan en silencio.
"""
import shutil
import tempfile
from datetime import time
from pathlib import Path

from django.conf import settings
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
