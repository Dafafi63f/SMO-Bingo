#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulador Rush (prototipo) — Super Mario Odyssey / lockout.live.

Arquitectura inspirada en el pygame del TFG (Escape Room):
  Comun/  → dominio (Combined, generación, partida)
  Grafico/ → UI pygame

Uso:
  pip install -r Simulator/requirements.txt
  python Simulator/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_SIM = Path(__file__).resolve().parent
_FILES = _SIM.parent / "Files"
if str(_SIM) not in sys.path:
    sys.path.insert(0, str(_SIM))
if str(_FILES) not in sys.path:
    sys.path.insert(0, str(_FILES))

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def main() -> None:
    try:
        import pygame  # noqa: F401
    except ImportError:
        print("Falta pygame. Instálalo con:")
        print("  pip install -r Simulator/requirements.txt")
        return

    from Comun.goals import cargar_combined
    from Grafico.app import Aplicacion

    try:
        combined = cargar_combined()
    except FileNotFoundError as e:
        print(str(e))
        return

    Aplicacion(combined).ejecutar()


if __name__ == "__main__":
    main()
