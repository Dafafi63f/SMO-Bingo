"""Helpers para tests del Simulador Rush (path + pygame opcional)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from propia_cache import registrar_modulo

registrar_modulo(__file__)

_ROOT = Path(__file__).resolve().parents[1]
_SIM = _ROOT / "Simulator"


def ensure_simulator_path() -> Path:
    """Añade ``Simulator/`` al ``sys.path`` (imports ``Comun`` / ``Grafico``)."""
    ruta = str(_SIM)
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    return _SIM


def pygame_disponible() -> bool:
    try:
        import pygame  # noqa: F401
    except ImportError:
        return False
    return True


def preparar_pygame_dummy() -> None:
    """Inicializa pygame con driver dummy (CI / headless)."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame

    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((960, 720))
