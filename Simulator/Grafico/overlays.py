"""Overlays de pausa, paneles e import de opciones (TFG)."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Comun.emojis_ui import (
    EMOJI_CONTINUAR,
    EMOJI_MENU,
    EMOJI_SALIR,
    etiqueta,
)
from Grafico.menu_opciones import OverlayOpciones
from Grafico.mapa import PantallaMapa, overlay_mapa
from Grafico.tema import (
    ANCHO,
    COLOR_BOTON,
    COLOR_CARTA_SUBTEXTO,
    COLOR_CARTA_TEXTO,
    COLOR_ETIQUETA_PANEL,
    MARGEN,
    zona_segura_panel_modal,
)
from Grafico.texto import dibujar_texto, dibujar_texto_centro
from Grafico.ui import (
    Boton,
    dibujar_overlay,
    dibujar_panel,
    tooltip_de_botones,
    rect_boton_etiqueta,
    rects_botones_apilados,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

__all__ = [
    "OverlayOpciones",
    "OverlayPanel",
    "OverlayPausa",
    "PantallaMapa",
    "overlay_ayuda",
    "overlay_historial",
    "overlay_info",
    "overlay_mapa",
]


class OverlayPanel:
    """Panel informativo (ayuda / historial / info) con scroll de rueda (TFG)."""

    _PASO_RUEDA = 24
    _HINT_SCROLL = "Rueda del ratón para desplazarte"

    def __init__(
        self,
        fuentes: dict[str, pygame.font.Font],
        *,
        titulo: str,
        lineas: list[str],
        on_cerrar: Callable[[], None],
    ) -> None:
        self.fuentes = fuentes
        self.titulo = titulo
        self.lineas = lineas
        self.on_cerrar = on_cerrar
        self.scroll = 0
        y_sup, y_inf = zona_segura_panel_modal()
        self.panel = pygame.Rect(
            MARGEN, y_sup, ANCHO - 2 * MARGEN, y_inf - y_sup
        )
        self.boton_cerrar = Boton(
            "Cerrar",
            rect_boton_etiqueta(
                "Cerrar",
                fuentes["menu"],
                y=0,
                x_centro=ANCHO // 2,
                ancho_min=200,
                alto_min=48,
            ),
            on_cerrar,
            tooltip="Cierra este panel.",
        )
        self.boton_cerrar.rect.midbottom = (ANCHO // 2, self.panel.bottom - 28)
        self._y_titulo = self.panel.y + 50
        self._y_contenido_inicio = (
            self._y_titulo + self.fuentes["titulo"].get_height() // 2 + 24
        )
        self._y_contenido_fin = self.boton_cerrar.rect.top - 28

    def _alto_viewport(self) -> int:
        return max(40, self._y_contenido_fin - self._y_contenido_inicio)

    def _alto_contenido(self) -> int:
        alto = 0
        for linea in self.lineas:
            if not linea:
                alto += 14
                continue
            peq = linea.startswith("·") or linea.startswith("  ")
            fuente = self.fuentes["peque"] if peq else self.fuentes["normal"]
            alto += fuente.get_height() + (8 if peq else 12)
        return alto

    def _max_scroll(self) -> int:
        return max(0, self._alto_contenido() - self._alto_viewport())

    def _clamp_scroll(self) -> None:
        self.scroll = max(0, min(self._max_scroll(), self.scroll))

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if evento.type == pygame.MOUSEWHEEL:
            self.scroll = max(
                0,
                min(
                    self._max_scroll(),
                    self.scroll - int(evento.y) * self._PASO_RUEDA,
                ),
            )
            return
        if evento.type == pygame.MOUSEMOTION:
            self.boton_cerrar.actualizar_hover(evento.pos)
        elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            self.boton_cerrar.manejar_click(evento.pos)

    def dibujar(self, superficie: pygame.Surface) -> None:
        self._clamp_scroll()
        dibujar_overlay(superficie)
        dibujar_panel(superficie, self.panel, color=COLOR_BOTON)
        dibujar_texto_centro(
            superficie,
            self.titulo,
            (self.panel.centerx, self._y_titulo),
            self.fuentes["titulo"],
            (25, 25, 30),
            bold=True,
        )

        viewport = pygame.Rect(
            self.panel.x + 20,
            self._y_contenido_inicio,
            self.panel.width - 40,
            self._alto_viewport(),
        )
        clip_prev = superficie.get_clip()
        superficie.set_clip(viewport)
        y = self._y_contenido_inicio - self.scroll
        for linea in self.lineas:
            if not linea:
                y += 14
                continue
            peq = linea.startswith("·") or linea.startswith("  ")
            fuente = self.fuentes["peque"] if peq else self.fuentes["normal"]
            alto = fuente.get_height()
            paso = alto + (8 if peq else 12)
            if y + alto >= viewport.top and y <= viewport.bottom:
                dibujar_texto(
                    superficie,
                    linea,
                    fuente,
                    COLOR_CARTA_SUBTEXTO if peq else COLOR_CARTA_TEXTO,
                    topleft=(self.panel.x + 44, y),
                )
            y += paso
            if y > viewport.bottom + alto:
                break
        superficie.set_clip(clip_prev)

        if self._max_scroll() > 0:
            dibujar_texto(
                superficie,
                self._HINT_SCROLL,
                self.fuentes["peque"],
                COLOR_ETIQUETA_PANEL,
                midtop=(
                    ANCHO // 2,
                    self.boton_cerrar.rect.top - 22,
                ),
            )

        self.boton_cerrar.dibujar(superficie, self.fuentes["menu"])

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones([self.boton_cerrar])


def overlay_ayuda(
    fuentes: dict[str, pygame.font.Font], on_cerrar: Callable[[], None]
) -> OverlayPanel:
    return OverlayPanel(
        fuentes,
        titulo="AYUDA",
        lineas=[
            "Cómo se juega",
            "· Pregunta fija: ¿Qué goal eliges? A/B/C = goals, D = Skip.",
            "· El algoritmo elige la mejor de A/B/C (progression + reinos + historial).",
            "· Verde = acierto, rojo = fallo; tras ~1–2 s avanza el set (Enter/clic salta).",
            "· Skip = excepción: set feo / mala suerte del generador (no fallo del bingo).",
            "· Sets 1–30: goals nuevas. Sets 31–50: recirculación.",
            "· En random Skip debería ser raro; ilimitado solo en pruebas del scorer.",
            "",
            "Controles",
            "· Clic o 1–4 / A–D: responder   · Esc: pausa   · Abandonar: resumen",
            "· M / botón de vista: cambia cartas ↔ mapa (4 cols A/B/C/D; el nombre = dónde estás)",
            "· A: ayuda   · H: historial   · I: info (estadísticas)   · O: opciones",
            "",
            "Temporizador",
            "· Cuenta atrás: la partida acaba al llegar a 0.",
            "· Cuenta adelante: sin límite; acaba al agotar los 50 sets.",
            "",
            "Fin de partida",
            "· Repetir (misma seed) · Nuevo (otra seed)",
            "· Guardar informe · Volver al menú",
        ],
        on_cerrar=on_cerrar,
    )


def overlay_historial(
    fuentes: dict[str, pygame.font.Font], on_cerrar: Callable[[], None]
) -> OverlayPanel:
    from Comun.historial import cargar_historial
    from Comun.partida import formatear_tiempo

    hist = cargar_historial()
    lineas = ["Últimas partidas (local)", ""]
    if not hist:
        lineas += ["Aún no hay partidas guardadas.", "Juega una run y aparecerá aquí."]
    else:
        for i, r in enumerate(hist[:12], 1):
            modo = "↓" if r.modo_timer == "countdown" else "↑"
            lineas.append(
                f"{i}. {r.nombre}  ·  {r.completados} goals  ·  "
                f"{formatear_tiempo(r.tiempo_s)} {modo}  ·  seed {r.seed}"
                + ("  ·  abandono" if r.abandonado else "")
            )
    return OverlayPanel(
        fuentes, titulo="HISTORIAL", lineas=lineas, on_cerrar=on_cerrar
    )


def overlay_info(
    fuentes: dict[str, pygame.font.Font],
    *,
    combined_nombre: str,
    n_objetivos: int,
    archivo: str,
    on_cerrar: Callable[[], None],
) -> OverlayPanel:
    from Comun.estadisticas import formatear_panel_estadisticas

    lineas = [
        "Simulador Rush — SMO Bingo",
        "Prototipo local del modo Rush de lockout.live",
        "",
        "Set activo (no se guarda: se lee del catálogo al abrir)",
        f"· {combined_nombre}",
        f"· {n_objetivos} objetivos en el pool",
        f"· Archivo: {archivo}",
        "",
        "--- MIS ESTADÍSTICAS ---",
        "Persisten en este PC hasta «Restablecer estadísticas» en Opciones",
        "(también limpia el historial del panel H).",
        "",
        *formatear_panel_estadisticas(),
        "",
        "Otros datos locales (solo con botones de Opciones):",
        "· preferencias.json · informe_*.txt / feedback_*.txt",
    ]
    return OverlayPanel(
        fuentes,
        titulo="INFO",
        lineas=lineas,
        on_cerrar=on_cerrar,
    )


class OverlayPausa:
    """Menú de pausa (panel ancho + Estás en: …), como el TFG."""

    def __init__(
        self,
        fuentes: dict[str, pygame.font.Font],
        *,
        en_partida: bool,
        titulo_contexto: str,
        on_continuar: Callable[[], None],
        on_menu: Callable[[], None],
        on_salir: Callable[[], None],
    ) -> None:
        self.fuentes = fuentes
        self.on_continuar = on_continuar
        self.titulo_contexto = titulo_contexto
        y_sup, y_inf = zona_segura_panel_modal()
        alto_panel = min(380, max(280, y_inf - y_sup))
        y_panel = max(y_sup, (y_sup + y_inf - alto_panel) // 2)
        self.panel = pygame.Rect(MARGEN, y_panel, ANCHO - 2 * MARGEN, alto_panel)
        cont = "Continuar la partida" if en_partida else "Continuar"
        tip_cont = (
            "Sigue jugando la partida en curso."
            if en_partida
            else "Cierra el menú de pausa y vuelve a la pantalla actual."
        )
        etiquetas = [
            etiqueta(cont, EMOJI_CONTINUAR),
            etiqueta("Pantalla de título", EMOJI_MENU),
            etiqueta("Salir del programa", EMOJI_SALIR),
        ]
        self._y_titulo = self.panel.y + 50
        self._y_contexto = self.panel.y + 100
        fuente_btn = fuentes["menu"]
        rects = rects_botones_apilados(
            etiquetas,
            fuente_btn,
            x_centro=ANCHO // 2,
            y0=self.panel.y + 140,
            gap=12,
            ancho_min=420,
            alto_min=48,
        )
        tips = (
            tip_cont,
            "Abandona el flujo actual y vuelve al menú principal.",
            "Cierra el programa por completo.",
        )
        self.botones = [
            Boton(etq, rect, accion, tooltip=tip)
            for etq, rect, accion, tip in zip(
                etiquetas,
                rects,
                (on_continuar, on_menu, on_salir),
                tips,
                strict=True,
            )
        ]

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if evento.type == pygame.MOUSEMOTION:
            for b in self.botones:
                b.actualizar_hover(evento.pos)
        elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for b in self.botones:
                if b.manejar_click(evento.pos):
                    return
        elif evento.type == pygame.KEYDOWN and evento.key == pygame.K_ESCAPE:
            self.on_continuar()

    def dibujar(self, superficie: pygame.Surface) -> None:
        dibujar_overlay(superficie)
        dibujar_panel(superficie, self.panel, color=COLOR_BOTON)
        dibujar_texto_centro(
            superficie,
            "PAUSA",
            (ANCHO // 2, self._y_titulo),
            self.fuentes["titulo"],
            (25, 25, 30),
            bold=True,
        )
        dibujar_texto_centro(
            superficie,
            f"Estás en: {self.titulo_contexto}",
            (ANCHO // 2, self._y_contexto),
            self.fuentes["cuerpo"],
            (70, 80, 95),
        )
        for b in self.botones:
            b.dibujar(superficie, self.fuentes["menu"])

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones(self.botones)
