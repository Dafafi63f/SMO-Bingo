"""Carga de fuentes (texto, símbolos, emoji) — mismo enfoque que el TFG."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Literal

import pygame

from propia_cache import registrar_modulo

registrar_modulo(__file__)

FamiliaFuente = Literal["texto", "simbolos", "emoji"]

_CACHE: dict[tuple[FamiliaFuente, int, bool], pygame.font.Font] = {}
_RUTAS: dict[FamiliaFuente, Path | None] = {}


def _windir() -> Path:
    return Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"


def _candidatos(familia: FamiliaFuente, bold: bool) -> list[Path]:
    if sys.platform == "win32":
        fonts = _windir()
        if familia == "texto":
            # Misma preferencia que el TFG (Cambria); Segoe infla más get_height().
            if bold:
                return [
                    fonts / "cambriab.ttf",
                    fonts / "cambria.ttc",
                    fonts / "segoeuib.ttf",
                    fonts / "segoeui.ttf",
                    fonts / "arialbd.ttf",
                ]
            return [
                fonts / "cambria.ttc",
                fonts / "segoeui.ttf",
                fonts / "arial.ttf",
            ]
        if familia == "simbolos":
            return [
                fonts / "seguisym.ttf",
                fonts / "segoeuisymbol.ttf",
                fonts / "symbol.ttf",
            ]
        return [
            fonts / "seguiemj.ttf",
            fonts / "segoeuiemoji.ttf",
        ]
    if sys.platform == "darwin":
        if familia == "texto":
            return [
                Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
                Path("/System/Library/Fonts/Helvetica.ttc"),
            ]
        if familia == "simbolos":
            return [Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")]
        return [Path("/System/Library/Fonts/Apple Color Emoji.ttc")]
    # Linux
    if familia == "texto":
        return [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        ]
    if familia == "simbolos":
        return [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    return [
        Path("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"),
        Path("/usr/share/fonts/google-noto-emoji/NotoColorEmoji.ttf"),
    ]


def _resolver(familia: FamiliaFuente, bold: bool = False) -> Path | None:
    if not bold and familia in _RUTAS:
        return _RUTAS[familia]
    for ruta in _candidatos(familia, bold):
        if ruta.is_file():
            if not bold:
                _RUTAS[familia] = ruta
            return ruta
    if not bold:
        _RUTAS[familia] = None
    return None


def crear_fuente(
    tamano: int,
    *,
    familia: FamiliaFuente = "texto",
    bold: bool = False,
) -> pygame.font.Font:
    clave = (familia, tamano, bold)
    if clave in _CACHE:
        return _CACHE[clave]
    ruta = _resolver(familia, bold)
    if ruta is not None:
        fuente = pygame.font.Font(str(ruta), tamano)
    else:
        nombres = {
            "texto": "segoeui,arial,dejavusans",
            "simbolos": "segoeuisymbol,dejavusans",
            "emoji": "segoeuiemoji,notocoloremoji,applecoloremoji",
        }
        fuente = pygame.font.SysFont(nombres[familia], tamano, bold=bold)
    _CACHE[clave] = fuente
    return fuente


def superficie_emoji_valida(surf: pygame.Surface) -> bool:
    """True si no es tofu vacío / casi vacío."""
    if surf.get_width() <= 2 or surf.get_height() <= 2:
        return False
    opacos = 0
    for x in range(0, surf.get_width(), 2):
        for y in range(0, surf.get_height(), 2):
            if surf.get_at((x, y)).a > 10:
                opacos += 1
                if opacos >= 8:
                    return True
    return False


def render_icono_barra(
    fuente_emoji: pygame.font.Font,
    fuente_txt: pygame.font.Font,
    candidatos: tuple[str, ...],
    ascii_fallback: str,
    color: tuple[int, int, int],
    *,
    usar_emoji: bool,
) -> pygame.Surface:
    if usar_emoji:
        for glyph in candidatos:
            try:
                surf = fuente_emoji.render(glyph, True, color)
            except Exception:
                continue
            if superficie_emoji_valida(surf):
                return surf
    return fuente_txt.render(ascii_fallback, True, color)
