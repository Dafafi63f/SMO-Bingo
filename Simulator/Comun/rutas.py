"""Rutas de datos locales del simulador (todo en Data/, sin subcarpetas)."""

from __future__ import annotations

from pathlib import Path

from propia_cache import registrar_modulo

registrar_modulo(__file__)

_FICHERO_CREADOR_PRIVADO = "creador_privado.json"
_FICHERO_PREFERENCIAS = "preferencias.json"
_FICHERO_HISTORIAL = "historial.json"
_FICHERO_ESTADISTICAS = "estadisticas_jugador.json"


def _raiz_simulador() -> Path:
    return Path(__file__).resolve().parents[1]


def dir_datos() -> Path:
    """Carpeta plana de datos del jugador: Simulator/Data/."""
    ruta = _raiz_simulador() / "Data"
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def etiqueta_dir_datos_jugador() -> str:
    return "Simulator/Data"


def ruta_preferencias() -> Path:
    return dir_datos() / _FICHERO_PREFERENCIAS


def ruta_historial() -> Path:
    return dir_datos() / _FICHERO_HISTORIAL


def ruta_estadisticas() -> Path:
    return dir_datos() / _FICHERO_ESTADISTICAS


def resolver_config_creador_privado() -> Path | None:
    canonico = dir_datos() / _FICHERO_CREADOR_PRIVADO
    return canonico if canonico.is_file() else None


def resolver_ruta_creador_privado_defecto() -> Path:
    existente = resolver_config_creador_privado()
    if existente is not None:
        return existente
    return dir_datos() / _FICHERO_CREADOR_PRIVADO


def resolver_dir_feedback() -> Path:
    return dir_datos()


def ruta_feedback_para_usuario(archivo: Path) -> str:
    return f"{etiqueta_dir_datos_jugador()}/{archivo.name}"
