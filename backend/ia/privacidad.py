"""Columnas que parecen datos de personas (spec 005, RF-007, RN-004, D4).

Corre siempre, con o sin IA: esas columnas no se mandan a la IA ni se proponen como ningún dato.
Es una regla simple y declarada: mira los primeros valores con texto de cada columna y puede
dejar pasar formas raras.
"""
import re

from ventas.lectura import a_texto

MUESTRA = 20  # valores con texto que se miran por columna

RUT = re.compile(r"^\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]$")
CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
TELEFONO = re.compile(r"^(\+56\d{8,}|9\d{8})$")
SEPARADORES_TELEFONO = re.compile(r"[\s().-]")


def motivo_de(valor: str):
    """`rut`, `correo`, `telefono` o `None`."""
    texto = valor.strip()
    if RUT.match(texto):
        return "rut"
    if CORREO.match(texto):
        return "correo"
    if TELEFONO.match(SEPARADORES_TELEFONO.sub("", texto)):
        return "telefono"
    return None


def columnas_de_personas(columnas: list, filas: list) -> list:
    """`[{"columna", "motivo"}]`: las columnas donde más de la mitad de los primeros valores con
    texto parece RUT, correo o teléfono."""
    marcadas = []
    for i, columna in enumerate(columnas):
        valores = []
        for fila in filas:
            texto = a_texto(fila[i]) if i < len(fila) else ""
            if texto.strip():
                valores.append(texto)
            if len(valores) == MUESTRA:
                break
        if not valores:
            continue
        cuentas = {}
        for valor in valores:
            motivo = motivo_de(valor)
            if motivo:
                cuentas[motivo] = cuentas.get(motivo, 0) + 1
        if cuentas:
            motivo, n = max(cuentas.items(), key=lambda par: par[1])
            if n * 2 > len(valores):
                marcadas.append({"columna": columna, "motivo": motivo})
    return marcadas
