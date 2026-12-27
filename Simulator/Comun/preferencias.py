"""Preferencias locales de interfaz (como preferencias_grafico del TFG).

Solo lo de Opciones: nombre, tooltips, emojis, informes .txt.
Timer / duración de partida son ajustes de menú por run, no se persisten.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from Comun.rutas import ruta_preferencias

from propia_cache import registrar_modulo

registrar_modulo(__file__)

NOMBRE_DEFECTO = "Anonimo"
DURACION_MIN_MIN = 5
DURACION_MIN_MAX = 120
DURACION_MIN_DEFECTO = 30

ModoTimer = Literal["countdown", "countup"]
MODO_TIMER_DEFECTO: ModoTimer = "countdown"


def _ruta_preferencias() -> Path:
    return ruta_preferencias()


def nombre_efectivo(texto: str) -> str:
    limpio = (texto or "").strip()
    return limpio or NOMBRE_DEFECTO


def es_anonimo(nombre: str) -> bool:
    return nombre_efectivo(nombre) == NOMBRE_DEFECTO


def clamp_duracion_min(minutos: int) -> int:
    return max(DURACION_MIN_MIN, min(DURACION_MIN_MAX, int(minutos)))


@dataclass
class Preferencias:
    nombre_jugador: str = ""
    mostrar_tooltips: bool = True
    mostrar_emojis: bool = True
    guardar_informes_txt: bool = False


def cargar_preferencias() -> Preferencias:
    ruta = _ruta_preferencias()
    if not ruta.is_file():
        return Preferencias()
    try:
        data = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return Preferencias()
    if not isinstance(data, dict):
        return Preferencias()
    return Preferencias(
        nombre_jugador=str(data.get("nombre_jugador") or ""),
        mostrar_tooltips=bool(data.get("mostrar_tooltips", True)),
        mostrar_emojis=bool(data.get("mostrar_emojis", True)),
        guardar_informes_txt=bool(data.get("guardar_informes_txt", False)),
    )


def guardar_preferencias(prefs: Preferencias) -> None:
    ruta = _ruta_preferencias()
    payload = {
        "nombre_jugador": prefs.nombre_jugador.strip(),
        "mostrar_tooltips": prefs.mostrar_tooltips,
        "mostrar_emojis": prefs.mostrar_emojis,
        "guardar_informes_txt": prefs.guardar_informes_txt,
    }
    ruta.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def nombre_inicial() -> str:
    """Nombre guardado para pre-rellenar (vacío si es el anónimo por defecto)."""
    raw = (cargar_preferencias().nombre_jugador or "").strip()
    if not raw or raw == NOMBRE_DEFECTO:
        return ""
    return raw


def tooltips_habilitados() -> bool:
    return cargar_preferencias().mostrar_tooltips


def emojis_habilitados() -> bool:
    return cargar_preferencias().mostrar_emojis


def guardar_informes_txt_habilitados() -> bool:
    return cargar_preferencias().guardar_informes_txt


def ciclar_tooltips(activo: bool) -> bool:
    return not activo


def ciclar_emojis(activo: bool) -> bool:
    return not activo


def ciclar_guardar_informes(activo: bool) -> bool:
    return not activo
