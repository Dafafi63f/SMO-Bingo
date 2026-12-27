"""Constantes visuales alineadas con el TFG / Escape Room."""

from __future__ import annotations

from propia_cache import registrar_modulo

registrar_modulo(__file__)

ANCHO = 960
ALTO = 720
FPS = 60
TITULO_VENTANA = "SMO Bingo — Simulador Rush"

# Margen global: nada puede quedar más cerca de los bordes de la ventana.
MARGEN = 40

# Barra fija superior (5 iconos). Origen = margen global.
X_ICONOS_FIJOS = MARGEN
Y_ICONOS_FIJOS = MARGEN
GAP_ICONOS_FIJOS = 10
ANCHO_ICONO_FIJO = 44
ALTO_ICONO_FIJO = 36
NUM_ICONOS_FIJOS = 5
_GAP_PANEL_DEBAJO_ICONOS = 16
# Reserva bajo el contenido para la pista de controles (misma en cartas/mapa).
ALTO_RESERVA_PISTA = 28
Y_INICIO_TITULO = Y_ICONOS_FIJOS + ALTO_ICONO_FIJO + 28

# Aire vertical entre título y bloque siguiente (menús / diarios / overlays).
GAP_TITULO_A_CONTENIDO = 20
GAP_ENTRE_LINEAS_TEXTO = 10


def x_izq() -> int:
    return MARGEN


def x_der() -> int:
    return ANCHO - MARGEN


def y_sup() -> int:
    return MARGEN


def y_inf() -> int:
    """Borde inferior usable (incluye zona de pista)."""
    return ALTO - MARGEN


def y_inf_panel(*, con_pista: bool = True) -> int:
    """Y inferior de paneles de contenido (deja hueco a la pista si hace falta)."""
    if con_pista:
        return ALTO - MARGEN - ALTO_RESERVA_PISTA
    return ALTO - MARGEN


def zona_segura_panel_modal() -> tuple[int, int]:
    """(y_superior, y_inferior) del área de paneles (respeta MARGEN + pista)."""
    y_superior = Y_ICONOS_FIJOS + ALTO_ICONO_FIJO + _GAP_PANEL_DEBAJO_ICONOS
    y_inferior = y_inf_panel(con_pista=True)
    return y_superior, y_inferior


# Paleta del juego base.
COLOR_FONDO = (32, 72, 140)
COLOR_TITULO = (255, 255, 255)
COLOR_TEXTO = (220, 232, 248)
COLOR_AVISO = (255, 196, 96)
COLOR_OK = (72, 180, 120)
COLOR_ERROR = (220, 90, 90)
# Fondos de opción tras responder (como el TFG).
COLOR_OK_FONDO = (32, 72, 52)
COLOR_ERROR_FONDO = (88, 36, 36)
COLOR_PANEL = (26, 58, 110)
COLOR_TEXTO_PANEL = (170, 190, 220)
COLOR_ACENTO = (70, 130, 210)

COLOR_BOTON = (255, 255, 255)
COLOR_BOTON_HOVER = (245, 247, 250)
COLOR_BOTON_BORDE = (180, 190, 205)
COLOR_BOTON_TEXTO = (25, 25, 30)
COLOR_BOTON_INACTIVO = (40, 40, 40)
COLOR_BOTON_INACTIVO_TEXTO = (120, 120, 120)
COLOR_BOTON_INACTIVO_BORDE = (70, 70, 70)

COLOR_CARTA_TEXTO = (40, 52, 72)
COLOR_CARTA_SUBTEXTO = (75, 90, 115)
COLOR_CAMPO_FONDO = (24, 36, 58)
COLOR_CAMPO_ACTIVO = (36, 54, 86)
COLOR_BARRA_FONDO = (40, 56, 80)
COLOR_ETIQUETA_PANEL = (70, 80, 95)
ALPHA_OVERLAY = 170

COLOR_TOOLTIP_FONDO = (16, 32, 58, 252)
COLOR_TOOLTIP_BORDE = (160, 195, 240)
COLOR_TOOLTIP_TEXTO = (248, 252, 255)
ANCHO_MAX_TOOLTIP = 280
MARGEN_TOOLTIP = 10

_GAP_TRAS_ICONOS_FIJOS = 20
_MARGEN_EXTRA_BARRA_PARTIDA = 8


def borde_derecho_iconos_fijos() -> int:
    return (
        X_ICONOS_FIJOS
        + NUM_ICONOS_FIJOS * ANCHO_ICONO_FIJO
        + max(0, NUM_ICONOS_FIJOS - 1) * GAP_ICONOS_FIJOS
    )


def x_min_centro_barra_partida() -> int:
    """Inicio de la zona central de la barra de partida (sin solapar iconos)."""
    return borde_derecho_iconos_fijos() + _GAP_TRAS_ICONOS_FIJOS + _MARGEN_EXTRA_BARRA_PARTIDA
