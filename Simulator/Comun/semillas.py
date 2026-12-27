"""Semillas del simulador (partida diaria / aleatoria Rush)."""

from __future__ import annotations

import secrets
from datetime import date, datetime, timezone

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def semilla_diaria(d: date | None = None) -> int:
    """Entero estable por día civil (UTC), formato DDMMYYYY (p. ej. 14092026)."""
    dia = d or datetime.now(timezone.utc).date()
    return int(dia.strftime("%d%m%Y"))


def semilla_partida_aleatoria() -> int:
    """Semilla de 8 dígitos (1..99999999), como en el TFG."""
    return secrets.randbelow(99_999_999) + 1


def formatear_semilla_diaria(semilla: int) -> str:
    return f"{semilla:08d}"


def etiqueta_fecha_diaria(d: date | None = None) -> str:
    dia = d or datetime.now(timezone.utc).date()
    return dia.strftime("%d/%m/%Y")
