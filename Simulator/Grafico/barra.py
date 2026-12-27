"""Barra fija superior — mismo estilo de dibujo que el TFG."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import pygame

from Comun.generador import TOTAL_SETS
from Comun.partida import PartidaRush, formatear_tiempo
from Comun.preferencias import emojis_habilitados
from Grafico.fuentes import crear_fuente, render_icono_barra
from Grafico.tema import (
    ALTO_ICONO_FIJO,
    ANCHO,
    ANCHO_ICONO_FIJO,
    COLOR_AVISO,
    COLOR_TEXTO,
    GAP_ICONOS_FIJOS,
    MARGEN,
    X_ICONOS_FIJOS,
    Y_ICONOS_FIJOS,
    x_min_centro_barra_partida,
)
from Grafico.texto import dibujar_texto
from Grafico.ui import Boton, colores_boton, tooltip_de_botones

from propia_cache import registrar_modulo

registrar_modulo(__file__)

# Misma fila que el TFG: pausa · diarios · info · feedback · opciones.
# Ayuda (A) e historial (H) siguen por teclado / desde info.
TIPOS_BARRA: tuple[str, ...] = (
    "pausa",
    "diarios",
    "info",
    "feedback",
    "opciones",
)

# Altura de la franja de estado (cartas y mapa).
# Iconos + chips · línea seed · separador.
_GAP_TRAS_ICONOS_A_SEED = 4
_GAP_TRAS_SEED_A_LINEA = 6
_ALTO_LINEA_SEED_APROX = 18  # fuente «peque»
ALTURA_BARRA_PARTIDA = (
    Y_ICONOS_FIJOS
    + ALTO_ICONO_FIJO
    + _GAP_TRAS_ICONOS_A_SEED
    + _ALTO_LINEA_SEED_APROX
    + _GAP_TRAS_SEED_A_LINEA
)

# Pista de controles (misma en cartas y mapa).
HINT_CONTROLES_JUGAR = "Clic A/B/C/D · teclado 1–4 · M cambia de vista"
HINT_CONTROLES_FEEDBACK = "Espera… · Enter/Espacio/clic salta · M cambia de vista"


TOOLTIPS_BARRA = {
    "pausa": "Menú de pausa (Esc): continuar, ir al título o salir del juego.",
    "diarios": (
        "Rush del día y rush aleatorio (D). "
        "Semilla diaria (UTC) o nueva cada vez."
    ),
    "info": (
        "Info (I): set Combined y datos del simulador. "
        "A=ayuda H=historial. Borrado local desde Opciones (O)."
    ),
    "feedback": "Formulario rápido de avisos al creador (F).",
    "opciones": (
        "Opciones globales (O): nombre por defecto, ayudas al ratón, "
        "emojis y borrado de datos locales."
    ),
}

TOOLTIP_DURANTE_PARTIDA = (
    "No disponible durante la partida. Usa pausa (Esc) y luego D, A, H, I, F u O."
)
TOOLTIP_DURANTE_PAUSA = (
    "Cierra la pausa con Continuar, F (feedback) o Esc."
)
TOOLTIP_DURANTE_OPCIONES = "Cierra opciones con Listo, Esc (pausa) u O."
TOOLTIP_DURANTE_PANEL = "Cierra el panel (Cerrar / mismo icono) para usar este icono."

_ICONOS_EMOJI = {
    "pausa": ("⏯", "⏸"),
    "diarios": ("📅",),
    "info": ("ℹ", "ℹ️"),
    "feedback": ("📣",),
    "opciones": ("⚙", "⚙️"),
}
_ICONOS_ASCII = {
    "pausa": "PA",
    "diarios": "DI",
    "info": "IN",
    "feedback": "FB",
    "opciones": "OP",
}


def crear_botones_iconos_fijos(
    handlers: dict[str, Callable[[], None]] | None = None,
) -> list[tuple[Boton, str]]:
    hdl = handlers or {}
    out: list[tuple[Boton, str]] = []
    x = X_ICONOS_FIJOS
    for tipo in TIPOS_BARRA:
        boton = Boton(
            "",
            pygame.Rect(x, Y_ICONOS_FIJOS, ANCHO_ICONO_FIJO, ALTO_ICONO_FIJO),
            hdl.get(tipo),
            tooltip=TOOLTIPS_BARRA[tipo],
            mostrar_texto=False,
        )
        out.append((boton, tipo))
        x += ANCHO_ICONO_FIJO + GAP_ICONOS_FIJOS
    return out


def refrescar_etiquetas_barra(botones: list[tuple[Boton, str]]) -> None:
    return None


def _dibujar_fallback_vectorial(
    superficie: pygame.Surface,
    tipo: str,
    chip: pygame.Rect,
    color: tuple[int, int, int],
) -> None:
    if tipo == "pausa":
        bar_w = max(3, chip.width // 8)
        bar_h = chip.height // 2
        cx = chip.centerx
        y = chip.centery - bar_h // 2
        pygame.draw.rect(
            superficie, color, pygame.Rect(cx - bar_w - 3, y, bar_w, bar_h), border_radius=2
        )
        pygame.draw.rect(
            superficie, color, pygame.Rect(cx + 3, y, bar_w, bar_h), border_radius=2
        )
        return
    if tipo == "opciones":
        cx, cy = chip.center
        r = max(6, min(chip.width, chip.height) // 4)
        pygame.draw.circle(superficie, color, (cx, cy), r, width=2)
        for i in range(8):
            ang = i * math.pi / 4
            pygame.draw.circle(
                superficie,
                color,
                (cx + int((r + 2) * math.cos(ang)), cy + int((r + 2) * math.sin(ang))),
                2,
            )
        return
    if tipo == "diarios":
        # Calendario simple
        pygame.draw.rect(
            superficie,
            color,
            pygame.Rect(chip.x + 8, chip.y + 8, chip.width - 16, chip.height - 14),
            width=2,
            border_radius=3,
        )
        pygame.draw.line(
            superficie, color, (chip.x + 8, chip.y + 14), (chip.right - 8, chip.y + 14), 2
        )
        return
    if tipo == "feedback":
        # Megáfono / bocadillo
        pygame.draw.polygon(
            superficie,
            color,
            [
                (chip.x + 10, chip.centery),
                (chip.centerx - 2, chip.y + 10),
                (chip.centerx - 2, chip.bottom - 10),
            ],
            width=2,
        )
        pygame.draw.circle(superficie, color, (chip.centerx + 4, chip.centery), 6, width=2)
        return
    # info
    cx, cy = chip.center
    r = max(8, min(chip.width, chip.height) // 3)
    pygame.draw.circle(superficie, color, (cx, cy), r, width=2)
    fuente = crear_fuente(max(14, r), familia="texto", bold=True)
    i_surf = fuente.render("i", True, color)
    superficie.blit(i_surf, i_surf.get_rect(center=(cx, cy)))


def dibujar_icono_fijo(
    superficie: pygame.Surface,
    fuente: pygame.font.Font,
    boton: Boton,
    tipo: str,
) -> None:
    fondo, color_icono, borde = colores_boton(activo=boton.activo, hover=boton.hover)
    pygame.draw.rect(superficie, fondo, boton.rect, border_radius=8)
    pygame.draw.rect(superficie, borde, boton.rect, width=2, border_radius=8)

    chip = boton.rect.inflate(-8, -6)
    if emojis_habilitados():
        icon = render_icono_barra(
            crear_fuente(max(16, fuente.get_height()), familia="emoji"),
            fuente,
            _ICONOS_EMOJI.get(tipo, ()),
            _ICONOS_ASCII[tipo],
            color_icono,
            usar_emoji=True,
        )
        if icon.get_width() > 20:
            superficie.blit(icon, icon.get_rect(center=chip.center))
            return
    _dibujar_fallback_vectorial(superficie, tipo, chip, color_icono)


def tooltip_barra(
    botones: list[tuple[Boton, str]],
) -> tuple[pygame.Rect, str] | None:
    return tooltip_de_botones([b for b, _ in botones])


def chips_estado_partida(
    partida: PartidaRush,
) -> list[tuple[tuple[str, ...], str, str, tuple[int, int, int]]]:
    """Chips compartidos cartas/mapa: timer · OK · set · skips."""
    t = partida.tiempo_mostrar()
    if partida.modo_timer == "countdown":
        candid_t: tuple[str, ...] = ("⏰", "⏳", "⌚")
        ascii_t = "T·"
        color_t = COLOR_AVISO if t < 60 else COLOR_TEXTO
    else:
        candid_t = ("⏱️", "⏱", "⌚")
        ascii_t = "P·"
        color_t = COLOR_TEXTO
    return [
        (candid_t, ascii_t, formatear_tiempo(t), color_t),
        (("✅", "✔"), "OK", str(partida.completados), COLOR_TEXTO),
        (
            ("📝", "📋"),
            "S·",
            f"{min(partida.set_actual + 1, TOTAL_SETS)}/{TOTAL_SETS}",
            COLOR_TEXTO,
        ),
        (("⏩", "⏭"), "K·", str(partida.skips), COLOR_TEXTO),
    ]


def dibujar_barra_estado_partida(
    superficie: pygame.Surface,
    fuentes: dict[str, pygame.font.Font],
    partida: PartidaRush,
    botones_derecha: Sequence[Boton],
) -> None:
    """Misma franja superior en vista cartas y vista mapa."""
    x_min = x_min_centro_barra_partida()
    x_max = botones_derecha[0].rect.x - 12 if botones_derecha else ANCHO - MARGEN
    chips = chips_estado_partida(partida)
    fuente = fuentes["peque"]
    fuente_emoji = crear_fuente(max(16, fuente.get_height() + 2), familia="emoji")
    gap_icono = 4
    gap_chips = 10
    usar_emoji = emojis_habilitados()

    anchos: list[int] = []
    iconos: list[pygame.Surface] = []
    textos: list[pygame.Surface] = []
    for candid, ascii_fb, texto, color in chips:
        icon = render_icono_barra(
            fuente_emoji,
            fuente,
            candid,
            ascii_fb,
            color,
            usar_emoji=usar_emoji,
        )
        txt = fuente.render(texto, True, color)
        iconos.append(icon)
        textos.append(txt)
        anchos.append(icon.get_width() + gap_icono + txt.get_width())

    total = sum(anchos) + gap_chips * max(0, len(chips) - 1)
    ancho_zona = max(80, x_max - x_min)
    x = x_min + max(0, (ancho_zona - total) // 2)
    y = Y_ICONOS_FIJOS + max(0, (ALTO_ICONO_FIJO - fuente.get_height()) // 2)
    for i, w in enumerate(anchos):
        if x + w > x_max:
            break
        icon, txt = iconos[i], textos[i]
        ey = y + max(0, (fuente.get_height() - icon.get_height()) // 2)
        superficie.blit(icon, (x, ey))
        superficie.blit(txt, (x + icon.get_width() + gap_icono, y))
        x += w + gap_chips

    if partida.nombre_jugador and partida.nombre_jugador != "Anonimo":
        meta = f"{partida.nombre_jugador}  ·  seed {partida.tablero.seed}"
    else:
        meta = f"seed {partida.tablero.seed}"
    y_seed = Y_ICONOS_FIJOS + ALTO_ICONO_FIJO + _GAP_TRAS_ICONOS_A_SEED
    dibujar_texto(
        superficie,
        meta,
        fuente,
        COLOR_TEXTO,
        midtop=(ANCHO // 2, y_seed),
    )
    y_linea = y_seed + fuente.get_height() + _GAP_TRAS_SEED_A_LINEA
    # Separador visible sobre el azul de fondo (antes casi se perdía).
    pygame.draw.line(
        superficie,
        (120, 160, 210),
        (MARGEN, y_linea),
        (ANCHO - MARGEN, y_linea),
        2,
    )
    for b in botones_derecha:
        b.dibujar(superficie, fuente)


def dibujar_hint_controles(
    superficie: pygame.Surface,
    fuente: pygame.font.Font,
    *,
    en_feedback: bool = False,
    extra: str = "",
) -> None:
    """Pista inferior compartida (cartas y mapa); anclada al margen inferior."""
    from Grafico.tema import ALTO, MARGEN

    hint = HINT_CONTROLES_FEEDBACK if en_feedback else HINT_CONTROLES_JUGAR
    if extra:
        hint = f"{hint} · {extra}"
    # midtop: el baseline inferior del texto queda en ALTO - MARGEN.
    y_top = ALTO - MARGEN - fuente.get_height()
    dibujar_texto(
        superficie,
        hint,
        fuente,
        COLOR_TEXTO,
        midtop=(ANCHO // 2, y_top),
    )
