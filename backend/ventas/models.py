"""Archivos de ventas, líneas con problemas, productos e historia de ventas (data-model).

Las cantidades son `FloatField`, como en el motor: se guardan con todos sus decimales (RF-011).
"""
import uuid
from pathlib import PurePath

from django.db import models
from django.utils import timezone


def ruta_original(instancia, nombre):
    """Nombre aleatorio: el nombre del archivo no se guarda (RF-048, D8)."""
    extension = PurePath(nombre).suffix.lower()
    return f"originales/{uuid.uuid4().hex}{extension}"


class ArchivoVentas(models.Model):
    class Tipo(models.TextChoices):
        HISTORIA = "historia", "Historia"
        CIERRE = "cierre", "Cierre"

    class Estado(models.TextChoices):
        SUBIDO = "subido", "Subido"
        REVISADO = "revisado", "Revisado"
        REEMPLAZADO = "reemplazado", "Reemplazado"

    class Veredicto(models.TextChoices):
        APROBADO = "aprobado", "Aprobado"
        CON_OBSERVACIONES = "aprobado_con_observaciones", "Aprobado con observaciones"
        RECHAZADO = "rechazado", "Rechazado"

    empresa = models.ForeignKey("empresas.Empresa", on_delete=models.CASCADE, related_name="archivos")
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    extension = models.CharField(max_length=10)
    subido = models.DateTimeField(default=timezone.now)
    original = models.FileField(upload_to=ruta_original, blank=True)
    # Los encabezados del archivo mientras está el original; después, solo los asignados (RF-048).
    columnas = models.JSONField(default=list)
    # {fecha, producto, cantidad, local, categoria} → nombre de columna o null.
    asignacion = models.JSONField(default=dict)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.SUBIDO)
    veredicto = models.CharField(max_length=30, choices=Veredicto.choices, blank=True)
    # Resumen, motivos, observaciones y problemas con su conteo y un ejemplo (RF-013 a RF-015).
    revision = models.JSONField(null=True, blank=True)
    # Quién propuso la asignación: la IA o las reglas; vacío en los archivos de antes (spec 005, D7).
    origen_propuesta = models.CharField(max_length=6, blank=True)
    # Columnas que parecen datos de personas: no se mandaron ni se propusieron (RF-007).
    columnas_excluidas = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-subido", "-id"]

    @property
    def aprobado(self) -> bool:
        return self.veredicto in (self.Veredicto.APROBADO, self.Veredicto.CON_OBSERVACIONES)

    def borrar_original(self):
        """Borra el archivo del disco y deja el campo vacío (RF-048)."""
        if self.original:
            self.original.delete(save=False)
            self.original = ""


class LineaProblema(models.Model):
    class Problema(models.TextChoices):
        FECHA_ILEGIBLE = "fecha_ilegible", "Fecha que no se lee"
        FECHA_FUTURA = "fecha_futura", "Fecha futura"
        PRODUCTO_VACIO = "producto_vacio", "Producto vacío"
        LOCAL_VACIO = "local_vacio", "Local vacío"
        CANTIDAD_NO_NUMERO = "cantidad_no_numero", "Cantidad que no es un número"
        CANTIDAD_NEGATIVA = "cantidad_negativa", "Cantidad negativa"
        LOCAL_NO_COINCIDE = "local_no_coincide", "Local que no coincide"
        REPETIDA = "repetida", "Línea repetida"
        OTRA_FECHA = "otra_fecha", "Línea de otra fecha"

    archivo = models.ForeignKey(ArchivoVentas, on_delete=models.CASCADE, related_name="lineas")
    # Número de fila en el archivo: 2 = primera línea de datos, como en una planilla.
    fila = models.PositiveIntegerField()
    problema = models.CharField(max_length=20, choices=Problema.choices)
    # Solo las columnas asignadas, tal como venían (RF-048).
    valores = models.JSONField(default=dict)
    producto = models.CharField(max_length=200, blank=True)
    fecha = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["archivo", "fila"]


class Producto(models.Model):
    class Duracion(models.TextChoices):
        UN_DIA = "un_dia", "Un día"
        VARIOS_DIAS = "varios_dias", "Varios días"

    empresa = models.ForeignKey("empresas.Empresa", on_delete=models.CASCADE, related_name="productos")
    nombre = models.CharField(max_length=200)
    categoria = models.CharField(max_length=200, blank=True)
    duracion = models.CharField(max_length=12, choices=Duracion.choices, default=Duracion.UN_DIA)
    # De dónde salió la duración: la IA, la regla de «1 día» o la persona que la cambió (spec 005,
    # RF-012).
    duracion_origen = models.CharField(max_length=7, default="regla")
    # Falso = propuesta (RF-018).
    confirmado = models.BooleanField(default=False)
    # Falso = «ya no se vende».
    se_vende = models.BooleanField(default=True)
    # Primera fecha con venta mayor que 0, para la venta media (RF-017).
    primera_fecha = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(fields=["empresa", "nombre"], name="producto_unico_en_empresa"),
        ]

    @property
    def entra_al_motor(self) -> bool:
        """RF-019: de un día, confirmado y que se sigue vendiendo."""
        return self.duracion == self.Duracion.UN_DIA and self.confirmado and self.se_vende

    def __str__(self):
        return self.nombre


class Venta(models.Model):
    class Origen(models.TextChoices):
        ARCHIVO = "archivo", "Archivo"
        CIERRE = "cierre", "Cierre"
        CERO_CIERRE = "cero_cierre", "Sin líneas el día que se cerró (supuesto)"
        NO_ABRIO = "no_abrio", "El local no abrió"

    empresa = models.ForeignKey("empresas.Empresa", on_delete=models.CASCADE, related_name="ventas")
    local = models.ForeignKey("empresas.Local", on_delete=models.CASCADE, related_name="ventas")
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name="ventas")
    fecha = models.DateField()
    # Mayor o igual a 0, ya sumada por día (RF-012).
    cantidad = models.FloatField()
    origen = models.CharField(max_length=12, choices=Origen.choices, default=Origen.ARCHIVO)
    # La persona cambió lo vendido al cerrar (RF-037).
    corregida = models.BooleanField(default=False)

    class Meta:
        ordering = ["fecha", "local", "producto"]
        constraints = [
            models.UniqueConstraint(fields=["local", "producto", "fecha"], name="venta_unica_por_dia"),
            models.CheckConstraint(condition=models.Q(cantidad__gte=0), name="venta_no_negativa"),
        ]
        indexes = [models.Index(fields=["empresa", "fecha"])]
