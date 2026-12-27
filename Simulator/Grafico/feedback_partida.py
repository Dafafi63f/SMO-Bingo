"""Feedback tras responder: espera automática (como el TFG), clic/Enter salta."""

from __future__ import annotations

import time

import pygame

from Grafico.tema import ANCHO, COLOR_ERROR, COLOR_OK, COLOR_TEXTO_PANEL
from Grafico.texto import dibujar_texto

from propia_cache import registrar_modulo

registrar_modulo(__file__)

SEGUNDOS_FEEDBACK_ACIERTO = 1.6
SEGUNDOS_FEEDBACK_FALLO = 2.2

_TECLAS_SALTAR_ESPERA = (
    pygame.K_RETURN,
    pygame.K_SPACE,
    pygame.K_KP_ENTER,
)


def marcar_inicio_feedback() -> float:
    return time.monotonic()


def segundos_espera_feedback(*, acierto: bool) -> float:
    return SEGUNDOS_FEEDBACK_ACIERTO if acierto else SEGUNDOS_FEEDBACK_FALLO


def feedback_debe_avanzar(inicio_feedback: float, *, acierto: bool) -> bool:
    return (time.monotonic() - inicio_feedback) >= segundos_espera_feedback(
        acierto=acierto
    )


def evento_salta_espera(evento: pygame.event.Event) -> bool:
    """Enter / Espacio / clic izquierdo → saltar la espera del feedback."""
    if evento.type == pygame.KEYDOWN and evento.key in _TECLAS_SALTAR_ESPERA:
        return True
    return evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1


# Compat tests / callers antiguos.
def evento_confirma_avance(evento: pygame.event.Event) -> bool:
    return evento_salta_espera(evento)


def marcar_botones_tras_respuesta(
    botones: list,
    *,
    letras_correctas: tuple[str, ...] | str,
    letra_elegida: str,
    acierto: bool,
) -> None:
    if isinstance(letras_correctas, str):
        buenas = frozenset({letras_correctas})
    else:
        buenas = frozenset(letras_correctas)
    for boton in botones:
        boton.activo = False
        boton.marcar_correcta = False
        boton.marcar_incorrecta = False
        if boton.letra in buenas:
            boton.marcar_correcta = True
        elif boton.letra == letra_elegida and not acierto:
            boton.marcar_incorrecta = True


def dibujar_mensaje_feedback(
    superficie: pygame.Surface,
    fuente: pygame.font.Font,
    *,
    acierto: bool,
    y: int,
    fuente_pista: pygame.font.Font | None = None,
) -> None:
    texto = "¡Correcto!" if acierto else "Incorrecto"
    color = COLOR_OK if acierto else COLOR_ERROR
    dibujar_texto(
        superficie,
        texto,
        fuente,
        color,
        midtop=(ANCHO // 2, y),
    )
    pista = fuente_pista or fuente
    dibujar_texto(
        superficie,
        "Enter / Espacio / clic para saltar",
        pista,
        COLOR_TEXTO_PANEL,
        midtop=(ANCHO // 2, y + 36),
    )
