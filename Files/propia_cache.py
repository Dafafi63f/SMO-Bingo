"""Cada módulo borra solo el bytecode que genera.

No recorre el repo ni toca caches de otras herramientas (mypy, pytest, …).
"""
from __future__ import annotations

import atexit
from pathlib import Path

_REGISTRADOS: set[Path] = set()


def borrar_bytecode_de(modulo: str | Path) -> None:
    """Borra ``__pycache__/<stem>.*`` de este archivo; quita el dir si queda vacío."""
    propio = Path(modulo).resolve()
    cache = propio.parent / "__pycache__"
    if not cache.is_dir():
        return
    stem = propio.stem
    try:
        entradas = list(cache.iterdir())
    except OSError:
        return
    for pyc in entradas:
        if not pyc.is_file():
            continue
        if pyc.name == f"{stem}.pyc" or pyc.name.startswith(f"{stem}."):
            try:
                pyc.unlink()
            except OSError:
                pass
    try:
        if cache.is_dir() and not any(cache.iterdir()):
            cache.rmdir()
    except OSError:
        pass


def registrar_modulo(modulo: str | Path) -> None:
    """Al salir del proceso, este archivo borra su propio ``.pyc``."""
    propio = Path(modulo).resolve()
    if propio in _REGISTRADOS:
        return
    _REGISTRADOS.add(propio)
    atexit.register(borrar_bytecode_de, propio)


registrar_modulo(__file__)
