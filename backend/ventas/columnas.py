"""Propuesta de qué columna es cada dato, por su nombre (D6, RF-009). Módulo puro."""
import unicodedata

DATOS = ("fecha", "producto", "cantidad", "local", "categoria")
OBLIGATORIOS = ("fecha", "producto", "cantidad")
# Columnas de la plantilla y de la historia descargada (RF-007, RF-045).
PLANTILLA = ("fecha", "local", "producto", "categoria", "cantidad")

# Raíces en orden de prioridad: gana la primera raíz que aparece en alguna columna.
RAICES = {
    "fecha": ("fecha", "date", "dia"),
    "producto": ("producto", "descripcion", "articulo", "item", "product", "nombre"),
    "cantidad": ("cantidad", "unidades", "cant", "qty", "kilos", "kg"),
    "local": ("local", "sucursal", "tienda", "store"),
    "categoria": ("categoria", "familia", "linea", "category"),
}

# Una columna de plata nunca se propone como cantidad.
NO_CANTIDAD = ("monto", "total", "precio")


def normalizar(nombre: str) -> str:
    """Minúsculas, sin tildes ni espacios al borde."""
    sin_tildes = unicodedata.normalize("NFKD", nombre or "")
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return sin_tildes.strip().lower()


def proponer(columnas: list) -> dict:
    """`{dato: columna o None}` para los 5 datos. Una columna se asigna a un solo dato."""
    normalizadas = [(columna, normalizar(columna)) for columna in columnas]
    usadas = set()
    propuesta = {}
    for dato in DATOS:
        propuesta[dato] = None
        for raiz in RAICES[dato]:
            elegida = next(
                (
                    columna
                    for columna, normal in normalizadas
                    if raiz in normal
                    and columna not in usadas
                    and not (dato == "cantidad" and any(p in normal for p in NO_CANTIDAD))
                ),
                None,
            )
            if elegida is not None:
                propuesta[dato] = elegida
                usadas.add(elegida)
                break
    return propuesta


def errores_asignacion(asignacion, columnas: list) -> dict:
    """Errores de forma de una asignación que manda la persona; vacío si está bien.

    Que falte un dato obligatorio no es un error de forma: la revisión lo rechaza con su motivo
    (RF-015).
    """
    if not isinstance(asignacion, dict):
        return {"asignacion": ["Tiene que indicar qué columna es cada dato."]}
    errores = {}
    desconocidos = [clave for clave in asignacion if clave not in DATOS]
    if desconocidos:
        errores["asignacion"] = [f"Dato desconocido: {', '.join(map(str, desconocidos))}."]
    usadas = {}
    for dato in DATOS:
        columna = asignacion.get(dato)
        if columna is None:
            continue
        if not isinstance(columna, str) or columna not in columnas:
            errores[dato] = ["Esa columna no está en el archivo."]
        elif columna in usadas:
            errores[dato] = [f"Esa columna ya es «{usadas[columna]}»."]
        else:
            usadas[columna] = dato
    return errores


def completa(asignacion: dict) -> dict:
    """La asignación con los 5 datos (los que no vienen, `None`)."""
    return {dato: asignacion.get(dato) for dato in DATOS}
