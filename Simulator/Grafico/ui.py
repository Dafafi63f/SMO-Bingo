"""Widgets UI alineados con el TFG (Escape Room / Juego/Grafico/ui.py)."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Grafico.fuentes import crear_fuente
from Grafico.tema import (
    ALTO,
    ANCHO,
    ANCHO_MAX_TOOLTIP,
    COLOR_ACENTO,
    COLOR_BOTON,
    COLOR_BOTON_BORDE,
    COLOR_BOTON_HOVER,
    COLOR_BOTON_INACTIVO,
    COLOR_BOTON_INACTIVO_BORDE,
    COLOR_BOTON_INACTIVO_TEXTO,
    COLOR_BOTON_TEXTO,
    COLOR_CAMPO_ACTIVO,
    COLOR_CAMPO_FONDO,
    COLOR_ERROR_FONDO,
    COLOR_OK_FONDO,
    COLOR_PANEL,
    COLOR_TEXTO,
    COLOR_TITULO,
    COLOR_TOOLTIP_BORDE,
    COLOR_TOOLTIP_FONDO,
    COLOR_TOOLTIP_TEXTO,
    MARGEN,
    MARGEN_TOOLTIP,
)
from Grafico.texto import dibujar_texto, envolver, medir_texto_mixto, texto_requiere_fuentes_mixtas

from propia_cache import registrar_modulo

registrar_modulo(__file__)

PADDING_BOTON_X = 14
PADDING_BOTON_Y = 8
MARGEN_INFERIOR_BOTONES = MARGEN


def colores_boton(
    *,
    activo: bool = True,
    hover: bool = False,
    seleccionado: bool = False,
) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    if not activo:
        return COLOR_BOTON_INACTIVO, COLOR_BOTON_INACTIVO_TEXTO, COLOR_BOTON_INACTIVO_BORDE
    if seleccionado:
        return (230, 236, 248), (0, 0, 0), COLOR_ACENTO
    if hover:
        return COLOR_BOTON_HOVER, (0, 0, 0), COLOR_ACENTO
    return COLOR_BOTON, COLOR_BOTON_TEXTO, COLOR_BOTON_BORDE


class Boton:
    def __init__(
        self,
        etiqueta: str,
        rect: pygame.Rect,
        on_click: Callable[[], None] | None = None,
        *,
        activo: bool = True,
        tooltip: str = "",
        mostrar_texto: bool = True,
    ) -> None:
        self.etiqueta = etiqueta
        self.rect = rect
        self.on_click = on_click
        self.activo = activo
        self.tooltip = tooltip
        self.hover = False
        self.mostrar_texto = mostrar_texto

    def actualizar_hover(self, pos: tuple[int, int]) -> None:
        self.hover = self.activo and self.rect.collidepoint(pos)

    def manejar_click(self, pos: tuple[int, int]) -> bool:
        if not self.activo or not self.rect.collidepoint(pos):
            return False
        if self.on_click:
            self.on_click()
        return True

    def dibujar(self, superficie: pygame.Surface, fuente: pygame.font.Font) -> None:
        # Igual que el TFG: ◀▶ son triángulos vectoriales.
        if self.mostrar_texto and self.etiqueta in ("◀", "▶"):
            dibujar_flecha_ciclo(
                superficie,
                self.rect,
                "izq" if self.etiqueta == "◀" else "der",
                activo=self.activo,
                hover=self.hover,
            )
            return
        fondo, texto, borde = colores_boton(activo=self.activo, hover=self.hover)
        pygame.draw.rect(superficie, fondo, self.rect, border_radius=8)
        pygame.draw.rect(superficie, borde, self.rect, width=2, border_radius=8)
        if not self.mostrar_texto or not self.etiqueta.strip():
            return
        dibujar_texto(superficie, self.etiqueta, fuente, texto, centro=self.rect.center)


class BotonOpcion(Boton):
    """Respuesta A–D con texto multilínea (formato pregunta TFG)."""

    def __init__(
        self,
        letra: str,
        texto: str,
        rect: pygame.Rect,
        al_pulsar: Callable[[], None] | None = None,
        *,
        tooltip: str = "",
    ) -> None:
        super().__init__(f"{letra}) {texto}", rect, al_pulsar, tooltip=tooltip)
        self.letra = letra
        self.texto_opcion = texto
        self.marcar_correcta = False
        self.marcar_incorrecta = False

    def dibujar(self, superficie: pygame.Surface, fuente: pygame.font.Font) -> None:
        if self.marcar_correcta:
            fondo, borde = COLOR_OK_FONDO, COLOR_ACENTO
            texto_color = (255, 255, 255)
        elif self.marcar_incorrecta:
            fondo, borde = COLOR_ERROR_FONDO, (220, 120, 120)
            texto_color = (255, 255, 255)
        else:
            fondo, texto_color, borde = colores_boton(
                activo=self.activo, hover=self.hover
            )
        pygame.draw.rect(superficie, fondo, self.rect, border_radius=8)
        pygame.draw.rect(superficie, borde, self.rect, width=2, border_radius=8)
        dibujar_texto_multilinea(
            superficie,
            fuente,
            f"{self.letra}) {self.texto_opcion}",
            self.rect,
            texto_color,
        )


def texto_portapapeles() -> str:
    """Lee texto del portapapeles (best-effort; vacío si no hay scrap)."""
    try:
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        crudo = pygame.scrap.get(pygame.SCRAP_TEXT)
    except (pygame.error, AttributeError, TypeError, ValueError):
        return ""
    if not crudo:
        return ""
    if isinstance(crudo, bytes):
        for enc in ("utf-8", "utf-16", "latin-1"):
            try:
                return crudo.decode(enc).replace("\x00", "")
            except UnicodeDecodeError:
                continue
        return ""
    return str(crudo)


def insertar_texto_filtrado(
    actual: str,
    fragmento: str,
    *,
    longitud_max: int,
    solo_digitos: bool,
    multilinea: bool = False,
) -> str:
    limpio: list[str] = []
    for ch in fragmento:
        if ch in "\r\n":
            if multilinea:
                limpio.append("\n")
            continue
        if solo_digitos:
            if ch.isdigit():
                limpio.append(ch)
            continue
        if ch.isprintable():
            limpio.append(ch)
    extra = "".join(limpio)
    return (actual + extra)[:longitud_max]


class CampoTexto:
    """Campo de texto oscuro (nombre / semilla), como en el TFG."""

    def __init__(
        self,
        rect: pygame.Rect,
        *,
        texto_inicial: str = "",
        placeholder: str = "",
        longitud_max: int = 24,
        solo_digitos: bool = False,
    ) -> None:
        self.rect = rect
        self.texto = texto_inicial
        self.placeholder = placeholder
        self.longitud_max = longitud_max
        self.solo_digitos = solo_digitos
        self.activo = False

    def desactivar(self) -> None:
        self.activo = False

    def manejar_evento(self, evento: pygame.event.Event) -> bool:
        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            self.activo = self.rect.collidepoint(evento.pos)
            return self.activo
        if not self.activo or evento.type != pygame.KEYDOWN:
            return False
        if evento.key == pygame.K_BACKSPACE:
            self.texto = self.texto[:-1]
            return True
        # Esc / Enter / Tab: solo quitan el foco (no envían el formulario).
        if evento.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_TAB):
            self.activo = False
            return True
        mods = getattr(evento, "mod", 0)
        if evento.key == pygame.K_v and (mods & pygame.KMOD_CTRL):
            self.texto = insertar_texto_filtrado(
                self.texto,
                texto_portapapeles(),
                longitud_max=self.longitud_max,
                solo_digitos=self.solo_digitos,
            )
            return True
        char = evento.unicode
        if not char or (mods & pygame.KMOD_CTRL):
            return False
        if self.solo_digitos:
            if char.isdigit() and len(self.texto) < self.longitud_max:
                self.texto += char
                return True
            return False
        if char.isprintable() and len(self.texto) < self.longitud_max:
            self.texto += char
            return True
        return False

    def dibujar(self, superficie: pygame.Surface, fuente: pygame.font.Font) -> None:
        fondo = COLOR_CAMPO_ACTIVO if self.activo else COLOR_CAMPO_FONDO
        borde = COLOR_ACENTO if self.activo else COLOR_BOTON_BORDE
        pygame.draw.rect(superficie, fondo, self.rect, border_radius=8)
        pygame.draw.rect(superficie, borde, self.rect, width=2, border_radius=8)
        mostrar = self.texto if self.texto or self.activo else self.placeholder
        color = COLOR_TITULO if self.texto or self.activo else COLOR_TEXTO
        img = fuente.render(mostrar, True, color)
        superficie.blit(img, (self.rect.x + 16, self.rect.centery - img.get_height() // 2))
        if self.activo and pygame.time.get_ticks() % 1000 < 500:
            x_cursor = self.rect.x + 16 + fuente.size(self.texto)[0] + 2
            pygame.draw.line(
                superficie,
                COLOR_TITULO,
                (x_cursor, self.rect.y + 10),
                (x_cursor, self.rect.bottom - 10),
                2,
            )


def dibujar_panel(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    *,
    color: tuple[int, int, int] = COLOR_PANEL,
) -> None:
    """Panel TFG: fondo + borde 1px."""
    pygame.draw.rect(superficie, color, rect, border_radius=10)
    pygame.draw.rect(superficie, COLOR_BOTON_BORDE, rect, width=1, border_radius=10)


def dibujar_carta(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    *,
    hover: bool = False,
    seleccionada: bool = False,
) -> None:
    dibujar_panel(superficie, rect, color=COLOR_BOTON_HOVER if hover else COLOR_BOTON)
    if seleccionada or hover:
        pygame.draw.rect(superficie, COLOR_ACENTO, rect, width=3, border_radius=10)


def dibujar_flecha_ciclo(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    direccion: str,
    *,
    activo: bool = True,
    hover: bool = False,
) -> None:
    """Botón ◀/▶ con triángulo vectorial (copiado del TFG)."""
    fondo_btn, color, borde = colores_boton(activo=activo, hover=hover)
    pygame.draw.rect(superficie, fondo_btn, rect, border_radius=8)
    pygame.draw.rect(superficie, borde, rect, width=2, border_radius=8)
    cx, cy = rect.center
    tam = max(8, min(12, rect.height // 3, rect.width // 3))
    if direccion == "izq":
        puntos = [(cx + tam // 3, cy - tam), (cx - tam // 2, cy), (cx + tam // 3, cy + tam)]
    else:
        puntos = [(cx - tam // 3, cy - tam), (cx + tam // 2, cy), (cx - tam // 3, cy + tam)]
    pygame.draw.polygon(superficie, color, puntos)


def _fuente_ajustada(
    texto: str, fuente: pygame.font.Font, ancho_max: int
) -> pygame.font.Font:
    if ancho_max <= 0:
        return fuente
    if fuente.size(texto)[0] <= ancho_max:
        return fuente
    tam = max(12, fuente.get_height() - 2)
    while tam >= 12:
        f = crear_fuente(tam, familia="texto")
        if f.size(texto)[0] <= ancho_max:
            return f
        tam -= 1
    return crear_fuente(12, familia="texto")


def dibujar_caja_valor_ciclo(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    texto: str,
    fuente: pygame.font.Font,
    *,
    padding_x: int = 8,
) -> None:
    if rect.width <= 0 or rect.height <= 0:
        return
    pygame.draw.rect(superficie, COLOR_PANEL, rect, border_radius=6)
    fuente_val = _fuente_ajustada(texto, fuente, rect.width - 2 * padding_x)
    surf = fuente_val.render(texto, True, COLOR_TEXTO)
    superficie.blit(surf, surf.get_rect(center=rect.center))


def dibujar_overlay(superficie: pygame.Surface, alpha: int = 170) -> None:
    velo = pygame.Surface(superficie.get_size(), pygame.SRCALPHA)
    velo.fill((0, 0, 0, alpha))
    superficie.blit(velo, (0, 0))


def rect_boton_etiqueta(
    etiqueta: str,
    fuente: pygame.font.Font,
    *,
    y: int,
    x_centro: int,
    padding_x: int = PADDING_BOTON_X,
    padding_y: int = PADDING_BOTON_Y,
    ancho_min: int = 0,
    alto_min: int = 0,
) -> pygame.Rect:
    if texto_requiere_fuentes_mixtas(etiqueta):
        w_texto, h_texto = medir_texto_mixto(etiqueta, fuente.get_point_size())
    else:
        w_texto, h_texto = fuente.size(etiqueta)
    w = max(ancho_min, w_texto + 2 * padding_x)
    h = max(alto_min, h_texto + 2 * padding_y)
    return pygame.Rect(x_centro - w // 2, y, w, h)


def rects_botones_apilados(
    etiquetas: list[str],
    fuente: pygame.font.Font,
    *,
    x_centro: int,
    y0: int,
    gap: int = 12,
    ancho_min: int = 0,
    alto_min: int = 0,
) -> list[pygame.Rect]:
    anchos: list[int] = []
    altos: list[int] = []
    for etiq in etiquetas:
        r = rect_boton_etiqueta(
            etiq, fuente, y=0, x_centro=0, ancho_min=ancho_min, alto_min=alto_min
        )
        anchos.append(r.width)
        altos.append(r.height)
    ancho = max(anchos) if anchos else ancho_min
    alto = max(altos) if altos else alto_min
    n = len(etiquetas)
    alto_total = n * alto + max(0, n - 1) * gap
    y_max = ALTO - MARGEN_INFERIOR_BOTONES - alto_total
    y = min(y0, y_max)
    x = x_centro - ancho // 2
    return [pygame.Rect(x, y + i * (alto + gap), ancho, alto) for i in range(n)]


def tooltip_de_botones(botones: list[Boton]) -> tuple[pygame.Rect, str] | None:
    """Primera ayuda activa bajo el cursor, o None."""
    from Comun.preferencias import tooltips_habilitados

    if not tooltips_habilitados():
        return None
    for boton in botones:
        if boton.activo and boton.hover and boton.tooltip:
            return boton.rect, boton.tooltip
    return None


def dibujar_tooltip(
    superficie: pygame.Surface,
    fuente: pygame.font.Font,
    rect_ancla: pygame.Rect,
    texto: str,
) -> None:
    texto = texto.strip()
    if not texto:
        return
    ancho_txt = ANCHO_MAX_TOOLTIP - 2 * MARGEN_TOOLTIP
    lineas = envolver(texto, fuente, ancho_txt)
    alto_linea = fuente.get_linesize()
    anchos = [fuente.size(ln)[0] for ln in lineas]
    ancho_panel = min(ANCHO_MAX_TOOLTIP, max(anchos, default=0) + 2 * MARGEN_TOOLTIP)
    alto_panel = 2 * MARGEN_TOOLTIP + len(lineas) * alto_linea
    x = rect_ancla.centerx - ancho_panel // 2
    x = max(MARGEN, min(x, ANCHO - ancho_panel - MARGEN))
    y_below = rect_ancla.bottom + 6
    y_above = rect_ancla.top - alto_panel - 6
    # Preferir el lado con más aire (arriba si el ancla está en la mitad inferior).
    cabe_below = y_below + alto_panel <= ALTO - MARGEN
    cabe_above = y_above >= MARGEN
    if rect_ancla.centery >= ALTO // 2:
        y = y_above if cabe_above else (
            y_below if cabe_below else max(MARGEN, ALTO - alto_panel - MARGEN)
        )
    else:
        y = y_below if cabe_below else (
            y_above if cabe_above else max(MARGEN, ALTO - alto_panel - MARGEN)
        )
    panel = pygame.Rect(x, y, ancho_panel, alto_panel)
    sombra = pygame.Surface((panel.width + 4, panel.height + 4), pygame.SRCALPHA)
    sombra.fill((0, 0, 0, 90))
    superficie.blit(sombra, (panel.x + 2, panel.y + 3))
    fondo = pygame.Surface(panel.size, pygame.SRCALPHA)
    fondo.fill(COLOR_TOOLTIP_FONDO)
    superficie.blit(fondo, panel.topleft)
    pygame.draw.rect(superficie, COLOR_TOOLTIP_BORDE, panel, width=1, border_radius=8)
    yy = panel.y + MARGEN_TOOLTIP
    for ln in lineas:
        img = fuente.render(ln, True, COLOR_TOOLTIP_TEXTO)
        superficie.blit(img, (panel.x + MARGEN_TOOLTIP, yy))
        yy += alto_linea


def dibujar_tooltips_botones(
    superficie: pygame.Surface,
    fuente: pygame.font.Font,
    botones: list[Boton],
) -> None:
    tip = tooltip_de_botones(botones)
    if tip is not None:
        dibujar_tooltip(superficie, fuente, tip[0], tip[1])


def capturar(
    al_pulsar: Callable[..., None],
    /,
    *args: object,
    **kwargs: object,
) -> Callable[[], None]:
    def _envuelto() -> None:
        al_pulsar(*args, **kwargs)

    return _envuelto


def partir_texto(fuente: pygame.font.Font, texto: str, ancho_max: int) -> list[str]:
    return envolver(texto, fuente, max(1, ancho_max))


def dibujar_texto_multilinea(
    pantalla: pygame.Surface,
    fuente: pygame.font.Font,
    texto: str,
    rect: pygame.Rect,
    color: tuple[int, int, int],
) -> None:
    from Grafico.texto import medir_texto_mixto, renderizar_texto_mixto, texto_requiere_fuentes_mixtas

    lineas = partir_texto(fuente, texto, rect.width - 16)
    y = rect.y + 8
    tamano = fuente.get_point_size()
    for linea in lineas:
        if texto_requiere_fuentes_mixtas(linea):
            _ancho, alto = medir_texto_mixto(linea, tamano)
            renderizar_texto_mixto(pantalla, linea, (rect.x + 8, y), color, tamano)
            y += max(fuente.get_linesize(), alto)
        else:
            surf = fuente.render(linea, True, color)
            pantalla.blit(surf, (rect.x + 8, y))
            y += fuente.get_linesize()
        if y > rect.bottom - 8:
            break


def posicionar_botones_fila(
    botones: list[Boton],
    y: int,
    *,
    x_centro: int,
    gap: int = 24,
) -> None:
    if not botones:
        return
    total = sum(b.rect.width for b in botones) + gap * (len(botones) - 1)
    x = x_centro - total // 2
    for boton in botones:
        boton.rect.topleft = (x, y)
        x += boton.rect.width + gap
