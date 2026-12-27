"""Renderizado de texto (mixto texto + símbolos + emoji)."""

from __future__ import annotations

import pygame

from Grafico.fuentes import FamiliaFuente, crear_fuente

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def _es_emoji(cp: int) -> bool:
    return (
        0x1F000 <= cp <= 0x1FAFF
        or 0x2600 <= cp <= 0x27BF
        or 0xFE00 <= cp <= 0xFE0F
        or 0x23E9 <= cp <= 0x23FA
        or 0x2B50 <= cp <= 0x2B55
        or cp in (0x231A, 0x231B, 0x23F0, 0x23F3, 0x25B6, 0x25C0)
    )


def _es_simbolo(cp: int) -> bool:
    return (
        0x2190 <= cp <= 0x21FF
        or 0x2300 <= cp <= 0x23FF
        or 0x25A0 <= cp <= 0x25FF
        or 0x2B00 <= cp <= 0x2BFF
    )


def familia_caracter(c: str) -> FamiliaFuente:
    if not c or c.isspace():
        return "texto"
    cp = ord(c)
    if _es_emoji(cp):
        return "emoji"
    if _es_simbolo(cp):
        return "simbolos"
    return "texto"


def segmentar_por_familia(texto: str) -> list[tuple[str, FamiliaFuente]]:
    if not texto:
        return []
    out: list[tuple[str, FamiliaFuente]] = []
    actual = texto[0]
    fam = familia_caracter(texto[0])
    for c in texto[1:]:
        f = familia_caracter(c)
        # Variation selectors / ZWJ se quedan con el segmento emoji.
        if f == fam or (fam == "emoji" and ord(c) in (0xFE0F, 0x200D, 0x20E3)):
            actual += c
            continue
        if actual:
            out.append((actual, fam))
        actual = c
        fam = f if f != "texto" or not c.isspace() else fam
        if c.isspace():
            fam = "texto"
    if actual:
        out.append((actual, fam))
    return out


def texto_requiere_fuentes_mixtas(texto: str) -> bool:
    return any(familia_caracter(c) != "texto" for c in texto if not c.isspace())


def _fuente(familia: FamiliaFuente, tamano: int, *, bold: bool = False) -> pygame.font.Font:
    return crear_fuente(tamano, familia=familia, bold=bold and familia == "texto")


def medir_texto_mixto(texto: str, tamano: int, *, bold: bool = False) -> tuple[int, int]:
    if not texto_requiere_fuentes_mixtas(texto):
        f = _fuente("texto", tamano, bold=bold)
        return f.size(texto)
    ancho = 0
    alto = 0
    for frag, fam in segmentar_por_familia(texto):
        w, h = _fuente(fam, tamano, bold=bold).size(frag)
        ancho += w
        alto = max(alto, h)
    return ancho, alto or _fuente("texto", tamano, bold=bold).get_height()


def renderizar_texto_mixto(
    superficie: pygame.Surface,
    texto: str,
    pos: tuple[int, int],
    color: tuple[int, int, int],
    tamano: int,
    *,
    bold: bool = False,
) -> pygame.Rect:
    x, y = pos
    if not texto_requiere_fuentes_mixtas(texto):
        img = _fuente("texto", tamano, bold=bold).render(texto, True, color)
        superficie.blit(img, (x, y))
        return img.get_rect(topleft=(x, y))

    frags = segmentar_por_familia(texto)
    alto = 0
    pieces: list[tuple[pygame.Surface, int]] = []
    for frag, fam in frags:
        surf = _fuente(fam, tamano, bold=bold).render(frag, True, color)
        pieces.append((surf, surf.get_width()))
        alto = max(alto, surf.get_height())
    x0 = x
    for surf, w in pieces:
        superficie.blit(surf, (x, y + (alto - surf.get_height()) // 2))
        x += w
    return pygame.Rect(x0, y, x - x0, alto)


def dibujar_texto(
    superficie: pygame.Surface,
    texto: str,
    fuente: pygame.font.Font,
    color: tuple[int, int, int],
    centro: tuple[int, int] | None = None,
    topleft: tuple[int, int] | None = None,
    midtop: tuple[int, int] | None = None,
) -> pygame.Rect:
    """Dibuja texto con ancla explícita (centro / midtop / topleft).

    Títulos de pantalla/panel: preferir ``dibujar_texto_centro`` con la ``Font``
    (no ``get_height()``: eso recrea la fuente más grande y descuadra el layout).
    """
    tamano = fuente.get_point_size()
    bold_flag = tamano >= 28
    if not texto_requiere_fuentes_mixtas(texto):
        img = fuente.render(texto, True, color)
        rect = img.get_rect()
        if midtop is not None:
            rect.midtop = midtop
        elif centro is not None:
            rect.center = centro
        elif topleft is not None:
            rect.topleft = topleft
        superficie.blit(img, rect)
        return rect

    w, h = medir_texto_mixto(texto, tamano, bold=bold_flag)
    if midtop is not None:
        pos = (midtop[0] - w // 2, midtop[1])
    elif centro is not None:
        pos = (centro[0] - w // 2, centro[1] - h // 2)
    elif topleft is not None:
        pos = topleft
    else:
        pos = (0, 0)
    return renderizar_texto_mixto(
        superficie, texto, pos, color, tamano, bold=bold_flag
    )


def dibujar_texto_centro(
    pantalla: pygame.Surface,
    texto: str,
    centro: tuple[int, int],
    fuente_o_tamano: pygame.font.Font | int,
    color: tuple[int, int, int],
    *,
    bold: bool = False,
) -> pygame.Rect:
    """Texto centrado en ``centro`` (API del TFG).

    Pasar la ``Font`` de ``crear_fuentes()``, no ``fuente.get_height()``:
    ese valor es métrica de glifo, no el tamaño tipográfico, y al recrear la
    fuente hincha títulos (p. ej. 40 → 54 → 72) y rompe los huecos del layout.
    """
    if isinstance(fuente_o_tamano, pygame.font.Font):
        fuente = fuente_o_tamano
        tamano = fuente.get_point_size()
        # La Font ya trae el peso; ``bold`` solo afecta recreación / mixto.
        bold_eff = bold or tamano >= 28
    else:
        tamano = int(fuente_o_tamano)
        bold_eff = bold
        fuente = _fuente("texto", tamano, bold=bold_eff)

    if texto_requiere_fuentes_mixtas(texto):
        ancho, alto = medir_texto_mixto(texto, tamano, bold=bold_eff)
        x = centro[0] - ancho // 2
        y = centro[1] - alto // 2
        rect = renderizar_texto_mixto(
            pantalla, texto, (x, y), color, tamano, bold=bold_eff
        )
        rect.center = centro
        return rect
    superficie = fuente.render(texto, True, color)
    rect = superficie.get_rect(center=centro)
    pantalla.blit(superficie, rect)
    return rect


def envolver(texto: str, fuente: pygame.font.Font, ancho_max: int) -> list[str]:
    palabras = texto.split()
    if not palabras:
        return [""]
    lineas: list[str] = []
    actual = palabras[0]
    for p in palabras[1:]:
        prueba = f"{actual} {p}"
        ancho = (
            medir_texto_mixto(prueba, fuente.get_point_size())[0]
            if texto_requiere_fuentes_mixtas(prueba)
            else fuente.size(prueba)[0]
        )
        if ancho <= ancho_max:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    lineas.append(actual)
    return lineas
