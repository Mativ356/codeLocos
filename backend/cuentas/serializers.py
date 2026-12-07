"""Entradas de la cuenta (RF-001 a RF-003)."""
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as ErrorDjango
from rest_framework import serializers

from cuentas.models import Usuario, normalizar_correo


class RegistroSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=120, trim_whitespace=True)
    correo = serializers.EmailField(max_length=254)
    contrasena = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_correo(self, valor):
        return normalizar_correo(valor)

    def validate(self, datos):
        candidato = Usuario(correo=datos["correo"], nombre=datos["nombre"])
        try:
            validate_password(datos["contrasena"], user=candidato)
        except ErrorDjango as error:
            raise serializers.ValidationError({"contrasena": list(error.messages)}) from None
        return datos


class SesionSerializer(serializers.Serializer):
    correo = serializers.CharField(max_length=254)
    contrasena = serializers.CharField(trim_whitespace=False)


class BorrarSerializer(serializers.Serializer):
    contrasena = serializers.CharField(trim_whitespace=False)


def datos_usuario(usuario):
    return {"nombre": usuario.nombre, "correo": usuario.correo}
