"""Propuesta de columnas con IA (spec 005, Historia A, RF-006 a RF-011, D8).

Se mandan solo los encabezados y hasta 5 valores por columna, sin las columnas que parecen datos de
personas (D4). La respuesta sirve solo si cada columna que nombra existe, no está excluida y no se
repite (RF-010); si no, o si la IA está apagada, propone las reglas de la 004.

Una columna que se llama exactamente como un dato («producto», «Categoría») es ese dato: la IA no
la cambia, y si el archivo trae los 5 nombres (la plantilla o la historia descargada) ni se le
pregunta. Con la demo, cuyos productos son códigos, la IA llegó a dejar «producto» sin asignar
(T021).
"""
from dataclasses import dataclass, field

from ia import proveedor
from ia.privacidad import columnas_de_personas
from ventas import columnas as col
from ventas.lectura import a_texto

EJEMPLOS = 5      # valores por columna (RF-006)
LARGO_EJEMPLO = 60  # caracteres por valor

AVISO = (
    "Para proponer las columnas se mandaron los encabezados y hasta 5 valores por columna a Model "
    "Studio (Alibaba Cloud). Las columnas que parecen datos de personas no se mandaron."
)

SISTEMA = """Lees archivos de ventas de comercios chilenos (panaderías, verdulerías, rotiserías, carnicerías, florerías).
Te doy los encabezados de un archivo y hasta 5 valores de ejemplo por columna. Di qué columna es cada dato:
- fecha: la fecha de la venta. No el día de la semana ni la hora sola.
- producto: el nombre o la descripción de lo vendido. No un código si hay otra columna con el nombre, ni el nombre de un cliente.
- cantidad: cuánto se vendió, en unidades o en kilos. Nunca un precio, un monto ni un total en pesos.
- local: el local, la sucursal, la tienda o el punto de venta.
- categoria: la familia, la línea o el tipo de producto. No un número de fila.
Una columna que se llama igual que un dato es ese dato, aunque traiga códigos. Usa el nombre de la columna exactamente como viene en "encabezados". Si el archivo no trae un dato, pon null; no lo adivines. Una columna es un solo dato.
Responde solo un objeto JSON con las claves "fecha", "producto", "cantidad", "local" y "categoria"."""


@dataclass
class Propuesta:
    asignacion: dict                 # {dato: columna o None}
    origen: str                      # "ia" o "reglas"
    excluidas: list = field(default_factory=list)  # [{"columna", "motivo"}]
    usada: bool = False              # si se mandó algo a la IA
    respuesta: object = None         # la `Respuesta` del proveedor, para medir

    @property
    def ia(self) -> dict:
        return {"usada": self.usada, "aviso": AVISO if self.usada else None}


def ejemplos(columnas: list, filas: list, n: int = EJEMPLOS) -> dict:
    """`{columna: [hasta n valores distintos con texto]}`, en el orden del archivo."""
    vistos = {columna: [] for columna in columnas}
    pendientes = set(range(len(columnas)))
    for fila in filas:
        for i in list(pendientes):
            texto = a_texto(fila[i])[:LARGO_EJEMPLO] if i < len(fila) else ""
            lista = vistos[columnas[i]]
            if texto and texto not in lista:
                lista.append(texto)
                if len(lista) == n:
                    pendientes.discard(i)
        if not pendientes:
            break
    return vistos


def validador(permitidas: list):
    """RF-010: devuelve la asignación completa o levanta `ValueError`."""
    def validar(leido: dict) -> dict:
        asignacion, usadas = {}, set()
        for dato in col.DATOS:
            columna = leido.get(dato)
            if columna in (None, ""):
                asignacion[dato] = None
                continue
            if not isinstance(columna, str) or columna not in permitidas:
                raise ValueError(f"columna que no está: {dato}")
            if columna in usadas:
                raise ValueError(f"columna repetida: {dato}")
            usadas.add(columna)
            asignacion[dato] = columna
        return asignacion
    return validar


def exactas(columnas: list) -> dict:
    """`{dato: columna}` de las columnas que se llaman exactamente como un dato."""
    encontradas = {}
    for columna in columnas:
        normal = col.normalizar(columna)
        if normal in col.DATOS and normal not in encontradas:
            encontradas[normal] = columna
    return encontradas


def con_exactas(asignacion: dict, fijas: dict) -> dict:
    """La asignación con las columnas exactas en su dato y sin repetirlas en otro."""
    usadas = set(fijas.values())
    final = {dato: (None if columna in usadas else columna) for dato, columna in asignacion.items()}
    final.update(fijas)
    return final


def por_reglas(columnas: list, filas: list) -> Propuesta:
    """Las reglas de la 004, sin las columnas de personas (RF-007 corre siempre)."""
    excluidas = columnas_de_personas(columnas, filas)
    fuera = {e["columna"] for e in excluidas}
    asignacion = col.proponer([c for c in columnas if c not in fuera])
    return Propuesta(asignacion, "reglas", excluidas)


def proponer(columnas: list, filas: list) -> Propuesta:
    """La propuesta de columnas: de la IA si está encendida y responde bien; si no, las reglas."""
    reglas = por_reglas(columnas, filas)
    if not proveedor.activa("columnas"):
        return reglas
    fuera = {e["columna"] for e in reglas.excluidas}
    permitidas = [c for c in columnas if c not in fuera]
    fijas = exactas(permitidas)
    if not permitidas or len(fijas) == len(col.DATOS):
        return reglas
    usuario = {"encabezados": permitidas, "ejemplos": ejemplos(permitidas, filas_sin(columnas, filas, fuera))}
    respuesta = proveedor.pedir_json(SISTEMA, usuario, validador(permitidas))
    if respuesta is None:
        reglas.usada = True
        return reglas
    return Propuesta(con_exactas(respuesta.valor, fijas), "ia", reglas.excluidas, usada=True,
                     respuesta=respuesta)


def filas_sin(columnas: list, filas: list, fuera: set):
    """Las filas sin las columnas excluidas, de a una (no copia el archivo entero)."""
    indices = [i for i, c in enumerate(columnas) if c not in fuera]
    for fila in filas:
        yield [fila[i] if i < len(fila) else "" for i in indices]
