"""Corridas del motor, producción del día, aprobación y cierre (data-model, D10, D14).

Las FK a otras apps van como texto para no depender del orden de las migraciones.
"""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class MotivoCambio(models.TextChoices):
    """RF-028: sin texto libre (principio VIII)."""
    PEDIDO_GRANDE = "pedido_grande", "Pedido grande"
    EVENTO = "evento", "Evento"
    CLIMA = "clima", "Clima"
    OTRO = "otro", "Otro"


class MotivoDiaRaro(models.TextChoices):
    """RF-038."""
    EVENTO_CERCA = "evento_cerca", "Evento cerca"
    CLIMA_EXTREMO = "clima_extremo", "Clima extremo"
    CERRE_ANTES = "cerre_antes", "Cerré antes"
    OTRO = "otro", "Otro"


class TipoFila(models.TextChoices):
    UN_DIA = "un_dia", "Un día"
    VARIOS_DIAS = "varios_dias", "Varios días"


class Corrida(models.Model):
    class Estado(models.TextChoices):
        EN_COLA = "en_cola", "En cola"
        APRENDIENDO = "aprendiendo", "Aprendiendo"
        LISTO = "listo", "Listo"
        FALLO = "fallo", "Falló"

    class Motivo(models.TextChoices):
        PRODUCTOS_CONFIRMADOS = "productos_confirmados", "Productos confirmados"
        CIERRE = "cierre", "Cierre del día"
        REINTENTO = "reintento", "Reintento"

    ACTIVAS = (Estado.EN_COLA, Estado.APRENDIENDO)

    empresa = models.ForeignKey("empresas.Empresa", on_delete=models.CASCADE, related_name="corridas")
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.EN_COLA)
    # Identificador del proceso del servidor que la lanzó; si no es el actual, quedó a medias (D10).
    proceso = models.CharField(max_length=64)
    motivo = models.CharField(max_length=24, choices=Motivo.choices)
    creada = models.DateTimeField(default=timezone.now)
    iniciada = models.DateTimeField(null=True, blank=True)
    terminada = models.DateTimeField(null=True, blank=True)
    # Mensaje para la persona; el detalle técnico va al log.
    error = models.TextField(blank=True)
    resultado = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-creada", "-id"]
        constraints = [
            # Una sola corrida activa por empresa, garantizada por la base (RF-021, D10).
            models.UniqueConstraint(
                fields=["empresa"],
                condition=Q(estado__in=["en_cola", "aprendiendo"]),
                name="una_corrida_activa_por_empresa",
            ),
        ]

    @property
    def activa(self) -> bool:
        return self.estado in self.ACTIVAS


class Produccion(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        APROBADA = "aprobada", "Aprobada"
        CERRADA = "cerrada", "Cerrada"

    empresa = models.ForeignKey("empresas.Empresa", on_delete=models.CASCADE, related_name="producciones")
    # La fecha sugerida por la corrida (RN-001).
    fecha = models.DateField()
    # La última corrida que la calculó.
    corrida = models.ForeignKey(Corrida, on_delete=models.SET_NULL, null=True, related_name="producciones")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)

    class Meta:
        ordering = ["-fecha"]
        constraints = [
            models.UniqueConstraint(fields=["empresa", "fecha"], name="produccion_unica_por_dia"),
        ]


class FilaProduccion(models.Model):
    produccion = models.ForeignKey(Produccion, on_delete=models.CASCADE, related_name="filas")
    local = models.ForeignKey("empresas.Local", on_delete=models.CASCADE, related_name="+")
    producto = models.ForeignKey("ventas.Producto", on_delete=models.CASCADE, related_name="+")
    tipo = models.CharField(max_length=12, choices=TipoFila.choices)
    # Las 9 columnas de la spec 002 tal como las da el motor; vacío en `varios_dias` (D14).
    columnas = models.JSONField(null=True, blank=True)
    # El orden de la spec 002 dentro del local (RF-024).
    orden = models.PositiveIntegerField(default=0)
    sugerida = models.FloatField(null=True, blank=True)
    propuesta = models.FloatField(null=True, blank=True)
    aprobada = models.FloatField(null=True, blank=True)
    motivo = models.CharField(max_length=16, choices=MotivoCambio.choices, blank=True)
    aprobada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    aprobada_en = models.DateTimeField(null=True, blank=True)
    vendido_semana_pasada = models.FloatField(null=True, blank=True)
    lineas_descartadas = models.PositiveIntegerField(default=0)
    dias_descartados = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["local_id", "orden", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["produccion", "local", "producto"], name="fila_produccion_unica"
            ),
        ]


class Cierre(models.Model):
    produccion = models.OneToOneField(Produccion, on_delete=models.CASCADE, related_name="cierre")
    # Vacío si «el local no abrió».
    archivo = models.ForeignKey(
        "ventas.ArchivoVentas", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    no_abrio = models.BooleanField(default=False)
    # Vacío si no abrió.
    produjo_lo_aprobado = models.BooleanField(null=True, blank=True)
    dia_raro = models.CharField(max_length=16, choices=MotivoDiaRaro.choices, blank=True)
    guardado = models.DateTimeField(default=timezone.now)


class FilaCierre(models.Model):
    class VendidoOrigen(models.TextChoices):
        ARCHIVO = "archivo", "Archivo"
        SIN_LINEAS = "sin_lineas", "Sin líneas (supuesto)"
        CORREGIDO = "corregido", "Corregido"

    class Estado(models.TextChoices):
        REVISAR_DATOS = "revisar_datos", "Revisar datos"
        NO_SE_PRODUJO = "no_se_produjo", "No se produjo"
        SE_AGOTO = "se_agoto", "Se agotó"
        QUEDO_BIEN = "quedo_bien", "Quedó bien"
        SOBRO = "sobro", "Sobró"
        NO_ABRIO = "no_abrio", "El local no abrió"

    class Acerto(models.TextChoices):
        SUGERENCIA = "sugerencia", "La sugerencia"
        CAMBIO = "cambio", "El cambio"
        LAS_DOS_IGUAL = "las_dos_igual", "Las dos igual"
        NO_SE_SABE = "no_se_sabe", "No se sabe"

    cierre = models.ForeignKey(Cierre, on_delete=models.CASCADE, related_name="filas")
    local = models.ForeignKey("empresas.Local", on_delete=models.CASCADE, related_name="+")
    producto = models.ForeignKey("ventas.Producto", on_delete=models.CASCADE, related_name="+")
    # De un día o de varios días; el contrato lo devuelve en deducir y resultados.
    tipo = models.CharField(max_length=12, choices=TipoFila.choices, default=TipoFila.UN_DIA)
    # La propuesta para aprobar (RF-043).
    sugerida = models.FloatField(null=True, blank=True)
    # Vacío en `varios_dias`.
    aprobada = models.FloatField(null=True, blank=True)
    # Vacío si es de varios días y no se escribió (RF-035).
    producido = models.FloatField(null=True, blank=True)
    vendido = models.FloatField()
    vendido_origen = models.CharField(max_length=12, choices=VendidoOrigen.choices)
    producido_corregido = models.BooleanField(default=False)
    sobro = models.FloatField(null=True, blank=True)
    # Vacío si no se sabe lo producido (varios días sin escribirlo, o un producto nuevo): sin eso
    # RN-009 no da estado, y no se inventa.
    estado = models.CharField(max_length=16, choices=Estado.choices, blank=True)
    acerto = models.CharField(max_length=16, choices=Acerto.choices, blank=True)

    class Meta:
        ordering = ["local_id", "id"]
