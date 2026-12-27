#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Limpieza y plantillas de ``Simulator/Data/`` (análogo a ``persistencia`` del TFG).

La UI del simulador y el CLI ``utilidades.py`` de la raíz del repo deben
usar este módulo; no duplicar la lógica de borrado/generación.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from Comun.feedback import escribir_plantilla_creador_privado
from Comun.historial import vaciar_historial as _vaciar_historial_fichero
from Comun.rutas import (
    dir_datos,
    resolver_dir_feedback,
    ruta_estadisticas,
    ruta_historial,
    ruta_preferencias,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

__all__ = [
    "ResumenBorrado",
    "borrar_txt_feedback",
    "generar_plantilla_smtp",
    "limpiar_datos_jugador",
    "vaciar_estadisticas_locales",
    "vaciar_historial_local",
    "vaciar_preferencias_locales",
]

_FICHERO_CREADOR_PRIVADO = "creador_privado.json"


def _repo_root() -> Path:
    # Comun/ -> Simulator/ -> repo
    return Path(__file__).resolve().parents[2]


@dataclass
class ResumenBorrado:
    borrados: int = 0
    errores: int = 0
    detalle: list[str] = field(default_factory=list)


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(_repo_root()))
    except ValueError:
        return str(path)


def _borrar_path(path: Path, resumen: ResumenBorrado) -> None:
    try:
        if path.is_file():
            path.unlink()
            resumen.borrados += 1
            resumen.detalle.append(f"- {_rel(path)}")
        elif path.is_dir():
            shutil.rmtree(path)
            resumen.borrados += 1
            resumen.detalle.append(f"- {_rel(path)}/")
    except OSError as exc:
        resumen.errores += 1
        resumen.detalle.append(f"! {path}: {exc}")


def _listar_txt_feedback() -> list[Path]:
    carpeta = resolver_dir_feedback()
    return sorted(p for p in carpeta.glob("feedback_*.txt") if p.is_file())


def _listar_txt_informes() -> list[Path]:
    carpeta = dir_datos()
    return sorted(p for p in carpeta.glob("informe_*.txt") if p.is_file())


def borrar_txt_feedback() -> ResumenBorrado:
    """Elimina ``informe_*.txt`` y ``feedback_*.txt`` (como el TFG)."""
    resumen = ResumenBorrado()
    for path in _listar_txt_informes() + _listar_txt_feedback():
        _borrar_path(path, resumen)
    return resumen


def vaciar_preferencias_locales() -> ResumenBorrado:
    """Borra ``preferencias.json``; el juego las crea de cero al guardar."""
    resumen = ResumenBorrado()
    _borrar_path(ruta_preferencias(), resumen)
    return resumen


def vaciar_historial_local() -> ResumenBorrado:
    """Borra ``historial.json``; el juego lo crea de cero al terminar partidas."""
    resumen = ResumenBorrado()
    ruta = ruta_historial()
    if ruta.is_file():
        try:
            _vaciar_historial_fichero()
            resumen.borrados += 1
            resumen.detalle.append(f"- {_rel(ruta)}")
        except OSError as exc:
            resumen.errores += 1
            resumen.detalle.append(f"! {ruta}: {exc}")
    return resumen


def vaciar_estadisticas_locales() -> ResumenBorrado:
    """Borra ``estadisticas_jugador.json``; se recrea al cerrar partidas."""
    resumen = ResumenBorrado()
    ruta = ruta_estadisticas()
    if ruta.is_file():
        try:
            from Comun.estadisticas import vaciar_estadisticas

            vaciar_estadisticas()
            resumen.borrados += 1
            resumen.detalle.append(f"- {_rel(ruta)}")
        except OSError as exc:
            resumen.errores += 1
            resumen.detalle.append(f"! {ruta}: {exc}")
    return resumen


def limpiar_datos_jugador() -> ResumenBorrado:
    """
    Borra lo regenerable en ``Data/`` (informes, historial, prefs, stats).

    Nunca borra ni modifica ``creador_privado.json`` (SMTP).
    """
    resumen = ResumenBorrado()
    data = dir_datos()
    for path in sorted(data.iterdir(), key=lambda p: p.name.lower()):
        if path.name == _FICHERO_CREADOR_PRIVADO:
            continue
        _borrar_path(path, resumen)
    return resumen


def generar_plantilla_smtp() -> Path:
    """Crea ``creador_privado.json`` solo si no existe (nunca sobrescribe)."""
    return escribir_plantilla_creador_privado()
