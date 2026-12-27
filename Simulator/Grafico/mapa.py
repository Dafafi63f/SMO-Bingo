"""Vista mapa de la run: misma partida que las cartas (jugable).

4 columnas A/B/C/D (= Skip), como la pregunta del TFG.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Comun.emojis_ui import EMOJI_ABANDONAR, EMOJI_CAMBIO_VISTA, etiqueta, texto_goal_ui
from Comun.generador import Celda
from Comun.partida import FasePartida, PartidaRush, PasoMapa
from Comun.rush_hub import nombre_reino
from Grafico.barra import ALTURA_BARRA_PARTIDA, dibujar_barra_estado_partida, dibujar_hint_controles
from Grafico.pantallas import Pantalla
from Grafico.feedback_partida import evento_salta_espera
from Grafico.tema import (
    ALTO_ICONO_FIJO,
    ANCHO,
    COLOR_BOTON,
    COLOR_BOTON_BORDE,
    COLOR_CARTA_SUBTEXTO,
    COLOR_CARTA_TEXTO,
    COLOR_ERROR,
    COLOR_ETIQUETA_PANEL,
    COLOR_FONDO,
    COLOR_OK,
    MARGEN,
    Y_ICONOS_FIJOS,
    zona_segura_panel_modal,
)
from Grafico.texto import dibujar_texto, dibujar_texto_centro
from Grafico.ui import Boton, dibujar_panel, rect_boton_etiqueta, tooltip_de_botones

from propia_cache import registrar_modulo

registrar_modulo(__file__)

_COLOR_CELDA = (255, 255, 255)
_COLOR_CELDA_HOVER = (235, 242, 255)
_COLOR_CORRECTA = (120, 210, 150)
_COLOR_CORRECTA_ELEGIDA = (72, 180, 120)
_COLOR_INCORRECTA = (175, 182, 192)
_COLOR_FALLO_ELEGIDO = (230, 140, 140)
_COLOR_ACTUAL_BORDE = (70, 130, 210)
_COLOR_BORDE_ELEGIDA = (35, 45, 60)

_N_COLS = 4  # A B C D(Skip)
_GAP_COLS = 8
_GAP_FILAS = 18
_ALTO_FILA = 72
_ANCHO_ETQ_STEP = 48
_PASO_RUEDA = 28
_HINT_SCROLL = "Rueda: steps anteriores"
# Misma holgura bajo la barra de estado que el panel de pregunta (cartas).
_GAP_BAJO_BARRA = 20


def _acortar(texto: str, fuente: pygame.font.Font, ancho_max: int) -> str:
    texto = (texto or "").strip()
    if not texto:
        return "—"
    if fuente.size(texto)[0] <= ancho_max:
        return texto
    ell = "…"
    lo, hi = 0, len(texto)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fuente.size(texto[:mid] + ell)[0] <= ancho_max:
            lo = mid
        else:
            hi = mid - 1
    return (texto[:lo] + ell) if lo else ell


def _texto_celda_mapa(texto: str, *, kingdom: str = "") -> str:
    """Recorte del mapa: subtítulo ya lleva reino/categoría; cartas = texto completo."""
    return texto_goal_ui(texto, kingdom=kingdom)


def formatear_letras_mapa(
    seleccion: tuple[str, ...],
    elegibles: tuple[str, ...] = (),
) -> str:
    """Letras del subtítulo: MAYÚS = elegida en este set; minúscula = descartada.

    Ej.: solape m/l anclado a mid → ``M/l``; una sola zona → ``m``.
    """
    _ord = {"e": 0, "m": 1, "l": 2, "n": 3}
    sel = {str(x).strip().lower() for x in seleccion if str(x).strip()}
    pool = {str(x).strip().lower() for x in (elegibles or seleccion) if str(x).strip()}
    if not pool and not sel:
        return ""
    ordenadas = sorted(pool or sel, key=lambda z: _ord.get(z, 9))
    if len(ordenadas) == 1:
        return ordenadas[0]
    if len(sel) == 1:
        return "/".join(z.upper() if z in sel else z for z in ordenadas)
    return "/".join(ordenadas)


def _etiqueta_celda(celda: Celda) -> str:
    k = (celda.kingdom or "").strip().lower()
    if k:
        base = nombre_reino(k).replace(" Kingdom", "").replace("'s", "")
    else:
        cats = [c for c in celda.board_categories if c]
        base = cats[0] if cats else "Goal"
    letras = formatear_letras_mapa(
        celda.progression,
        getattr(celda, "progression_elegibles", ()) or (),
    )
    if letras:
        return f"{base} ({letras})"
    return base


class PantallaMapa(Pantalla):
    """Vista alternativa de la misma PartidaRush (cartas ↔ mapa con M)."""

    def __init__(
        self,
        fuentes: dict[str, pygame.font.Font],
        partida: PartidaRush,
        *,
        on_responder: Callable[[int], None],
        feedback_eleccion: Callable[[], int | None],
        al_cartas: Callable[[], None],
        al_actualizar: Callable[[float], None],
        al_abandonar: Callable[[], None] | None = None,
        on_tras_respuesta: Callable[[], None] | None = None,
    ) -> None:
        self.fuentes = fuentes
        self.partida = partida
        self.on_responder = on_responder
        self.feedback_eleccion = feedback_eleccion
        self.al_cartas = al_cartas
        self.al_actualizar = al_actualizar
        self.al_abandonar = al_abandonar
        self.on_tras_respuesta = on_tras_respuesta
        self.pasos = partida.pasos_mapa()
        self.scroll = 0
        self._hover_col: int | None = None
        self._rects_actual: list[pygame.Rect] = []
        _y_inf = zona_segura_panel_modal()[1]
        y_sup = ALTURA_BARRA_PARTIDA + _GAP_BAJO_BARRA
        self.panel = pygame.Rect(
            MARGEN, y_sup, ANCHO - 2 * MARGEN, _y_inf - y_sup
        )
        # Misma barra derecha que cartas: vista actual + abandonar.
        etq_abd = etiqueta("Abandonar", EMOJI_ABANDONAR)
        self.boton_abandonar = Boton(
            etq_abd,
            rect_boton_etiqueta(
                etq_abd,
                fuentes["peque"],
                y=Y_ICONOS_FIJOS,
                x_centro=ANCHO - MARGEN - 70,
                ancho_min=120,
                alto_min=ALTO_ICONO_FIJO,
            ),
            self._abandonar,
            tooltip="Termina la partida y muestra el resumen.",
        )
        self.boton_abandonar.rect.topright = (ANCHO - MARGEN, Y_ICONOS_FIJOS)
        etq_vista = etiqueta("Mapa", EMOJI_CAMBIO_VISTA)
        self.boton_vista = Boton(
            etq_vista,
            rect_boton_etiqueta(
                etq_vista,
                fuentes["peque"],
                y=Y_ICONOS_FIJOS,
                x_centro=0,
                ancho_min=110,
                alto_min=ALTO_ICONO_FIJO,
            ),
            al_cartas,
            tooltip="Vista actual: mapa. Clic o M → cartas.",
        )
        self.boton_vista.rect.topright = (
            self.boton_abandonar.rect.left - 12,
            Y_ICONOS_FIJOS,
        )
        # Panel a tope: la barra superior ya lleva todo el estado.
        self._y_contenido_inicio = self.panel.y + 16
        self._y_contenido_fin = self.panel.bottom - 16
        self.scroll = self._max_scroll()

    def _botones_barra_derecha(self) -> list[Boton]:
        return [self.boton_vista, self.boton_abandonar]

    def _abandonar(self) -> None:
        if self.al_abandonar is not None:
            self.al_abandonar()
            return
        self.partida.abandonar()
        self.al_cartas()

    def en_partida(self) -> bool:
        return self.partida.fase is not FasePartida.TERMINADA

    def titulo_pausa(self) -> str:
        return "Mapa"

    def refrescar(self, *, anclar_al_final: bool = False) -> None:
        """Actualiza pasos. Solo fuerza scroll al final al avanzar de set."""
        self.pasos = self.partida.pasos_mapa()
        if anclar_al_final:
            self.scroll = self._max_scroll()
        else:
            self._clamp_scroll()

    def actualizar(self, dt: float) -> None:
        set_antes = self.partida.set_actual
        self.al_actualizar(dt)
        avanzo = self.partida.set_actual != set_antes
        self.refrescar(anclar_al_final=avanzo)
        if (
            self.partida.fase is FasePartida.TERMINADA
            and self.on_tras_respuesta is not None
        ):
            self.on_tras_respuesta()

    def _n_cols(self) -> int:
        return _N_COLS if self.partida.puede_skip else 3

    def _ancho_celda(self) -> int:
        n = self._n_cols()
        util = self.panel.width - 48 - _ANCHO_ETQ_STEP - (n - 1) * _GAP_COLS
        return max(88, util // n)

    def _alto_contenido(self) -> int:
        return max(1, len(self.pasos)) * (_ALTO_FILA + _GAP_FILAS)

    def _alto_viewport(self) -> int:
        return max(40, self._y_contenido_fin - self._y_contenido_inicio)

    def _max_scroll(self) -> int:
        return max(0, self._alto_contenido() - self._alto_viewport())

    def _clamp_scroll(self) -> None:
        self.scroll = max(0, min(self._max_scroll(), self.scroll))

    def _intentar_respuesta(self, indice: int) -> None:
        if self.partida.fase is not FasePartida.JUGANDO:
            return
        if indice == 3 and not self.partida.puede_skip:
            return
        self.on_responder(indice)
        self.refrescar(anclar_al_final=True)
        if self.on_tras_respuesta is not None:
            self.on_tras_respuesta()

    def _confirmar_si_feedback(self) -> bool:
        fb = self.feedback_eleccion()
        if fb is None:
            return False
        self._intentar_respuesta(fb)
        return True

    def _col_en_punto(self, pos: tuple[int, int]) -> int | None:
        for col, rect in enumerate(self._rects_actual):
            if rect.collidepoint(pos):
                return col
        return None

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if evento.type == pygame.MOUSEWHEEL:
            self.scroll = max(
                0,
                min(self._max_scroll(), self.scroll - int(evento.y) * _PASO_RUEDA),
            )
            return
        if evento.type == pygame.KEYDOWN:
            if evento.key in (pygame.K_UP, pygame.K_PAGEUP):
                salto = _PASO_RUEDA * (4 if evento.key == pygame.K_PAGEUP else 1)
                self.scroll = max(0, self.scroll - salto)
                return
            if evento.key in (pygame.K_DOWN, pygame.K_PAGEDOWN):
                salto = _PASO_RUEDA * (4 if evento.key == pygame.K_PAGEDOWN else 1)
                self.scroll = min(self._max_scroll(), self.scroll + salto)
                return
            if self.feedback_eleccion() is not None and evento_salta_espera(evento):
                self._confirmar_si_feedback()
                return
            if self.feedback_eleccion() is not None:
                return
            teclas = {
                pygame.K_1: 0,
                pygame.K_KP1: 0,
                pygame.K_a: 0,
                pygame.K_2: 1,
                pygame.K_KP2: 1,
                pygame.K_b: 1,
                pygame.K_3: 2,
                pygame.K_KP3: 2,
                pygame.K_c: 2,
                pygame.K_4: 3,
                pygame.K_KP4: 3,
                pygame.K_d: 3,
            }
            idx = teclas.get(evento.key)
            if idx is not None:
                self._intentar_respuesta(idx)
                return
        if evento.type == pygame.MOUSEMOTION:
            for b in self._botones_barra_derecha():
                b.actualizar_hover(evento.pos)
            self._hover_col = self._col_en_punto(evento.pos)
            return
        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for b in self._botones_barra_derecha():
                if b.manejar_click(evento.pos):
                    return
            if self._confirmar_si_feedback():
                return
            col = self._col_en_punto(evento.pos)
            if col is not None:
                self._intentar_respuesta(col)

    def _estado_visual_paso(
        self, paso: PasoMapa
    ) -> tuple[int | None, tuple[int, ...]]:
        fb = self.feedback_eleccion()
        vivo = (
            fb is not None
            and paso.eleccion is None
            and self.partida.set_vivo is not None
            and paso.indice == self.partida.set_vivo.indice
        )
        if vivo:
            return fb, tuple(self.partida.respuestas_correctas)
        return paso.eleccion, paso.correctas

    def _color_celda(
        self,
        eleccion: int | None,
        correctas: tuple[int, ...],
        col: int,
        *,
        hover: bool,
    ) -> tuple[tuple[int, int, int], tuple[int, int, int], int]:
        if eleccion is None:
            fondo = _COLOR_CELDA_HOVER if hover else _COLOR_CELDA
            return fondo, _COLOR_ACTUAL_BORDE, 3
        correcta = col in correctas
        elegida = eleccion == col
        if correcta and elegida:
            return _COLOR_CORRECTA_ELEGIDA, _COLOR_BORDE_ELEGIDA, 3
        if correcta:
            return _COLOR_CORRECTA, COLOR_OK, 2
        if elegida:
            return _COLOR_FALLO_ELEGIDO, COLOR_ERROR, 3
        return _COLOR_INCORRECTA, COLOR_BOTON_BORDE, 1

    def _dibujar_opcion(
        self,
        superficie: pygame.Surface,
        rect: pygame.Rect,
        letra: str,
        linea1: str,
        linea2: str,
        fondo: tuple[int, int, int],
        borde: tuple[int, int, int],
        grosor: int,
    ) -> None:
        pygame.draw.rect(superficie, fondo, rect, border_radius=8)
        pygame.draw.rect(superficie, borde, rect, width=grosor, border_radius=8)
        fuente_l = self.fuentes["boton"]
        fuente_p = self.fuentes["peque"]
        dibujar_texto_centro(
            superficie,
            letra,
            (rect.centerx, rect.y + 16),
            fuente_l,
            COLOR_CARTA_TEXTO,
            bold=True,
        )
        dibujar_texto_centro(
            superficie,
            _acortar(linea1, fuente_p, rect.width - 12),
            (rect.centerx, rect.y + 38),
            fuente_p,
            COLOR_CARTA_SUBTEXTO,
        )
        dibujar_texto_centro(
            superficie,
            _acortar(linea2, fuente_p, rect.width - 12),
            (rect.centerx, rect.y + 56),
            fuente_p,
            COLOR_CARTA_TEXTO,
        )

    def _lineas_col(self, paso: PasoMapa, col: int) -> tuple[str, str, str]:
        """(letra, subtítulo, texto) para columna 0..3."""
        if col < 3:
            celda = paso.celdas[col]
            return "ABC"[col], _etiqueta_celda(celda), _texto_celda_mapa(
                celda.texto, kingdom=celda.kingdom
            )
        return "D", "Skip", "Saltar set"

    def dibujar(self, superficie: pygame.Surface) -> None:
        self._clamp_scroll()
        superficie.fill(COLOR_FONDO)
        dibujar_barra_estado_partida(
            superficie,
            self.fuentes,
            self.partida,
            self._botones_barra_derecha(),
        )
        dibujar_panel(superficie, self.panel, color=COLOR_BOTON)
        # Sin meta duplicada: timer/OK/set/skips/seed van en la barra compartida.
        viewport = pygame.Rect(
            self.panel.x + 16,
            self._y_contenido_inicio,
            self.panel.width - 32,
            self._alto_viewport(),
        )
        clip_prev = superficie.get_clip()
        superficie.set_clip(viewport)

        n_cols = self._n_cols()
        ancho_c = self._ancho_celda()
        x0 = viewport.x + _ANCHO_ETQ_STEP
        y = self._y_contenido_inicio - self.scroll
        self._rects_actual = []

        for paso in self.pasos:
            eleccion, correctas = self._estado_visual_paso(paso)
            es_actual = paso.eleccion is None and eleccion is None
            visible = y + _ALTO_FILA >= viewport.top and y <= viewport.bottom
            if visible:
                etq = f"S{paso.indice + 1}"
                dibujar_texto(
                    superficie,
                    etq,
                    self.fuentes["peque"],
                    COLOR_ETIQUETA_PANEL,
                    topleft=(viewport.x + 4, y + _ALTO_FILA // 2 - 8),
                )
            for col in range(n_cols):
                rect = pygame.Rect(
                    x0 + col * (ancho_c + _GAP_COLS),
                    y,
                    ancho_c,
                    _ALTO_FILA,
                )
                if es_actual:
                    self._rects_actual.append(rect)
                if not visible:
                    continue
                hover = es_actual and self._hover_col == col
                fondo, borde, grosor = self._color_celda(
                    eleccion, correctas, col, hover=hover
                )
                letra, l1, l2 = self._lineas_col(paso, col)
                self._dibujar_opcion(
                    superficie, rect, letra, l1, l2, fondo, borde, grosor
                )
            y += _ALTO_FILA + _GAP_FILAS

        superficie.set_clip(clip_prev)

        extra = _HINT_SCROLL if self._max_scroll() > 0 else ""
        dibujar_hint_controles(
            superficie,
            self.fuentes["peque"],
            en_feedback=self.feedback_eleccion() is not None,
            extra=extra,
        )

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones(self._botones_barra_derecha())


# Compat tests / imports antiguos.
OverlayMapa = PantallaMapa


def overlay_mapa(
    fuentes: dict[str, pygame.font.Font],
    partida: object,
    on_cerrar: Callable[[], None],
    *,
    on_responder: Callable[[int], None] | None = None,
    feedback_eleccion: Callable[[], int | None] | None = None,
    on_tras_respuesta: Callable[[], None] | None = None,
) -> PantallaMapa:
    """Compat: construye PantallaMapa (on_cerrar = volver a cartas)."""
    assert isinstance(partida, PartidaRush)

    def _noop_dt(_dt: float) -> None:
        return None

    return PantallaMapa(
        fuentes,
        partida,
        on_responder=on_responder or (lambda _i: None),
        feedback_eleccion=feedback_eleccion or (lambda: None),
        al_cartas=on_cerrar,
        al_actualizar=_noop_dt,
        on_tras_respuesta=on_tras_respuesta,
    )
