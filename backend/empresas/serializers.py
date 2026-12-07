"""Entradas y salidas de la empresa (RF-004, RF-005, RF-023)."""
from rest_framework import serializers

from empresas.models import Modo, Rubro, normalizar_nombre_local

FORMATO_HORA = "%H:%M"


class LocalSerializer(serializers.Serializer):
    id = serializers.IntegerField(required=False, allow_null=True)
    nombre = serializers.CharField(max_length=80, trim_whitespace=True)
    dias = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6),
        allow_empty=False,
        error_messages={"empty": "Elige al menos un día de atención."},
    )
    abre = serializers.TimeField(format=FORMATO_HORA, input_formats=[FORMATO_HORA])
    cierra = serializers.TimeField(format=FORMATO_HORA, input_formats=[FORMATO_HORA])

    def validate_dias(self, dias):
        if len(set(dias)) != len(dias):
            raise serializers.ValidationError("Un día está repetido.")
        return sorted(dias)

    def validate(self, datos):
        if datos["abre"] >= datos["cierra"]:
            raise serializers.ValidationError(
                {"cierra": ["La hora de cierre tiene que ser después de la de apertura."]}
            )
        return datos


class EmpresaSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=120, trim_whitespace=True)
    rubro = serializers.ChoiceField(choices=Rubro.choices)
    modo = serializers.ChoiceField(choices=Modo.choices)
    locales = LocalSerializer(many=True, allow_empty=False)

    def validate_locales(self, locales):
        if not locales:
            raise serializers.ValidationError("La empresa necesita al menos un local.")
        vistos = {}
        errores = [{} for _ in locales]
        hay_error = False
        for i, local in enumerate(locales):
            clave = normalizar_nombre_local(local["nombre"])
            if clave in vistos:
                errores[i] = {"nombre": ["Ya hay un local con este nombre."]}
                hay_error = True
            vistos[clave] = i
        ids = [local.get("id") for local in locales if local.get("id") is not None]
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError("Un local viene dos veces.")
        if hay_error:
            raise serializers.ValidationError(errores)
        return locales


def datos_local(local):
    return {
        "id": local.id,
        "nombre": local.nombre,
        "dias": local.dias,
        "abre": local.abre.strftime(FORMATO_HORA),
        "cierra": local.cierra.strftime(FORMATO_HORA),
    }


def costos(empresa):
    """El escenario de costos sale del rubro y es un supuesto (RN-004, RF-023)."""
    return {
        "escenario": empresa.escenario_texto,
        "texto": "valor típico de tu rubro",
        "etiqueta": "supuesto",
    }


def datos_empresa(empresa, editable):
    return {
        "nombre": empresa.nombre,
        "rubro": empresa.rubro,
        "modo": empresa.modo,
        "locales": [datos_local(local) for local in empresa.locales.all()],
        "costos": costos(empresa),
        "vende_en_unidades": empresa.vende_en_unidades,
        "editable": editable,
    }
