"""Reglas comunes del contrato (contracts/api.md, «Reglas comunes»).

- Errores con la forma `{"error": "<codigo>", "mensaje": "..."}`.
- Validación: `400 {"error": "datos_invalidos", "campos": {...}}`.
- Sin sesión: `403 {"error": "sin_sesion"}`.
- Dato de otra empresa o inexistente: el mismo `404 {"error": "no_existe"}` (RF-047).
- Sin empresa: `409 {"error": "sin_empresa"}`.
"""
from django.core.exceptions import ObjectDoesNotExist
from django.http import Http404, JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import exceptions, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

MENSAJE_SIN_SESION = "Inicia sesión para seguir."
MENSAJE_NO_EXISTE = "No encontramos lo que buscas."
MENSAJE_SIN_EMPRESA = "Primero define tu empresa."
MENSAJE_CSRF = "La página quedó desactualizada. Recárgala e inténtalo de nuevo."


class ErrorApi(exceptions.APIException):
    """Un error del contrato: `{"error": codigo, "mensaje": mensaje, ...extra}`."""

    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, codigo, mensaje=None, status_code=None, **extra):
        self.codigo = codigo
        self.mensaje = mensaje
        self.extra = extra
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail=mensaje or codigo, code=codigo)

    def cuerpo(self):
        cuerpo = {"error": self.codigo}
        if self.mensaje:
            cuerpo["mensaje"] = self.mensaje
        cuerpo.update(self.extra)
        return cuerpo


class Conflicto(ErrorApi):
    """Un paso que todavía no corresponde: `409` (contrato, «Reglas comunes»)."""

    status_code = status.HTTP_409_CONFLICT


class NoExiste(ErrorApi):
    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self):
        super().__init__("no_existe", MENSAJE_NO_EXISTE)


def _campos(detalle):
    """Los errores de validación de DRF como `{"campo": ["mensaje", ...]}`."""
    if isinstance(detalle, dict):
        return {campo: _mensajes(valor) for campo, valor in detalle.items()}
    return {"general": _mensajes(detalle)}


def _mensajes(valor):
    if isinstance(valor, dict):
        return _campos(valor)
    if isinstance(valor, (list, tuple)):
        if any(isinstance(v, dict) for v in valor):
            return [_mensajes(v) for v in valor]
        return [str(v) for v in valor]
    return [str(valor)]


def manejar_excepcion(exc, context):
    """Manejador de excepciones de DRF con la forma del contrato."""
    if isinstance(exc, ErrorApi):
        return Response(exc.cuerpo(), status=exc.status_code)
    if isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        return Response(
            {"error": "sin_sesion", "mensaje": MENSAJE_SIN_SESION}, status=status.HTTP_403_FORBIDDEN
        )
    if isinstance(exc, exceptions.PermissionDenied) and str(exc.detail).startswith("CSRF Failed"):
        return Response({"error": "csrf", "mensaje": MENSAJE_CSRF}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, (Http404, exceptions.NotFound, ObjectDoesNotExist)):
        return Response(NoExiste().cuerpo(), status=status.HTTP_404_NOT_FOUND)
    if isinstance(exc, exceptions.ValidationError):
        return Response(
            {"error": "datos_invalidos", "campos": _campos(exc.detail)},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if isinstance(exc, exceptions.ParseError):
        return Response(
            {"error": "datos_invalidos", "campos": {"general": ["El cuerpo de la petición no se pudo leer."]}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if isinstance(exc, exceptions.APIException):
        return Response(
            {"error": exc.default_code, "mensaje": str(exc.detail)},
            status=exc.status_code,
        )
    return None


def empresa_de(request):
    """La empresa de la sesión, o `409 sin_empresa` si la cuenta todavía no la define."""
    try:
        return request.user.empresa
    except ObjectDoesNotExist:
        raise Conflicto("sin_empresa", MENSAJE_SIN_EMPRESA) from None


def buscar(modelo, empresa, id, campo_empresa="empresa", consulta=None):
    """Busca un objeto por `id` solo dentro de la empresa (RF-047).

    Un `id` de otra empresa da el mismo `404 no_existe` que uno que no existe.
    `campo_empresa` es el camino a la empresa, por ejemplo `produccion__empresa`.
    """
    try:
        id = int(id)
    except (TypeError, ValueError):
        raise NoExiste() from None
    base = consulta if consulta is not None else modelo.objects.all()
    objeto = base.filter(**{campo_empresa: empresa, "pk": id}).first()
    if objeto is None:
        raise NoExiste()
    return objeto


def cifra(valor, etiqueta):
    """Una cifra publicada con su etiqueta (RN-011, principio VI)."""
    return {"valor": valor, "etiqueta": etiqueta}


class SesionConCsrf(SessionAuthentication):
    """Exige CSRF también sin sesión, para registrarse e iniciar sesión.

    `SessionAuthentication` de DRF solo revisa CSRF si ya hay sesión; sin esto, otra página podría
    hacer que el navegador inicie sesión con una cuenta ajena (contrato, «Reglas comunes»).
    """

    def authenticate(self, request):
        self.enforce_csrf(request)  # las lecturas (GET) pasan sin token
        usuario = getattr(request._request, "user", None)
        if usuario is None or not usuario.is_active:
            return None
        return (usuario, None)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfVista(APIView):
    """`GET /api/csrf`: deja la cookie `csrftoken` para la cabecera `X-CSRFToken` (D3)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({})


def no_existe_404(request, exception=None):
    """Una ruta que no existe responde con la forma del contrato."""
    return JsonResponse(NoExiste().cuerpo(), status=404)


def error_500(request):
    return JsonResponse(
        {"error": "error_interno", "mensaje": "Algo falló de nuestro lado. Inténtalo de nuevo."},
        status=500,
    )
