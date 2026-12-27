"""Etiquetas de interfaz: emojis opcionales y abreviaturas de goals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from Comun.preferencias import emojis_habilitados

from propia_cache import registrar_modulo

registrar_modulo(__file__)

PosicionEmoji = Literal["inicio", "fin", "simetrico"]


@dataclass(frozen=True)
class EmojiPar:
    grafico: str
    alterno: str = ""

    def elegir(self) -> str:
        return self.grafico


def _p(grafico: str, alterno: str | None = None) -> EmojiPar:
    return EmojiPar(grafico, alterno if alterno is not None else grafico)


# Preferir glifos simples que Segoe UI Emoji suele pintar bien.
EMOJI_PAUSA = _p("⏸")
EMOJI_OPCIONES = _p("⚙")
EMOJI_JUGAR = _p("▶")
EMOJI_SALIR = _p("🚪")
EMOJI_CONTINUAR = _p("▶")
EMOJI_MENU = _p("🏠")
EMOJI_SKIP = _p("⏩")
EMOJI_ABANDONAR = _p("🛑")
# Mapa / cambio de vista: 🔄 (conmutar). Glifo mapa legacy: 🗺️.
EMOJI_MAPA = _p("🗺️")
EMOJI_CAMBIO_VISTA = _p("🔄")
EMOJI_LISTO = _p("✅")
EMOJI_NOMBRE = _p("👤")
EMOJI_SEMILLA = _p("🎲")
EMOJI_TIMER = _p("⏱")
EMOJI_DURACION = _p("⏳")
EMOJI_TOOLTIPS = _p("💬")
EMOJI_EMOJIS = _p("✨")
EMOJI_RUSH_DIA = _p("📅")  # modos diarios / rush del día (como la barra)


# Familias con versión de reino en el enunciado Y global homónima:
# no quitar el reino del texto (Sand GP ≠ GP global).
_FAMILIAS_CON_GLOBAL = (
    "Ground Pound",
)


def texto_goal_ui(texto: str, *, kingdom: str = "") -> str:
    """Acorta etiquetas del mapa (celdas estrechas; evitar …).

    Solo vista mapa: Ground Pound → GP; Regional Coin(s) → Regional/Regionals;
    Pixel Cat Marios/Peaches → Marios/Peaches; (No Time Travel) → NTT;
    Destructible Block → Block; Koopa Trace-Walking → Koopa. Si ``kingdom``
    está (ya sale arriba), se quita del texto salvo familias con enunciado de
    reino y global homónima (p. ej. Sand GP). Cartas = enunciado completo.
    """
    import re

    crudo = (texto or "").strip()
    if not crudo:
        return crudo
    mantener_reino = any(f in crudo for f in _FAMILIAS_CON_GLOBAL)
    t = crudo.replace("Ground Pound", "GP")
    t = t.replace(" Regional Coins", " Regionals")
    t = t.replace(" Regional Coin", " Regional")
    t = t.replace("Pixel Cat Marios/Peaches", "Marios/Peaches")
    t = t.replace("(No Time Travel)", "NTT")
    t = t.replace("Destructible Block", "Block")
    t = t.replace("Koopa Trace-Walking", "Koopa")
    slug = (kingdom or "").strip().lower()
    if slug and not mantener_reino:
        from Comun.rush_hub import nombre_reino

        label = nombre_reino(slug).replace(" Kingdom", "").replace("'s", "")
        if label and label not in {"—", "-"}:
            t = re.sub(
                rf"(^|\s){re.escape(label)}\b\s*",
                r"\1",
                t,
                count=1,
                flags=re.IGNORECASE,
            ).strip()
            t = re.sub(r"\s+", " ", t)
    return t


def con_emoji(
    texto: str,
    emoji: str | EmojiPar,
    *,
    usar_emojis: bool | None = None,
    posicion: PosicionEmoji = "inicio",
) -> str:
    texto = texto.strip()
    if usar_emojis is None:
        usar_emojis = emojis_habilitados()
    simbolo = emoji.elegir() if isinstance(emoji, EmojiPar) else emoji
    if not usar_emojis or not simbolo:
        return texto
    if posicion == "simetrico":
        return f"{simbolo} {texto} {simbolo}"
    if posicion == "fin":
        return f"{texto} {simbolo}"
    return f"{simbolo} {texto}"


def etiqueta(
    texto: str,
    emoji: str | EmojiPar,
    *,
    usar_emojis: bool | None = None,
    posicion: PosicionEmoji = "inicio",
) -> str:
    return con_emoji(texto, emoji, usar_emojis=usar_emojis, posicion=posicion)


def emoji_icono_barra(tipo: str, *, usar_emojis: bool | None = None) -> str:
    if usar_emojis is None:
        usar_emojis = emojis_habilitados()
    if not usar_emojis:
        return {"pausa": "PA", "opciones": "OP"}.get(tipo, "??")
    if tipo == "pausa":
        return EMOJI_PAUSA.elegir()
    if tipo == "opciones":
        return EMOJI_OPCIONES.elegir()
    return "??"
