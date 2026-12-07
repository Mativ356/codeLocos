"""Transporte falso para las pruebas (spec 005, D2): nada sale a la red.

Reemplaza `ia.proveedor.enviar`. Guarda cada cuerpo mandado y responde, en orden, lo que la prueba
le dé: un `dict` va como contenido del mensaje (en JSON), un `str` tal cual, un `Crudo` es la
respuesta entera sin sobre, una excepción se levanta y una función recibe el cuerpo y devuelve
cualquiera de los anteriores.
"""
import json
import threading
from unittest import mock

from django.test import override_settings

from ia.proveedor import ErrorProveedor

IA_PRUEBA = dict(
    IA_ACTIVA=True, IA_BASE_URL="https://ia.prueba/v1", DASHSCOPE_API_KEY="clave-prueba",
    IA_MODELO="principal", IA_MODELO_RESPALDO="respaldo", IA_EXTRAS={"enable_thinking": False},
    IA_TIMEOUT=15, IA_PARTES=["columnas", "duracion", "explicacion"], IA_TANDA=40,
)


def con_ia(**cambios):
    """`override_settings` con la IA encendida contra el transporte falso."""
    return override_settings(**{**IA_PRUEBA, **cambios})


def respuesta_de(contenido, fichas=(100, 20)) -> dict:
    texto = contenido if isinstance(contenido, str) else json.dumps(contenido, ensure_ascii=False)
    return {"choices": [{"message": {"content": texto}}],
            "usage": {"prompt_tokens": fichas[0], "completion_tokens": fichas[1]}}


class Crudo:
    """Respuesta del proveedor tal cual, sin el sobre de `choices` (para probar respuestas rotas)."""

    def __init__(self, datos):
        self.datos = datos


class Transporte:
    """`with Transporte(r1, r2, ...) as t:` y después `t.cuerpos`, `t.llamadas`."""

    def __init__(self, *respuestas, siempre=None):
        self.respuestas = list(respuestas)
        self.siempre = siempre  # si se da, responde esto cuando se acaba la lista
        self.cuerpos = []
        self.llamadas = []  # (url, clave, tiempo)
        self._cerrojo = threading.Lock()
        self._parche = mock.patch("ia.proveedor.enviar", self.enviar)

    def enviar(self, url, clave, cuerpo, tiempo):
        with self._cerrojo:
            self.cuerpos.append(cuerpo)
            self.llamadas.append((url, clave, tiempo))
            if self.respuestas:
                siguiente = self.respuestas.pop(0)
            elif self.siempre is not None:
                siguiente = self.siempre
            else:
                raise ErrorProveedor("el transporte falso no tiene más respuestas")
        if callable(siguiente) and not isinstance(siguiente, type):
            siguiente = siguiente(cuerpo)
        if isinstance(siguiente, BaseException) or (isinstance(siguiente, type)
                                                     and issubclass(siguiente, BaseException)):
            raise siguiente
        if isinstance(siguiente, Crudo):
            return siguiente.datos
        return respuesta_de(siguiente)

    def mensajes(self, i=-1) -> dict:
        """Lo que se mandó como mensaje de la persona en la llamada `i`, ya leído."""
        return json.loads(self.cuerpos[i]["messages"][1]["content"])

    def __enter__(self):
        self._parche.start()
        return self

    def __exit__(self, *exc):
        self._parche.stop()
        return False
