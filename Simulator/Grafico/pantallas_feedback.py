"""Modo feedback (formulario 📣) — mismo flujo que el TFG."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Comun.emojis_ui import etiqueta
from Comun.feedback import (
    AREAS_FEEDBACK,
    CATEGORIAS_FEEDBACK,
    CategoriaFeedback,
    ReporteFeedback,
    describir_resultado_envio,
    enviar_feedback,
    indice_area_defecto,
)
from Comun.preferencias import cargar_preferencias, nombre_efectivo
from Comun.rutas import etiqueta_dir_datos_jugador, resolver_config_creador_privado
from Grafico.pantallas import Pantalla, crear_fuentes
from Grafico.tema import (
    ALTO,
    ANCHO,
    COLOR_ACENTO,
    COLOR_BOTON,
    COLOR_BOTON_BORDE,
    COLOR_CAMPO_ACTIVO,
    COLOR_CAMPO_FONDO,
    COLOR_CARTA_TEXTO,
    COLOR_ETIQUETA_PANEL,
    COLOR_FONDO,
    COLOR_TEXTO,
    COLOR_TITULO,
    MARGEN,
    Y_INICIO_TITULO,
)
from Grafico.texto import dibujar_texto, dibujar_texto_centro
from Grafico.ui import (
    Boton,
    CampoTexto,
    capturar,
    dibujar_caja_valor_ciclo,
    dibujar_panel,
    dibujar_texto_multilinea,
    tooltip_de_botones,
    insertar_texto_filtrado,
    partir_texto,
    posicionar_botones_fila,
    rect_boton_etiqueta,
    texto_portapapeles,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

_PAD_PANEL = 20
_ALTO_CTRL = 40
_ANCHO_BTN_CICLO = 44
_GAP_CICLO = 8
_GAP_FILA = 22
_X_ETIQUETA = 20
_ANCHO_ETIQUETA = 182
_GAP_ETIQUETA_CAMPO = 14
_ALTO_MENSAJE_MIN = 72
_MARGEN_BOTONES = MARGEN
_ALTO_BOTON = 48
_GAP_PANEL_PIE = 8
_GAP_PIE_BOTONES = 10
_INTERLINEA_PIE = 4
_COLOR_ETIQUETA = COLOR_ETIQUETA_PANEL
_COLOR_PIE = (190, 205, 225)


class CampoTextoArea:
    """Área de texto multilínea para el mensaje del aviso."""

    def __init__(
        self,
        rect: pygame.Rect,
        *,
        texto_inicial: str = "",
        longitud_max: int = 800,
        placeholder: str = "Describe el aviso con detalle…",
    ) -> None:
        self.rect = rect
        self.texto = texto_inicial
        self.longitud_max = longitud_max
        self.placeholder = placeholder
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
        if evento.key == pygame.K_ESCAPE:
            self.activo = False
            return True
        if evento.key == pygame.K_TAB:
            # Lo gestiona la pantalla (cambio mensaje ↔ contacto).
            return False
        if evento.key == pygame.K_RETURN:
            if len(self.texto) < self.longitud_max:
                self.texto += "\n"
            return True
        mods = getattr(evento, "mod", 0)
        if evento.key == pygame.K_v and (mods & pygame.KMOD_CTRL):
            self.texto = insertar_texto_filtrado(
                self.texto,
                texto_portapapeles(),
                longitud_max=self.longitud_max,
                solo_digitos=False,
                multilinea=True,
            )
            return True
        char = evento.unicode
        if char and char.isprintable() and not (mods & pygame.KMOD_CTRL):
            if len(self.texto) < self.longitud_max:
                self.texto += char
                return True
        return False

    def dibujar(self, pantalla: pygame.Surface, fuente: pygame.font.Font) -> None:
        fondo = COLOR_CAMPO_ACTIVO if self.activo else COLOR_CAMPO_FONDO
        borde = COLOR_ACENTO if self.activo else COLOR_BOTON_BORDE
        pygame.draw.rect(pantalla, fondo, self.rect, border_radius=8)
        pygame.draw.rect(pantalla, borde, self.rect, width=2, border_radius=8)
        inner = pygame.Rect(
            self.rect.x + 10,
            self.rect.y + 8,
            self.rect.width - 20,
            self.rect.height - 16,
        )
        mostrar = self.texto if self.texto or self.activo else self.placeholder
        color = COLOR_TITULO if self.texto or self.activo else COLOR_TEXTO
        dibujar_texto_multilinea(pantalla, fuente, mostrar, inner, color)
        if self.activo and pygame.time.get_ticks() % 1000 < 500:
            lineas = partir_texto(fuente, self.texto, inner.width - 16) if self.texto else [""]
            alto_linea = fuente.get_linesize()
            y_cursor = inner.y + 8 + max(0, len(lineas) - 1) * alto_linea
            x_cursor = inner.x + 8 + fuente.size(lineas[-1])[0] + 2
            pygame.draw.line(
                pantalla,
                COLOR_TITULO,
                (x_cursor, y_cursor),
                (x_cursor, y_cursor + fuente.get_height()),
                2,
            )


class PantallaFeedback(Pantalla):
    """Formulario de aviso al creador (mismo flujo TFG)."""

    def titulo_pausa(self) -> str:
        return "Modo feedback"

    def __init__(self, volver: Callable[[], None]) -> None:
        self.volver = volver
        self.fuentes = crear_fuentes()
        self._fase = "form"
        self._lineas_resultado: list[str] = []
        self._idx_categoria = 0
        self._idx_area = indice_area_defecto()
        self._lineas_pie = self._lineas_pie_formulario()
        self._construir_layout()
        self._crear_botones()

    def campo_texto_activo(self) -> bool:
        return self.campo_mensaje.activo or self.campo_contacto.activo

    def _x_campo(self) -> int:
        return self.panel.x + _X_ETIQUETA + _ANCHO_ETIQUETA + _GAP_ETIQUETA_CAMPO

    def _ancho_campo(self) -> int:
        return self.panel.right - _PAD_PANEL - self._x_campo()

    def _alto_fijo_panel(self, gap_fila: int) -> int:
        return 2 * _PAD_PANEL + 3 * _ALTO_CTRL + 3 * gap_fila

    def _construir_layout(self) -> None:
        self._y_titulo = Y_INICIO_TITULO
        # TFG: Y_INICIO_TITULO + 36.
        y_panel_top = Y_INICIO_TITULO + 36
        self._y_botones = ALTO - _MARGEN_BOTONES - _ALTO_BOTON
        alto_pie = self._medir_alto_pie(self._lineas_pie)
        pie_bottom = self._y_botones - _GAP_PIE_BOTONES
        pie_top = pie_bottom - alto_pie
        self._rect_pie = pygame.Rect(MARGEN, pie_top, ANCHO - 2 * MARGEN, alto_pie)
        panel_bottom = pie_top - _GAP_PANEL_PIE
        alto_panel = max(220, panel_bottom - y_panel_top)

        gap_fila = _GAP_FILA
        alto_mensaje = alto_panel - self._alto_fijo_panel(gap_fila)
        while alto_mensaje < _ALTO_MENSAJE_MIN and gap_fila > 14:
            gap_fila -= 2
            alto_mensaje = alto_panel - self._alto_fijo_panel(gap_fila)
        alto_mensaje = max(_ALTO_MENSAJE_MIN, alto_mensaje)

        self.panel = pygame.Rect(MARGEN, y_panel_top, ANCHO - 2 * MARGEN, alto_panel)
        py = self.panel.y + _PAD_PANEL
        x_campo = self._x_campo()
        ancho_campo = self._ancho_campo()

        y_categoria = py
        y_area = y_categoria + _ALTO_CTRL + gap_fila
        y_mensaje = y_area + _ALTO_CTRL + gap_fila
        y_contacto = y_mensaje + alto_mensaje + gap_fila

        self._alto_mensaje = alto_mensaje
        self._y_etiquetas = {
            "categoria": y_categoria,
            "area": y_area,
            "mensaje": y_mensaje,
            "contacto": y_contacto,
        }
        self.campo_mensaje = CampoTextoArea(
            pygame.Rect(x_campo, y_mensaje, ancho_campo, alto_mensaje)
        )
        self.campo_contacto = CampoTexto(
            pygame.Rect(x_campo, y_contacto, ancho_campo, _ALTO_CTRL),
            placeholder="Correo de contacto (opcional)",
            longitud_max=80,
        )
        self._y_ciclo = {"categoria": y_categoria, "area": y_area}
        self._botones_ciclo: dict[str, tuple[Boton, Boton]] = {}
        self._rects_valor: dict[str, pygame.Rect] = {}
        for clave, y in self._y_ciclo.items():
            rect_izq = pygame.Rect(x_campo, y, _ANCHO_BTN_CICLO, _ALTO_CTRL)
            rect_der = pygame.Rect(
                x_campo + ancho_campo - _ANCHO_BTN_CICLO, y, _ANCHO_BTN_CICLO, _ALTO_CTRL
            )
            self._botones_ciclo[clave] = (
                Boton("◀", rect_izq, capturar(self._ciclar, clave, -1)),
                Boton("▶", rect_der, capturar(self._ciclar, clave, 1)),
            )
            self._rects_valor[clave] = pygame.Rect(
                x_campo + _ANCHO_BTN_CICLO + _GAP_CICLO,
                y,
                ancho_campo - 2 * _ANCHO_BTN_CICLO - 2 * _GAP_CICLO,
                _ALTO_CTRL,
            )

    def _crear_botones(self) -> None:
        etiq_enviar = etiqueta("Enviar", "✅")
        etiq_volver = etiqueta("Volver", "↩")
        self.boton_enviar = Boton(
            etiq_enviar,
            rect_boton_etiqueta(
                etiq_enviar,
                self.fuentes["menu"],
                y=0,
                x_centro=ANCHO // 2 + 110,
                ancho_min=180,
                alto_min=48,
            ),
            self._enviar,
            tooltip=(
                f"Guarda el aviso en {etiqueta_dir_datos_jugador()}/ "
                "e intenta enviarlo por correo."
            ),
        )
        self.boton_volver = Boton(
            etiq_volver,
            rect_boton_etiqueta(
                etiq_volver,
                self.fuentes["menu"],
                y=0,
                x_centro=ANCHO // 2 - 110,
                alto_min=48,
            ),
            self.volver,
            tooltip="Vuelve a la pantalla anterior.",
        )
        posicionar_botones_fila(
            [self.boton_volver, self.boton_enviar],
            self._y_botones,
            x_centro=ANCHO // 2,
            gap=24,
        )

    def _ciclar(self, clave: str, delta: int) -> None:
        if clave == "categoria":
            self._idx_categoria = (self._idx_categoria + delta) % len(CATEGORIAS_FEEDBACK)
        elif clave == "area":
            self._idx_area = (self._idx_area + delta) % len(AREAS_FEEDBACK)

    def _texto_valor(self, clave: str) -> str:
        if clave == "categoria":
            return CATEGORIAS_FEEDBACK[self._idx_categoria][1]
        if clave == "area":
            return AREAS_FEEDBACK[self._idx_area][1]
        return ""

    def _desactivar_campos(self) -> None:
        self.campo_mensaje.activo = False
        self.campo_contacto.activo = False

    def _contacto_normalizado(self) -> str:
        raw = self.campo_contacto.texto.strip()
        if not raw or raw.lower() == "sin contacto":
            return ""
        return raw

    def _enviar(self) -> None:
        cat_id = CATEGORIAS_FEEDBACK[self._idx_categoria][0]
        area_id = AREAS_FEEDBACK[self._idx_area][0]
        mensaje = self.campo_mensaje.texto.strip() or "(sin mensaje)"
        prefs = cargar_preferencias()
        reporte = ReporteFeedback(
            categoria=CategoriaFeedback(cat_id),
            mensaje=mensaje,
            jugador=nombre_efectivo(prefs.nombre_jugador),
            contacto=self._contacto_normalizado(),
            area=area_id,
        )
        self._lineas_resultado = describir_resultado_envio(enviar_feedback(reporte))
        self._fase = "resultado"
        self._desactivar_campos()

    def _botones_ui(self) -> list[Boton]:
        if self._fase == "resultado":
            return [self.boton_volver]
        out: list[Boton] = [self.boton_volver, self.boton_enviar]
        for par in self._botones_ciclo.values():
            out.extend(par)
        return out

    def _manejar_evento_formulario(self, evento: pygame.event.Event) -> bool:
        if self._fase != "form":
            return False
        if evento.type == pygame.KEYDOWN and evento.key == pygame.K_TAB:
            if self.campo_mensaje.activo:
                self.campo_mensaje.desactivar()
                self.campo_contacto.activo = True
                return True
            if self.campo_contacto.activo:
                self.campo_contacto.desactivar()
                self.campo_mensaje.activo = True
                return True
            return False
        for campo in (self.campo_mensaje, self.campo_contacto):
            if not campo.manejar_evento(evento):
                continue
            for otro in (self.campo_mensaje, self.campo_contacto):
                if otro is not campo:
                    otro.activo = False
            return True
        return False

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if self._manejar_evento_formulario(evento):
            return
        if evento.type == pygame.MOUSEMOTION:
            for boton in self._botones_ui():
                boton.actualizar_hover(evento.pos)
        elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            self._desactivar_campos()
            for boton in self._botones_ui():
                if boton.manejar_click(evento.pos):
                    break
        elif evento.type == pygame.KEYDOWN and evento.key == pygame.K_RETURN:
            if self._fase == "form" and not self.campo_texto_activo():
                self._enviar()

    def _x_etiqueta_derecha(self) -> int:
        return self.panel.x + _X_ETIQUETA + _ANCHO_ETIQUETA

    def _dibujar_etiqueta(
        self,
        superficie: pygame.Surface,
        clave: str,
        texto: str,
        *,
        alto_fila: int = _ALTO_CTRL,
        alinear_arriba: bool = False,
    ) -> None:
        y = self._y_etiquetas[clave]
        lbl = self.fuentes["menu"].render(texto + ":", True, _COLOR_ETIQUETA)
        if alinear_arriba:
            dest = lbl.get_rect(right=self._x_etiqueta_derecha(), top=y + 10)
        else:
            dest = lbl.get_rect(right=self._x_etiqueta_derecha(), centery=y + alto_fila // 2)
        superficie.blit(lbl, dest)

    def _dibujar_fila_ciclo(self, superficie: pygame.Surface, clave: str, etiq: str) -> None:
        self._dibujar_etiqueta(superficie, clave, etiq)
        dibujar_caja_valor_ciclo(
            superficie,
            self._rects_valor[clave],
            self._texto_valor(clave),
            self.fuentes["peque"],
        )
        izq, der = self._botones_ciclo[clave]
        izq.dibujar(superficie, self.fuentes["menu"])
        der.dibujar(superficie, self.fuentes["menu"])

    def _lineas_pie_formulario(self) -> list[str]:
        lineas = [f"Siempre se guarda una copia local en {etiqueta_dir_datos_jugador()}/."]
        if resolver_config_creador_privado() is not None:
            lineas.append(
                "Config detectada: se intentará enviar el aviso por correo (SMTP)."
            )
        return lineas

    def _medir_alto_pie(self, lineas: list[str]) -> int:
        fuente = self.fuentes["peque"]
        ancho = ANCHO - 2 * MARGEN - 16
        total = 8
        for linea in lineas:
            envueltas = partir_texto(fuente, linea, ancho)
            total += len(envueltas) * fuente.get_linesize()
            total += max(0, len(envueltas) - 1) * _INTERLINEA_PIE
            total += _INTERLINEA_PIE
        return max(32, total - _INTERLINEA_PIE)

    def _dibujar_pie(self, superficie: pygame.Surface) -> None:
        fuente = self.fuentes["peque"]
        ancho = self._rect_pie.width - 16
        y = self._rect_pie.y + 4
        for linea in self._lineas_pie:
            for sub in partir_texto(fuente, linea, ancho):
                txt = fuente.render(sub, True, _COLOR_PIE)
                superficie.blit(txt, (self._rect_pie.x + 8, y))
                y += fuente.get_linesize() + _INTERLINEA_PIE

    def dibujar(self, superficie: pygame.Surface) -> None:
        superficie.fill(COLOR_FONDO)
        titulo = "MODO FEEDBACK" if self._fase == "form" else "AVISO ENVIADO"
        dibujar_texto_centro(
            superficie,
            titulo,
            (ANCHO // 2, self._y_titulo),
            self.fuentes["titulo"],
            COLOR_TITULO,
            bold=True,
        )
        if self._fase == "form":
            dibujar_panel(superficie, self.panel, color=COLOR_BOTON)
            self._dibujar_etiqueta(
                superficie,
                "mensaje",
                "Mensaje",
                alto_fila=self._alto_mensaje,
                alinear_arriba=True,
            )
            self._dibujar_etiqueta(superficie, "contacto", "Contacto")
            self.campo_mensaje.dibujar(superficie, self.fuentes["cuerpo"])
            self.campo_contacto.dibujar(superficie, self.fuentes["cuerpo"])
            self._dibujar_fila_ciclo(superficie, "categoria", "Tipo de aviso")
            self._dibujar_fila_ciclo(superficie, "area", "Zona del juego")
            self._dibujar_pie(superficie)
        else:
            y_top = Y_INICIO_TITULO + 36
            alto = self._y_botones - _GAP_PIE_BOTONES - y_top - 12
            panel = pygame.Rect(MARGEN, y_top, ANCHO - 2 * MARGEN, max(200, alto))
            dibujar_panel(superficie, panel, color=COLOR_BOTON)
            dibujar_texto_multilinea(
                superficie,
                self.fuentes["normal"],
                "\n".join(self._lineas_resultado),
                pygame.Rect(panel.x + 20, panel.y + 20, panel.width - 40, panel.height - 40),
                COLOR_CARTA_TEXTO,
            )
        self.boton_volver.dibujar(superficie, self.fuentes["menu"])
        if self._fase == "form":
            self.boton_enviar.dibujar(superficie, self.fuentes["menu"])

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones(self._botones_ui())
