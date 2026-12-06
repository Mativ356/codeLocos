"""Genera la tabla diaria de aprobación de una tienda y un día (spec 002, contracts/cli.md).

Uso:
    python generar_tabla.py --tienda <id> --dia <AAAA-MM-DD> --escenario <clave> [--datos <carpeta>] [--salida <carpeta>]
"""
import argparse
import sys
import warnings
from datetime import date, datetime
from pathlib import Path

from produccion.cliente_a import correr_motor, tiendas_muestra
from produccion.exportar import armar_encabezado, exportar
from produccion.nucleo import CLAVES_ESCENARIO
from produccion.tabla import armar_filas, extraer, indice_dia

RAIZ = Path(__file__).resolve().parent


def leer_argumentos(argv):
    p = argparse.ArgumentParser(description='Tabla diaria «¿Cuánto producir mañana?» para una tienda y un día.')
    p.add_argument('--tienda', required=True, type=int, help='id de una de las 40 tiendas de la muestra')
    p.add_argument('--dia', required=True, help='día a producir, del 2024-06-26 al 2024-07-02')
    p.add_argument('--escenario', required=True, help='frutas · panaderia · panaderia-recupera')
    p.add_argument('--datos', default=RAIZ, type=Path, help='carpeta con train.parquet y eval.parquet')
    p.add_argument('--salida', default=Path('salida'), type=Path, help='carpeta donde se escribe la tabla')
    return p.parse_args(argv)


def validar(args) -> date:
    """Revisa el pedido antes de correr el motor (RF-012). Lanza ValueError o FileNotFoundError."""
    try:
        dia = date.fromisoformat(args.dia)
    except ValueError:
        raise ValueError(f'El día «{args.dia}» no tiene el formato AAAA-MM-DD.')
    indice_dia(dia)
    if args.escenario not in CLAVES_ESCENARIO:
        raise ValueError(f'Escenario desconocido «{args.escenario}». Use uno de: {", ".join(CLAVES_ESCENARIO)}.')
    tiendas = tiendas_muestra(args.datos)
    if args.tienda not in tiendas:
        raise ValueError(f'La tienda {args.tienda} no es una de las 40 tiendas de la muestra: '
                         f'{", ".join(map(str, tiendas))}.')
    return dia


def main(argv=None) -> int:
    args = leer_argumentos(argv)
    try:
        dia = validar(args)
    except (ValueError, FileNotFoundError) as e:
        print(f'No se generó la tabla. {e}', file=sys.stderr)
        return 1

    print('Corriendo el motor (cerca de un minuto)...')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)      # el notebook también los silencia
        corrida = correr_motor(args.datos)
        resultados = extraer(corrida, args.tienda, dia, args.escenario)
    filas = armar_filas(resultados, args.escenario)
    encabezado = armar_encabezado(args.tienda, dia, args.escenario, datetime.now())
    ruta = exportar(filas, encabezado, args.salida, args.tienda, dia)

    print(f'Tabla escrita en {ruta}')
    print(f'Filas: {len(filas)}')
    print(f'Por encargo: {sum(f["Por encargo"] == "sí" for f in filas)}')
    print(f'Con problema de datos: {sum(bool(f["Problema de datos"]) for f in filas)}')
    print(f'Con historia insuficiente: {sum(f["Origen de la sugerencia"] == "historia insuficiente" for f in filas)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
