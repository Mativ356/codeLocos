"""Duración propuesta con IA (spec 005, Historia B, RF-012 a RF-015, D6, D8).

Se manda el rubro y, de cada producto, su nombre y su categoría; nada más. Se pide en tandas de
`IA_TANDA` productos, hasta 4 a la vez, y cada tanda vale por sí sola: lo que una tanda no
responde queda en «1 día» por la regla, como en la 004. Solo se usan los nombres que vuelven
exactamente como se mandaron.

Un nombre sin letras («116») no dice qué es: no se manda y queda en «1 día» por la regla. Con los
códigos de la demo la IA igual respondía, adivinando (T021).
"""
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from django.conf import settings

from empresas.models import Rubro
from ia import proveedor

PARALELO = 4
VALORES = ("un_dia", "varios_dias")

SISTEMA = """Ayudas a comercios chilenos que hacen o reciben cada día productos frescos y los venden en el día.
Te doy el rubro del comercio y una lista de productos con su categoría. Para cada producto, di cuánto dura a la venta:
- "un_dia": lo que no se vende el mismo día en que se hace o se recibe se pierde o ya no se puede vender igual al día siguiente (pan del día, empanadas, sándwiches, hojas verdes, berries, carne molida, ramos de flores frescas).
- "varios_dias": aguanta más de un día a la venta (tortas y queques, galletas, envasados, bebidas, papas y cebollas, embutidos, plantas en macetero, insumos).
Si dudas, elige "un_dia".
Responde solo un objeto JSON {"duraciones": {nombre: "un_dia" o "varios_dias"}}, con cada nombre escrito exactamente como viene."""


@dataclass
class Duraciones:
    propuestas: dict = field(default_factory=dict)   # {nombre: "un_dia" | "varios_dias"}
    respuestas: list = field(default_factory=list)   # las `Respuesta` del proveedor, para medir
    tandas: int = 0
    tandas_fallidas: int = 0

    @property
    def usada(self) -> bool:
        return self.tandas > 0


def validador(nombres: set):
    def validar(leido: dict) -> dict:
        duraciones = leido.get("duraciones")
        if not isinstance(duraciones, dict):
            raise ValueError("sin «duraciones»")
        validas = {n: d for n, d in duraciones.items() if n in nombres and d in VALORES}
        if not validas:
            raise ValueError("ningún nombre de la tanda")
        return validas
    return validar


def tandas(productos: list, tamano: int) -> list:
    return [productos[i:i + tamano] for i in range(0, len(productos), max(1, tamano))]


def pedir_tanda(rubro: str, tanda: list):
    usuario = {"rubro": rubro, "productos": [{"nombre": p["nombre"], "categoria": p["categoria"] or None}
                                             for p in tanda]}
    return proveedor.pedir_json(SISTEMA, usuario, validador({p["nombre"] for p in tanda}))


LETRA = re.compile(r"[^\W\d_]")


def dice_que_es(nombre: str) -> bool:
    """Si el nombre trae al menos una letra; un código como «116» o «7801234» no."""
    return bool(LETRA.search(nombre or ""))


def proponer(rubro: str, productos: list) -> Duraciones:
    """`productos`: `[{"nombre", "categoria"}]`. Devuelve solo lo que propuso la IA."""
    resultado = Duraciones()
    productos = [p for p in productos if dice_que_es(p["nombre"])]
    if not productos or not proveedor.activa("duracion"):
        return resultado
    etiqueta = Rubro(rubro).label if rubro in Rubro.values else rubro
    grupos = tandas(productos, settings.IA_TANDA)
    resultado.tandas = len(grupos)
    with ThreadPoolExecutor(max_workers=min(PARALELO, len(grupos))) as hilos:
        for respuesta in hilos.map(lambda tanda: pedir_tanda(etiqueta, tanda), grupos):
            if respuesta is None:
                resultado.tandas_fallidas += 1
                continue
            resultado.respuestas.append(respuesta)
            resultado.propuestas.update(respuesta.valor)
    return resultado
