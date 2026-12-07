"""Empresa y locales (RF-004, RF-005, RN-004, RN-006)."""
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower, Trim

from produccion.nucleo import CLAVES_ESCENARIO


class Rubro(models.TextChoices):
    PANADERIA_PASTELERIA = "panaderia_pasteleria", "Panadería y pastelería"
    FRUTAS_VERDURAS = "frutas_verduras", "Frutas y verduras"
    COMIDA_PREPARADA = "comida_preparada", "Comida preparada"
    CARNICERIA = "carniceria", "Carnicería"
    FLORES = "flores", "Flores"


class Modo(models.TextChoices):
    PRODUCE = "produce", "Produce"
    COMPRA = "compra", "Compra"
    AMBAS = "ambas", "Ambas"


# RN-004: el escenario de costos sale del rubro. Ninguno se midió por rubro (supuesto).
ESCENARIO_POR_RUBRO = {
    Rubro.PANADERIA_PASTELERIA: "panaderia",
    Rubro.COMIDA_PREPARADA: "panaderia",
    Rubro.FRUTAS_VERDURAS: "frutas",
    Rubro.CARNICERIA: "frutas",
    Rubro.FLORES: "frutas",
}


class Empresa(models.Model):
    usuario = models.OneToOneField(
        "cuentas.Usuario", on_delete=models.CASCADE, related_name="empresa"
    )
    nombre = models.CharField(max_length=120)
    rubro = models.CharField(max_length=30, choices=Rubro.choices)
    modo = models.CharField(max_length=10, choices=Modo.choices)
    # Se fija al aprobar el archivo de historia (RN-003, D12); vacío hasta entonces.
    vende_en_unidades = models.BooleanField(null=True, blank=True)

    @property
    def escenario(self) -> str:
        """La clave del escenario del motor: `panaderia` o `frutas` (RN-004)."""
        return ESCENARIO_POR_RUBRO[self.rubro]

    @property
    def escenario_texto(self) -> str:
        """El nombre del escenario como lo da el motor, por ejemplo «Panadería: margen 60 %…»."""
        return CLAVES_ESCENARIO[self.escenario]

    def __str__(self):
        return self.nombre


def normalizar_nombre_local(nombre: str) -> str:
    """Para comparar locales: sin distinguir mayúsculas ni espacios al borde (RN-006)."""
    return (nombre or "").strip().lower()


class Local(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="locales")
    nombre = models.CharField(max_length=80)
    # Días de atención: 0 = lunes … 6 = domingo; al menos uno.
    dias = models.JSONField(default=list)
    abre = models.TimeField()
    cierra = models.TimeField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("nombre")), "empresa", name="local_unico_en_empresa"
            ),
            models.CheckConstraint(condition=Q(abre__lt=F("cierra")), name="local_abre_antes"),
        ]

    def clean(self):
        dias = self.dias
        if (
            not isinstance(dias, list)
            or not dias
            or any(not isinstance(d, int) or isinstance(d, bool) or not 0 <= d <= 6 for d in dias)
            or len(set(dias)) != len(dias)
        ):
            raise ValidationError({"dias": "Elige al menos un día de atención."})
        if self.abre and self.cierra and self.abre >= self.cierra:
            raise ValidationError({"cierra": "La hora de cierre tiene que ser después de la de apertura."})

    def __str__(self):
        return self.nombre
