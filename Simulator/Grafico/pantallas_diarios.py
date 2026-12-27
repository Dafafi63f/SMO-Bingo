"""Modos diarios: layout como ConfigModosDiarios del TFG (sin tarjeta)."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Comun.emojis_ui import EMOJI_RUSH_DIA, EMOJI_SEMILLA, etiqueta
from Comun.semillas import (
    etiqueta_fecha_diaria,
    formatear_semilla_diaria,
    semilla_diaria,
)
from Grafico.pantallas import Pantalla, crear_fuentes
from Grafico.tema import (
    ALTO,
    ANCHO,
    COLOR_FONDO,
    COLOR_TEXTO,
    COLOR_TITULO,
    MARGEN,
    Y_INICIO_TITULO,
)
from Grafico.texto import dibujar_texto, dibujar_texto_centro
from Grafico.ui import (
    Boton,
    tooltip_de_botones,
    rect_boton_etiqueta,
    rects_botones_apilados,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

Y_TITULO = Y_INICIO_TITULO
# Como el TFG: título centrado en Y_TITULO; descripciones midtop debajo.
Y_DESC_INICIO = Y_TITULO + 54
GAP_TRAS_DESC = 28
MARGEN_INF = MARGEN

DESCRIPCIONES = (
    "Rush del día: misma semilla hoy para todos (fecha UTC); tablero fijo del día.",
    "Rush aleatorio: semilla nueva cada partida.",
)


class PantallaDiarios(Pantalla):
    """Atajos rápidos: Rush del día y Rush aleatorio (como el TFG)."""

    def titulo_pausa(self) -> str:
        return "Modos diarios"

    def __init__(
        self,
        *,
        al_jugar_diario: Callable[[], None],
        al_jugar_aleatorio: Callable[[], None],
        al_volver: Callable[[], None],
    ) -> None:
        self.fuentes = crear_fuentes()
        self.al_jugar_diario = al_jugar_diario
        self.al_jugar_aleatorio = al_jugar_aleatorio
        self.al_volver = al_volver
        self.fecha = etiqueta_fecha_diaria()
        self.seed_dia = semilla_diaria()

        self._y_desc0 = Y_DESC_INICIO
        self._paso_desc = 22  # ALTURA_LINEA_DESC del TFG
        y_botones = (
            self._y_desc0
            + len(DESCRIPCIONES) * self._paso_desc
            + GAP_TRAS_DESC
        )

        fuente_btn = self.fuentes["menu"]
        etiquetas = [
            etiqueta(f"Rush del día — {self.fecha}", EMOJI_RUSH_DIA),
            etiqueta("Rush aleatorio", EMOJI_SEMILLA),
        ]
        rects = rects_botones_apilados(
            etiquetas,
            fuente_btn,
            x_centro=ANCHO // 2,
            y0=y_botones,
            gap=10,
            ancho_min=460,
            alto_min=48,
        )
        self.boton_diario = Boton(
            etiquetas[0],
            rects[0],
            al_jugar_diario,
            tooltip=(
                f"Semilla {formatear_semilla_diaria(self.seed_dia)} "
                "(misma para todos hoy, UTC)."
            ),
        )
        self.boton_aleatorio = Boton(
            etiquetas[1],
            rects[1],
            al_jugar_aleatorio,
            tooltip="Nueva semilla aleatoria (timer por defecto: 30 min cuenta atrás).",
        )
        etiq_volver = etiqueta("Volver al menú", "↩")
        self.boton_volver = Boton(
            etiq_volver,
            rect_boton_etiqueta(
                etiq_volver,
                fuente_btn,
                y=0,
                x_centro=ANCHO // 2,
                ancho_min=420,
                alto_min=44,
            ),
            al_volver,
            tooltip="Vuelve al menú principal.",
        )
        self.boton_volver.rect.midbottom = (ANCHO // 2, ALTO - MARGEN_INF)

    def _botones(self) -> list[Boton]:
        return [self.boton_diario, self.boton_aleatorio, self.boton_volver]

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if evento.type == pygame.MOUSEMOTION:
            for b in self._botones():
                b.actualizar_hover(evento.pos)
        elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for b in self._botones():
                if b.manejar_click(evento.pos):
                    return
        elif evento.type == pygame.KEYDOWN and evento.key == pygame.K_RETURN:
            self.al_jugar_diario()

    def dibujar(self, superficie: pygame.Surface) -> None:
        superficie.fill(COLOR_FONDO)
        dibujar_texto_centro(
            superficie,
            "Modos diarios",
            (ANCHO // 2, Y_TITULO),
            self.fuentes["titulo"],
            COLOR_TITULO,
            bold=True,
        )
        peq = self.fuentes["peque"]
        for i, texto in enumerate(DESCRIPCIONES):
            dibujar_texto(
                superficie,
                texto,
                peq,
                COLOR_TEXTO,
                midtop=(ANCHO // 2, self._y_desc0 + i * self._paso_desc),
            )
        for b in self._botones():
            b.dibujar(superficie, self.fuentes["menu"])

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones(self._botones())
