"""`manage.py medir_ia`: mide las tres partes de la IA contra las reglas (spec 005, RF-019, D9).

Usa los modelos reales de `backend/.env` y gasta fichas: unas 20 mil por modelo con todo. Cada
modelo se mide solo, sin respaldo. Con `--jev` también pregunta a Jev por la duración.

    python manage.py medir_ia
    python manage.py medir_ia --partes duracion --modelos glm-5.4 --jev
    python manage.py medir_ia --salida medicion.json
"""
import json
import time
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import override_settings
from django.utils import timezone

from ia import columnas as ia_columnas
from ia import duracion as ia_duracion
from ia import explicacion as ia_explicacion
from ia import proveedor
from justo.pruebas import EJEMPLO, csv_ventas
from ventas import columnas as col
from ventas.lectura import leer
from ventas.revision import revisar

CONJUNTOS = Path(__file__).resolve().parents[2] / "conjuntos"
JEV_URL = "https://api.typesafe.ai/v1/systemone"
RUBROS_EN = {
    "panaderia_pasteleria": "bakery and pastry shop", "frutas_verduras": "fruit and vegetable shop",
    "comida_preparada": "prepared food shop", "carniceria": "butcher shop", "flores": "flower shop",
}


def cargar(nombre):
    return json.loads((CONJUNTOS / nombre).read_text(encoding="utf-8"))


def revisiones_de_prueba():
    """`[(nombre, revisión)]`: la demo y archivos con problemas como los de las pruebas de la 004."""
    hoy = timezone.localdate()
    asignacion = dict.fromkeys(col.DATOS)
    asignacion.update(fecha="fecha", producto="producto", cantidad="cantidad", local="local", categoria="categoria")
    inicio = date(2024, 4, 1)

    def dias(n, producto="Marraqueta", local="768"):
        return [[(inicio + timedelta(days=d)).isoformat(), local, producto, "Pan", "5"] for d in range(n)]

    def como_dict(revision):
        return {"veredicto": revision.veredicto, "motivos": revision.motivos, "resumen": revision.resumen,
                "problemas": revision.problemas, "observaciones": revision.observaciones}

    archivos = {
        "con problemas": (dias(40) + dias(40, "Hallulla") + [
            ["2024-04-04", "768", "Hallulla", "Pan", "-2"], ["2024-04-05", "768", "Hallulla", "Pan", "-1"],
            ["2024-04-05", "768", "", "Pan", "1"], ["xx", "768", "Hallulla", "Pan", "1"],
            ["2031-01-01", "768", "Marraqueta", "Pan", "3"], ["2024-04-06", "768", "Dobladita", "Pan", "abc"],
        ], asignacion, ["768"]),
        "corto (rechazado)": (dias(5), asignacion, ["768"]),
        "dos locales (rechazado)": (dias(20) + dias(20, local="999"), asignacion, ["768"]),
        "sin cantidad (rechazado)": (dias(20), {**asignacion, "cantidad": None}, ["768"]),
        "solo 30 días": (dias(30) + dias(30, "Hallulla"), asignacion, ["768"]),
    }
    revisiones = []
    demo = EJEMPLO / "tienda_demo.csv"
    if demo.exists():
        tabla = leer(demo.read_bytes(), "tienda_demo.csv")
        i = tabla.columnas.index("local")
        locales = sorted({str(f[i]) for f in tabla.filas})
        revisiones.append(("demo", como_dict(revisar(tabla, col.proponer(tabla.columnas), locales, hoy))))
    for nombre, (filas, asig, locales) in archivos.items():
        tabla = leer(csv_ventas(filas), "v.csv")
        revisiones.append((nombre, como_dict(revisar(tabla, asig, locales, hoy))))
    return revisiones


class Acumulado:
    def __init__(self):
        self.aciertos = self.total = self.llamadas = self.fallas = 0
        self.segundos = []
        self.entrada = self.salida = 0

    def respuesta(self, r):
        self.llamadas += 1
        if r is None:
            self.fallas += 1
            return
        self.segundos.append(r.segundos)
        self.entrada += r.fichas_entrada
        self.salida += r.fichas_salida

    def resumen(self):
        s = sorted(self.segundos)
        return {
            "aciertos": self.aciertos, "total": self.total,
            "llamadas": self.llamadas, "fallidas": self.fallas,
            "segundos_mediana": round(s[len(s) // 2], 2) if s else None,
            "segundos_max": round(s[-1], 2) if s else None,
            "fichas_entrada": self.entrada, "fichas_salida": self.salida,
        }


class Command(BaseCommand):
    help = "Mide columnas, duración y explicación con los modelos reales contra las reglas (spec 005)."

    def add_arguments(self, parser):
        parser.add_argument("--partes", default="columnas,duracion,explicacion")
        parser.add_argument("--modelos", default="", help="separados por coma; por omisión, principal y respaldo")
        parser.add_argument("--jev", action="store_true", help="también Jev para la duración")
        parser.add_argument("--salida", default="", help="archivo JSON con el detalle")

    def handle(self, *args, **opciones):
        if not (settings.IA_BASE_URL and settings.DASHSCOPE_API_KEY):
            raise CommandError("Falta IA_BASE_URL o DASHSCOPE_API_KEY en backend/.env.")
        partes = [p.strip() for p in opciones["partes"].split(",") if p.strip()]
        modelos = [m.strip() for m in opciones["modelos"].split(",") if m.strip()] or \
            [m for m in (settings.IA_MODELO, settings.IA_MODELO_RESPALDO) if m]
        informe = {"ilustrativo": True, "fecha": timezone.localdate().isoformat(), "reglas": {}, "modelos": {}}

        if "columnas" in partes:
            informe["reglas"]["columnas"] = self.columnas_reglas()
        if "duracion" in partes:
            informe["reglas"]["duracion"] = self.duracion_reglas()
        revisiones = revisiones_de_prueba() if "explicacion" in partes else []

        for modelo in modelos:
            extras = dict(settings.IA_EXTRAS) if modelo == settings.IA_MODELO else {}
            with override_settings(IA_ACTIVA=True, IA_MODELO=modelo, IA_MODELO_RESPALDO="", IA_EXTRAS=extras,
                                   IA_PARTES=["columnas", "duracion", "explicacion"]):
                resultado = {}
                if "columnas" in partes:
                    resultado["columnas"] = self.columnas_ia()
                if "duracion" in partes:
                    resultado["duracion"] = self.duracion_ia()
                if "explicacion" in partes:
                    resultado["explicacion"] = self.explicacion_ia(revisiones)
                informe["modelos"][modelo] = resultado
        if opciones["jev"] and "duracion" in partes:
            informe["jev"] = self.duracion_jev()

        self.imprimir(informe)
        if opciones["salida"]:
            Path(opciones["salida"]).write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
            self.stdout.write(f"Detalle en {opciones['salida']}")

    # --- columnas -------------------------------------------------------------------------------
    def columnas_reglas(self):
        acumulado, errores = Acumulado(), []
        for juego in cargar("encabezados.json")["juegos"]:
            propuesta = ia_columnas.por_reglas(juego["encabezados"], juego["filas"])
            self.contar_columnas(acumulado, errores, juego, propuesta)
        return {**acumulado.resumen(), "errores": errores}

    def columnas_ia(self):
        acumulado, errores = Acumulado(), []
        for juego in cargar("encabezados.json")["juegos"]:
            propuesta = ia_columnas.proponer(juego["encabezados"], juego["filas"])
            acumulado.respuesta(propuesta.respuesta)
            self.contar_columnas(acumulado, errores, juego, propuesta)
        return {**acumulado.resumen(), "errores": errores}

    @staticmethod
    def contar_columnas(acumulado, errores, juego, propuesta):
        excluidas = {e["columna"] for e in propuesta.excluidas}
        if excluidas != set(juego.get("personas", [])):
            errores.append({"juego": juego["nombre"], "excluidas": sorted(excluidas)})
        for dato, correcta in juego["correcta"].items():
            acumulado.total += 1
            if propuesta.asignacion.get(dato) == correcta:
                acumulado.aciertos += 1
            else:
                errores.append({"juego": juego["nombre"], "dato": dato, "propuso": propuesta.asignacion.get(dato),
                                "correcta": correcta, "origen": propuesta.origen})

    # --- duración -------------------------------------------------------------------------------
    def duracion_reglas(self):
        acumulado = Acumulado()
        for productos in cargar("productos.json")["rubros"].values():
            for p in productos:
                acumulado.total += 1
                acumulado.aciertos += p["duracion"] == "un_dia"
        return acumulado.resumen()

    def duracion_ia(self):
        acumulado, errores = Acumulado(), []
        for rubro, productos in cargar("productos.json")["rubros"].items():
            resultado = ia_duracion.proponer(rubro, productos)
            for r in resultado.respuestas:
                acumulado.respuesta(r)
            for _ in range(resultado.tandas_fallidas):
                acumulado.respuesta(None)
            for p in productos:
                propuesta = resultado.propuestas.get(p["nombre"], "un_dia")
                acumulado.total += 1
                if propuesta == p["duracion"]:
                    acumulado.aciertos += 1
                else:
                    errores.append({"producto": p["nombre"], "propuso": propuesta, "correcta": p["duracion"],
                                    "origen": "ia" if p["nombre"] in resultado.propuestas else "regla"})
        return {**acumulado.resumen(), "errores": errores}

    def duracion_jev(self):
        """D9: una pregunta `noul` por producto; ≥ umbral es «1 día», ≤ 1 − umbral es «varios días»."""
        clave = settings.TYPESAFE_API_KEY
        if not clave:
            return {"omitido": "Falta TYPESAFE_API_KEY en backend/.env."}
        umbral = settings.IA_JEV_UMBRAL
        acumulado, errores, sin_propuesta = Acumulado(), [], 0
        for rubro, productos in cargar("productos.json")["rubros"].items():
            preguntas = {
                f"p{i}": {"type": "noul", "instructions": (
                    f"The product \"{p['nombre']}\" (category \"{p['categoria']}\") must be sold the same day it "
                    "is made or received: leftovers are lost or cannot be sold the same way the next day.")}
                for i, p in enumerate(productos)
            }
            cuerpo = {"model": "jev-latest", "state": f"A small Chilean {RUBROS_EN[rubro]}.", "questions": preguntas}
            inicio = time.monotonic()
            try:
                datos = proveedor.enviar(JEV_URL, clave, cuerpo, settings.IA_TIMEOUT)
                respuestas = datos["answers"]
            except (proveedor.ErrorProveedor, KeyError, TypeError) as error:
                acumulado.llamadas += 1
                acumulado.fallas += 1
                errores.append({"rubro": rubro, "error": str(error)[:200]})
                respuestas = {}
            else:
                acumulado.llamadas += 1
                acumulado.segundos.append(time.monotonic() - inicio)
                uso = datos.get("usage") or {}
                acumulado.entrada += uso.get("input_tokens", uso.get("prompt_tokens", 0))
            for i, p in enumerate(productos):
                noul = (respuestas.get(f"p{i}") or {}).get("noul")
                if noul is None or (1 - umbral) < noul < umbral:
                    propuesta, origen = "un_dia", "regla"
                    sin_propuesta += 1
                else:
                    propuesta, origen = ("un_dia" if noul >= umbral else "varios_dias"), "jev"
                acumulado.total += 1
                if propuesta == p["duracion"]:
                    acumulado.aciertos += 1
                else:
                    errores.append({"producto": p["nombre"], "noul": noul, "propuso": propuesta,
                                    "correcta": p["duracion"], "origen": origen})
        return {**acumulado.resumen(), "umbral": umbral, "sin_propuesta": sin_propuesta, "errores": errores}

    # --- explicación ----------------------------------------------------------------------------
    def explicacion_ia(self, revisiones):
        acumulado, detalle = Acumulado(), []
        for nombre, revision in revisiones:
            mandado = ia_explicacion.lo_que_se_manda(revision)
            validar = ia_explicacion.validador(mandado)
            fallas = []

            def anotar(leido, validar=validar, fallas=fallas):
                try:
                    return validar(leido)
                except ValueError as error:
                    fallas.append(f"{str(error)[:160]} · {str(leido.get('texto'))[:300]}")
                    raise

            respuesta = proveedor.pedir_json(ia_explicacion.SISTEMA, mandado, anotar)
            acumulado.respuesta(respuesta)
            acumulado.total += 1
            acumulado.aciertos += respuesta is not None
            detalle.append({"revision": nombre, "veredicto": revision["veredicto"], "pasa": respuesta is not None,
                            "texto": respuesta.valor if respuesta else None, "fallas": fallas})
        return {**acumulado.resumen(), "detalle": detalle}

    # --- informe --------------------------------------------------------------------------------
    def imprimir(self, informe):
        w = self.stdout.write
        w("Medición de la IA (ilustrativa: conjuntos escritos por el equipo)\n")
        for parte, datos in informe["reglas"].items():
            w(f"  reglas · {parte}: {datos['aciertos']}/{datos['total']}")
        filas = [("jev", "duracion", informe["jev"])] if "aciertos" in informe.get("jev", {}) else []
        for modelo, partes in informe["modelos"].items():
            filas += [(modelo, parte, datos) for parte, datos in partes.items()]
        for modelo, parte, d in filas:
            w(f"  {modelo} · {parte}: {d['aciertos']}/{d['total']} · {d['llamadas']} llamadas "
              f"({d['fallidas']} fallidas) · mediana {d['segundos_mediana']} s, máx {d['segundos_max']} s · "
              f"fichas {d['fichas_entrada']} entrada + {d['fichas_salida']} salida")
        if "omitido" in informe.get("jev", {}):
            w(f"  jev: {informe['jev']['omitido']}")
