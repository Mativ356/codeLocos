"""Registro, sesión y cuenta (contracts/api.md, «Cuenta»)."""
from django.contrib.auth import SESSION_KEY, authenticate, login, logout
from django.contrib.sessions.models import Session
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from cuentas.models import Usuario
from cuentas.serializers import BorrarSerializer, RegistroSerializer, SesionSerializer, datos_usuario
from justo.api import Conflicto, ErrorApi, SesionConCsrf

MENSAJE_CORREO_EXISTE = "Ya hay una cuenta con este correo."
MENSAJE_CREDENCIALES = "El correo o la contraseña no coinciden."
MENSAJE_CONTRASENA = "La contraseña no coincide: no se borró nada."


def siguiente_paso(usuario) -> str:
    """Después de entrar: definir la empresa o ir al panel (RF-003)."""
    try:
        usuario.empresa
    except ObjectDoesNotExist:
        return "empresa"
    return "panel"


class RegistroVista(APIView):
    """`POST /api/cuenta/registro` (RF-001, RF-002)."""

    authentication_classes = [SesionConCsrf]
    permission_classes = [AllowAny]

    def post(self, request):
        entrada = RegistroSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        if Usuario.objects.filter(correo=datos["correo"]).exists():
            raise Conflicto("correo_existe", MENSAJE_CORREO_EXISTE, siguiente="iniciar_sesion")
        try:
            with transaction.atomic():
                usuario = Usuario.objects.create_user(datos["correo"], datos["nombre"], datos["contrasena"])
        except IntegrityError:
            # Dos registros simultáneos con el mismo correo: el segundo choca con la base.
            raise Conflicto("correo_existe", MENSAJE_CORREO_EXISTE, siguiente="iniciar_sesion") from None
        login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
        return Response(
            {"usuario": datos_usuario(usuario), "siguiente": "empresa"}, status=status.HTTP_201_CREATED
        )


class SesionVista(APIView):
    """`POST /api/cuenta/sesion` inicia sesión; `DELETE` la cierra (RF-003)."""

    authentication_classes = [SesionConCsrf]

    def get_permissions(self):
        if self.request.method == "POST":
            return [AllowAny()]
        return super().get_permissions()

    def post(self, request):
        entrada = SesionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        usuario = authenticate(
            request,
            username=entrada.validated_data["correo"],
            password=entrada.validated_data["contrasena"],
        )
        if usuario is None:
            raise ErrorApi("credenciales", MENSAJE_CREDENCIALES)
        login(request, usuario)
        return Response({"usuario": datos_usuario(usuario), "siguiente": siguiente_paso(usuario)})

    def delete(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CuentaVista(APIView):
    """`GET /api/cuenta`."""

    def get(self, request):
        return Response(datos_usuario(request.user))


def borrar_sesiones(usuario):
    """Las sesiones abiertas en otros dispositivos guardan el `id` de la cuenta: se borran también.
    Las sesiones van en la base y se leen una por una, que basta para el tamaño de esta app."""
    for sesion in Session.objects.all():
        if sesion.get_decoded().get(SESSION_KEY) == str(usuario.pk):
            sesion.delete()


class BorrarCuentaVista(APIView):
    """`POST /api/cuenta/borrar` (RF-046): con la contraseña, borra la cuenta, la empresa y todo
    lo suyo en cascada, y cierra la sesión.

    - Los originales que queden en disco se borran con la señal de `ventas.signals`.
    - Una corrida en curso no guarda nada: al terminar ya no existe (`jornadas.motor.correr`).
    """

    def post(self, request):
        entrada = BorrarSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        usuario = request.user
        if not usuario.check_password(entrada.validated_data["contrasena"]):
            raise ErrorApi("credenciales", MENSAJE_CONTRASENA)
        with transaction.atomic():
            borrar_sesiones(usuario)
            usuario.delete()
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
