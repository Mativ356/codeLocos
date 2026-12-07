#!/usr/bin/env python
"""Comandos de Django para el backend de Justo.

Agrega la raíz del repositorio a `sys.path` para importar el motor (`produccion/`) sin copiarlo.
`backend/` no lleva `__init__.py`, así que `python -m unittest` desde la raíz no entra aquí.
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def main():
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "justo.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
