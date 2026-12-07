"""Lectura de archivos de ventas tal como salen de la caja (D5, RF-008, RF-010, RF-011).

Módulo puro: no importa Django. Todo el CSV se lee como texto; el Excel trae sus fechas y números
con su tipo. Nunca se usa `pd.to_datetime` sin formato: lee «03-04-2024» como 4 de marzo.
"""
import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import PurePath
from typing import Optional

LIMITE_BYTES = 50 * 1024 * 1024

QUE_HACER_LEER = [
    "Exporta las ventas desde tu caja como CSV o como Excel (.xlsx).",
    "Si lo abriste en una planilla, guárdalo de nuevo como CSV o .xlsx.",
    "Descarga la plantilla para ver un ejemplo.",
]


class ErrorLectura(Exception):
    """El archivo no se puede leer: `codigo` es `no_se_lee`, `formato_xls` o `muy_grande`."""

    def __init__(self, codigo, mensaje, que_hacer):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.que_hacer = que_hacer


@dataclass
class Tabla:
    """El archivo leído: los encabezados, las filas y el número de fila de cada una.

    `filas[i]` tiene un valor por columna de `columnas` (más los que sobren al final, que solo
    sirven para detectar líneas repetidas). `numeros[i]` es su fila como la ve una planilla: la 1
    es el encabezado y la 2 la primera línea de datos.
    """

    columnas: list
    filas: list
    numeros: list
    separador: Optional[str]          # «;» o «,» en un CSV; `None` en Excel
    formato: str                      # `csv` o `xlsx`
    extension: str
    vacias: int = 0                   # líneas completamente vacías, que no cuentan
    avisos: list = field(default_factory=list)


def leer(contenido: bytes, nombre: str, tamano: Optional[int] = None) -> Tabla:
    """Lee un CSV o un `.xlsx`. Lanza `ErrorLectura` si no se puede."""
    tamano = len(contenido) if tamano is None else tamano
    if tamano > LIMITE_BYTES:
        raise ErrorLectura(
            "muy_grande",
            "El archivo pesa más de 50 MB, el máximo que se puede subir.",
            ["Sube un archivo con menos meses de ventas, o separado por local."],
        )
    extension = PurePath(nombre or "").suffix.lower()
    if extension == ".xls":
        raise ErrorLectura(
            "formato_xls",
            "Los archivos .xls (Excel antiguo) no se pueden leer.",
            ["Ábrelo en Excel y usa «Guardar como» → «Libro de Excel (.xlsx)», o guárdalo como CSV."],
        )
    if extension == ".csv":
        return leer_csv(contenido, extension)
    if extension == ".xlsx":
        return leer_xlsx(contenido, extension)
    raise ErrorLectura(
        "no_se_lee",
        "Solo se pueden leer archivos CSV (.csv) o Excel (.xlsx).",
        QUE_HACER_LEER,
    )


def no_se_lee(detalle):
    return ErrorLectura("no_se_lee", f"No pudimos leer el archivo: {detalle}", QUE_HACER_LEER)


def decodificar(contenido: bytes) -> str:
    """UTF-8 con o sin BOM y, si no lo es, Latin-1."""
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("latin-1")


def elegir_separador(primera_linea: str) -> str:
    """El que más aparece entre «;» y «,» en la primera línea."""
    return ";" if primera_linea.count(";") > primera_linea.count(",") else ","


def nombres_columnas(crudos) -> list:
    """Encabezados sin espacios al borde, únicos y sin vacíos."""
    columnas, vistos = [], {}
    for i, crudo in enumerate(crudos, start=1):
        nombre = a_texto(crudo) or f"columna {i}"
        base, n = nombre, 1
        while nombre.lower() in vistos:
            n += 1
            nombre = f"{base} ({n})"
        vistos[nombre.lower()] = True
        columnas.append(nombre)
    return columnas


def completar(fila, n):
    fila = list(fila)
    if len(fila) < n:
        fila += [""] * (n - len(fila))
    return fila


def leer_csv(contenido: bytes, extension: str) -> Tabla:
    if b"\x00" in contenido[:4096]:
        raise no_se_lee("parece un archivo dañado o que no es de texto.")
    texto = decodificar(contenido)
    if not texto.strip():
        raise no_se_lee("está vacío.")
    primera = texto.lstrip("\r\n").splitlines()[0]
    separador = elegir_separador(primera)
    try:
        registros = list(csv.reader(io.StringIO(texto, newline=""), delimiter=separador))
    except csv.Error as error:
        raise no_se_lee(f"el formato del CSV está dañado ({error}).") from None
    # El encabezado es el primer registro con algo escrito.
    inicio = next((i for i, r in enumerate(registros) if any(c.strip() for c in r)), None)
    if inicio is None:
        raise no_se_lee("está vacío.")
    columnas = nombres_columnas(registros[inicio])
    filas, numeros, vacias = [], [], 0
    for i, registro in enumerate(registros[inicio + 1:], start=inicio + 2):
        if not any(c.strip() for c in registro):
            vacias += 1
            continue
        filas.append(completar(registro, len(columnas)))
        numeros.append(i)
    if not filas:
        raise no_se_lee("tiene encabezados pero ninguna línea de ventas.")
    return Tabla(columnas, filas, numeros, separador, "csv", extension, vacias)


def leer_xlsx(contenido: bytes, extension: str) -> Tabla:
    from openpyxl import load_workbook  # solo aquí: leer CSV no lo necesita

    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as error:  # zip dañado, XML inválido o tipos propios de openpyxl
        raise no_se_lee("parece dañado o no es un Excel .xlsx.") from error
    try:
        hoja = libro.worksheets[0]
        filas_hoja = list(hoja.iter_rows(values_only=True))
    finally:
        libro.close()
    inicio = next((i for i, r in enumerate(filas_hoja) if any(not vacio(c) for c in r)), None)
    if inicio is None:
        raise no_se_lee("la primera hoja está vacía.")
    columnas = nombres_columnas(filas_hoja[inicio])
    filas, numeros, vacias = [], [], 0
    for i, fila in enumerate(filas_hoja[inicio + 1:], start=inicio + 2):
        if all(vacio(c) for c in fila):
            vacias += 1
            continue
        filas.append(completar(["" if c is None else c for c in fila], len(columnas)))
        numeros.append(i)
    # Las filas vacías al final de la hoja no cuentan.
    if not filas:
        raise no_se_lee("tiene encabezados pero ninguna línea de ventas.")
    return Tabla(columnas, filas, numeros, None, "xlsx", extension, vacias)


def vacio(valor) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


# ---------------------------------------------------------------------------------------------
# Valores
# ---------------------------------------------------------------------------------------------

def a_texto(valor) -> str:
    """Un valor de celda como texto: «768», no «768.0» (los códigos de Excel llegan como número)."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "1" if valor else "0"
    if isinstance(valor, float):
        if math.isfinite(valor) and valor == int(valor):
            return str(int(valor))
        return repr(valor)
    if isinstance(valor, datetime):
        return valor.strftime("%d-%m-%Y %H:%M:%S") if valor.time() != datetime.min.time() else valor.strftime("%d-%m-%Y")
    if isinstance(valor, date):
        return valor.strftime("%d-%m-%Y")
    return str(valor).strip()


_HORA = r"(?:[ T]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?"
_DMA = re.compile(r"^(\d{1,2})([-/])(\d{1,2})\2(\d{4})" + _HORA + r"$")
_AMD = re.compile(r"^(\d{4})([-/])(\d{1,2})\2(\d{1,2})" + _HORA + r"$")


def leer_fecha(valor) -> Optional[date]:
    """RF-010: día-mes-año con «-» o «/», o año-mes-día, con año de 4 dígitos; la hora se
    descarta. Las fechas de Excel llegan como fecha. Si no la entiende, devuelve `None`.
    """
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if not isinstance(valor, str):
        return None
    texto = valor.strip()
    m = _DMA.match(texto)
    if m:
        dia, mes, anio = int(m.group(1)), int(m.group(3)), int(m.group(4))
    else:
        m = _AMD.match(texto)
        if not m:
            return None
        anio, mes, dia = int(m.group(1)), int(m.group(3)), int(m.group(4))
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


_PUNTO_DECIMAL = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_COMA_DECIMAL = re.compile(r"^[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?$")
_ENTERO = re.compile(r"^[+-]?\d+$")


def leer_cantidad(valor, separador: Optional[str]) -> Optional[float]:
    """RF-011. Con «;»: coma decimal y punto de miles («1.500,5» = 1500,5); el punto solo vale como
    miles, en grupos de 3 dígitos, para no leer «12.5» como 125. Con «,»: punto decimal y sin
    miles. En Excel, el número de la celda. Si no es un número, devuelve `None`.
    """
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        numero = float(valor)
        return numero if math.isfinite(numero) else None
    if not isinstance(valor, str):
        return None
    texto = valor.strip()
    if not texto:
        return None
    if separador == ";":
        if not _COMA_DECIMAL.match(texto):
            return None
        return float(texto.replace(".", "").replace(",", "."))
    if separador == ",":
        return float(texto) if _PUNTO_DECIMAL.match(texto) else None
    # Texto en una celda de Excel: un entero, o un decimal con coma o con punto.
    if _ENTERO.match(texto) or _PUNTO_DECIMAL.match(texto):
        return float(texto)
    if re.match(r"^[+-]?\d+,\d+$", texto):
        return float(texto.replace(",", "."))
    return None
