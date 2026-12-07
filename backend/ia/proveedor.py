"""Cliente del endpoint compatible con OpenAI de Model Studio (spec 005, D1, D2).

Una sola salida a la red, `enviar`, que las pruebas reemplazan por un transporte falso. Cada
pedido va al modelo principal y, si falla o su respuesta no sirve, al de respaldo (RF-002). Los
extras de `IA_EXTRAS` (por ejemplo, apagar el razonamiento) van solo al principal (RF-004): el
respaldo, `glm-5.4`, solo responde razonando y rechaza esa opción.
"""
import json
import logging
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional

from django.conf import settings

log = logging.getLogger("justo.ia")


class ErrorProveedor(Exception):
    """El proveedor no respondió, respondió con error o se pasó del tiempo."""


def enviar(url: str, clave: str, cuerpo: dict, tiempo: float) -> dict:
    """`POST` con el cuerpo en JSON; devuelve el JSON de la respuesta."""
    pedido = urllib.request.Request(
        url, data=json.dumps(cuerpo).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=tiempo) as respuesta:
            return json.loads(respuesta.read())
    except urllib.error.HTTPError as error:
        raise ErrorProveedor(f"HTTP {error.code}: {error.read()[:300]!r}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise ErrorProveedor(f"{type(error).__name__}: {error}") from None


@dataclass
class Respuesta:
    valor: object          # lo que devolvió `validar`
    modelo: str
    fichas_entrada: int
    fichas_salida: int
    segundos: float


def activa(parte: str) -> bool:
    """Si la IA está configurada y esa parte encendida (D3, RF-005)."""
    return bool(settings.IA_ACTIVA) and parte in settings.IA_PARTES


def modelos(con_respaldo: bool = True) -> list:
    """`[(modelo, extras)]`: el principal con sus extras y, si hay, el respaldo sin ellos."""
    lista = [(settings.IA_MODELO, dict(settings.IA_EXTRAS))]
    if con_respaldo and settings.IA_MODELO_RESPALDO:
        lista.append((settings.IA_MODELO_RESPALDO, {}))
    return lista


def leer_contenido(texto: str) -> dict:
    """El JSON de la respuesta; algunos modelos lo envuelven en un bloque de código."""
    texto = (texto or "").strip()
    if texto.startswith("```"):
        texto = texto.split("\n", 1)[1] if "\n" in texto else ""
        texto = texto.rsplit("```", 1)[0]
    leido = json.loads(texto)
    if not isinstance(leido, dict):
        raise ValueError("la respuesta no es un objeto JSON")
    return leido


def pedir_json(sistema: str, usuario: dict, validar: Callable[[dict], object],
               con_respaldo: bool = True) -> Optional[Respuesta]:
    """Pide un objeto JSON. `validar` recibe lo leído y devuelve lo que sirve o levanta
    `ValueError`; entonces se intenta el siguiente modelo. `None` si ninguno sirvió.

    `con_respaldo=False` para las partes en que la medición mostró que el respaldo no responde a
    tiempo (la explicación con `glm-5.4`, T017)."""
    url = settings.IA_BASE_URL.rstrip("/") + "/chat/completions"
    mensaje = json.dumps(usuario, ensure_ascii=False)
    for modelo, extras in modelos(con_respaldo):
        cuerpo = {
            "model": modelo,
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": mensaje}],
            "temperature": 0,
            "response_format": {"type": "json_object"},
            **extras,
        }
        inicio = time.monotonic()
        try:
            datos = enviar(url, settings.DASHSCOPE_API_KEY, cuerpo, settings.IA_TIMEOUT)
            valor = validar(leer_contenido(datos["choices"][0]["message"]["content"]))
        except (ErrorProveedor, KeyError, IndexError, TypeError, ValueError) as error:
            # Solo el tipo de falla: lo que se mandó y lo que respondió no van al registro.
            log.warning("La IA (%s) no sirvió: %s", modelo, str(error)[:200])
            continue
        uso = datos.get("usage") or {}
        respuesta = Respuesta(valor, modelo, uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0),
                              time.monotonic() - inicio)
        # Solo el gasto, para medir (SC-005, SC-006); nunca lo mandado ni lo respondido.
        log.info("IA %s: %d fichas de entrada y %d de salida en %.1f s", modelo, respuesta.fichas_entrada,
                 respuesta.fichas_salida, respuesta.segundos)
        return respuesta
    return None
