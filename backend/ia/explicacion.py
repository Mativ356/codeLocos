"""Explicación de la revisión en palabras (spec 005, Historia C, RF-016 a RF-018, D5).

Se manda la revisión tal como se guarda, sin las descargas: veredicto, resumen, motivos,
observaciones y problemas con su conteo y su ejemplo (RF-006). El texto de la IA sirve solo si:
- cada número que trae, fechas y meses incluidos, está en lo mandado (RF-017, principio VI);
- nombra el conteo de cada problema;
- tiene entre 1 y 180 palabras.

Si no, o si la IA está apagada o no responde, la explicación se arma por reglas con los textos que
la revisión ya escribe.
"""
import json
import re
import unicodedata

from ia import proveedor

MAX_PALABRAS = 180
AVISO = "Texto escrito por IA a partir de la revisión; las cifras son las de la revisión."

SISTEMA = """Le explicas a la persona dueña de un comercio chileno la revisión de su archivo de historia de ventas.
Te doy la revisión en JSON: el veredicto, el resumen, los motivos, los problemas (con cuántas líneas tiene cada uno y un ejemplo) y las observaciones.
Escribe un texto corto, de hasta 120 palabras, en español de Chile y tuteando con «tú» («tienes», nunca «tenés»), que diga:
1. qué encontró la revisión y si el archivo sirve o no;
2. qué líneas no se usarán y por qué, nombrando cada problema con su número de líneas;
3. qué cambiar en su sistema de ventas o en el archivo.
Reglas:
- Usa solo números que estén en la revisión, escritos con cifras. No sumes, no restes ni saques porcentajes.
- No inventes problemas ni causas que la revisión no dice.
- No prometas resultados (no digas que el archivo pasará la revisión) ni des consejos que la revisión no da.
- Sin listas, títulos ni formato: un solo párrafo.
Responde solo un objeto JSON {"texto": "..."}."""

VEREDICTOS = {
    "aprobado": "El archivo quedó aprobado.",
    "aprobado_con_observaciones": "El archivo quedó aprobado con observaciones.",
    "rechazado": "El archivo quedó rechazado.",
}

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
# Números escritos con palabras que se validan igual que las cifras. «un», «una» y «uno» no: son
# también artículos.
PALABRAS = {
    "cero": 0, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
    "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
    "noventa": 90,
}
# «un», «una» y «uno» cuentan como 1 solo para nombrar un conteo («una línea sin producto»).
UNO = {"un", "una", "uno"}
CIFRA = re.compile(r"\d+(?:[.,]\d+)*")
MILES = re.compile(r"\d{1,3}(?:\.\d{3})+")
PALABRA = re.compile(r"[a-zñ]+")


def sin_tildes(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def normalizar(cifra: str):
    """«12.345» → 12345; «3,5» → 3.5; «2024» → 2024."""
    if MILES.fullmatch(cifra):
        cifra = cifra.replace(".", "")
    cifra = cifra.replace(",", ".")
    try:
        valor = float(cifra)
    except ValueError:  # «1.2.3»: se compara por sus partes
        return None
    return int(valor) if valor.is_integer() else valor


def numeros_permitidos(mandado: dict) -> set:
    """Todos los números de lo mandado, también cada parte de las fechas («2024-06-25» → 2024, 6
    y 25) y los que los textos de la revisión escriben con palabras («tu empresa tiene uno»)."""
    texto = json.dumps(mandado, ensure_ascii=False)
    permitidos = set(numeros_del_texto(texto))
    if "uno" in PALABRA.findall(sin_tildes(texto)):
        permitidos.add(1)
    for cifra in CIFRA.findall(texto):
        valor = normalizar(cifra)
        if valor is not None:
            permitidos.add(valor)
        permitidos.update(int(parte) for parte in re.findall(r"\d+", cifra))
    return permitidos


def numeros_del_texto(texto: str) -> list:
    """Los números que nombra el texto: cifras, meses y números en palabras."""
    numeros = []
    for cifra in CIFRA.findall(texto):
        valor = normalizar(cifra)
        numeros.append(valor if valor is not None else cifra)
    for palabra in PALABRA.findall(sin_tildes(texto)):
        if palabra in MESES:
            numeros.append(MESES[palabra])
        elif palabra in PALABRAS:
            numeros.append(PALABRAS[palabra])
    return numeros


def lo_que_se_manda(revision: dict) -> dict:
    """La revisión sin las descargas (RF-006)."""
    return {
        "veredicto": revision["veredicto"],
        "resumen": revision.get("resumen"),
        "motivos": revision.get("motivos") or [],
        "problemas": [{k: v for k, v in p.items() if k != "descarga"} for p in revision.get("problemas") or []],
        "observaciones": revision.get("observaciones") or [],
    }


def validador(mandado: dict):
    permitidos = numeros_permitidos(mandado)

    def validar(leido: dict) -> str:
        texto = leido.get("texto")
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("texto vacío")
        texto = " ".join(texto.split())
        if len(texto.split()) > MAX_PALABRAS:
            raise ValueError("texto demasiado largo")
        ajenos = [n for n in numeros_del_texto(texto) if n not in permitidos]
        if ajenos:
            raise ValueError(f"números que no están en la revisión: {ajenos[:5]}")
        nombrados = set(numeros_del_texto(texto))
        if UNO & set(PALABRA.findall(sin_tildes(texto))):
            nombrados.add(1)
        sin_conteo = [p["codigo"] for p in mandado["problemas"] if p["lineas"] not in nombrados]
        if sin_conteo:
            raise ValueError(f"problemas sin su conteo: {sin_conteo}")
        return texto
    return validar


def por_reglas(revision: dict) -> str:
    """Los textos que la revisión ya escribe, juntos (D5)."""
    partes = [VEREDICTOS.get(revision["veredicto"], "")]
    partes += [m["texto"] for m in revision.get("motivos") or []]
    for problema in revision.get("problemas") or []:
        lineas = problema["lineas"]
        cuenta = f"{lineas} línea" if lineas == 1 else f"{lineas} líneas"
        partes.append(f"{problema['titulo']} ({cuenta}): {problema['explicacion']}")
    partes += [o["texto"] for o in revision.get("observaciones") or []]
    return " ".join(p for p in partes if p)


def explicar(revision: dict) -> dict:
    """`{"texto", "origen", "aviso"}` y, para medir, la respuesta del proveedor aparte.

    `revision`: el cuerpo de la revisión (`cuerpo_revision` o `Revision` pasada a dict).
    """
    texto, respuesta = None, None
    if proveedor.activa("explicacion"):
        mandado = lo_que_se_manda(revision)
        # Sin respaldo: glm-5.4 razona y no alcanzó a escribirla en 15 s en ninguna medición (T017).
        respuesta = proveedor.pedir_json(SISTEMA, mandado, validador(mandado), con_respaldo=False)
    if respuesta is not None:
        return {"texto": respuesta.valor, "origen": "ia", "aviso": AVISO, "_respuesta": respuesta}
    return {"texto": por_reglas(revision), "origen": "reglas", "aviso": None, "_respuesta": None}


def publica(explicacion: dict) -> dict:
    """Lo que se guarda y se devuelve: sin la respuesta del proveedor."""
    return {k: v for k, v in explicacion.items() if not k.startswith("_")}
