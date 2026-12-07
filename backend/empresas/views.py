"""Opciones, empresa con sus locales y panel (contracts/api.md, «Empresa» y «Panel»)."""
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from empresas.models import Empresa, Local, Modo, Rubro, normalizar_nombre_local
from empresas.panel import armar_panel
from empresas.serializers import EmpresaSerializer, datos_empresa
from jornadas.models import MotivoCambio, MotivoDiaRaro
from justo.api import Conflicto, empresa_de
from ventas.historia import archivo_aprobado, descartar_historia, hay_productos_confirmados

MENSAJE_BLOQUEADA = (
    "Ya confirmaste tus productos: la empresa y sus locales no se pueden cambiar desde aquí."
)


def lista(opciones):
    return [{"codigo": codigo, "nombre": nombre} for codigo, nombre in opciones.choices]


class OpcionesVista(APIView):
    """`GET /api/opciones`: las listas cerradas que muestra el frontend."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "rubros": lista(Rubro),
                "modos": lista(Modo),
                "motivos_cambio": lista(MotivoCambio),
                "motivos_dia_raro": lista(MotivoDiaRaro),
            }
        )


class EmpresaVista(APIView):
    """`GET /api/empresa` y `PUT /api/empresa` (RF-004, RF-005)."""

    def get(self, request):
        empresa = empresa_de(request)
        return Response(datos_empresa(empresa, editable=not hay_productos_confirmados(empresa)))

    def put(self, request):
        entrada = EmpresaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        with transaction.atomic():
            try:
                empresa = Empresa.objects.select_for_update().get(usuario=request.user)
            except ObjectDoesNotExist:
                empresa = None
            if empresa is not None and hay_productos_confirmados(empresa):
                raise Conflicto("empresa_bloqueada", MENSAJE_BLOQUEADA)
            if empresa is None:
                empresa = Empresa(usuario=request.user)
            empresa.nombre = datos["nombre"]
            empresa.rubro = datos["rubro"]
            empresa.modo = datos["modo"]
            empresa.save()
            cambiaron = guardar_locales(empresa, datos["locales"])
            # Con un archivo aprobado, se descarta con sus ventas (RF-005). Un archivo todavía sin
            # revisar no se toca: su revisión usará los locales nuevos.
            archivo_descartado = False
            if cambiaron and archivo_aprobado(empresa) is not None:
                archivo_descartado = descartar_historia(empresa)
        cuerpo = datos_empresa(empresa, editable=True)
        cuerpo["archivo_descartado"] = archivo_descartado
        return Response(cuerpo)


def guardar_locales(empresa, locales) -> bool:
    """Actualiza los locales con `id`, crea los sin `id` y borra los que no vienen.

    Devuelve si cambió el conjunto de locales (nombres), que es lo que afecta al archivo de
    ventas (RF-005). Cambiar solo días u horas no lo afecta.
    """
    existentes = {local.id: local for local in empresa.locales.all()}
    antes = {normalizar_nombre_local(local.nombre) for local in existentes.values()}

    errores = [{} for _ in locales]
    for i, local in enumerate(locales):
        if local.get("id") is not None and local["id"] not in existentes:
            errores[i] = {"id": ["Este local no existe."]}
    if any(errores):
        raise serializers.ValidationError({"locales": errores})

    ids_que_vienen = {local["id"] for local in locales if local.get("id") is not None}
    Local.objects.filter(empresa=empresa).exclude(id__in=ids_que_vienen).delete()

    # Primero un nombre provisorio, para que intercambiar dos nombres no choque con la base.
    for id_local in ids_que_vienen:
        Local.objects.filter(id=id_local).update(nombre=f"__cambiando_{id_local}")
    for local in locales:
        campos = {k: local[k] for k in ("nombre", "dias", "abre", "cierra")}
        if local.get("id") is not None:
            Local.objects.filter(id=local["id"]).update(**campos)
        else:
            Local.objects.create(empresa=empresa, **campos)

    despues = {normalizar_nombre_local(local["nombre"]) for local in locales}
    return bool(existentes) and antes != despues


class PanelVista(APIView):
    """`GET /api/panel` (RF-006, RF-007)."""

    def get(self, request):
        return Response(armar_panel(empresa_de(request)))
