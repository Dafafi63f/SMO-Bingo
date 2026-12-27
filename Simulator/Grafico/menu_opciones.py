"""Panel superpuesto de opciones globales (barra fija) — port del TFG."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Comun.emojis_ui import etiqueta
from Comun.preferencias import (
    Preferencias,
    cargar_preferencias,
    ciclar_emojis,
    ciclar_guardar_informes,
    ciclar_tooltips,
    es_anonimo,
    guardar_preferencias,
    nombre_efectivo,
    nombre_inicial,
)
from Comun.rutas import etiqueta_dir_datos_jugador
from Comun.utilidades import (
    borrar_txt_feedback,
    vaciar_estadisticas_locales,
    vaciar_historial_local,
    vaciar_preferencias_locales,
)
from Grafico.tema import (
    ANCHO,
    COLOR_BOTON,
    COLOR_ETIQUETA_PANEL,
    MARGEN,
    zona_segura_panel_modal,
)
from Grafico.texto import dibujar_texto, dibujar_texto_centro
from Grafico.ui import (
    Boton,
    CampoTexto,
    capturar,
    dibujar_caja_valor_ciclo,
    dibujar_overlay,
    dibujar_panel,
    tooltip_de_botones,
    rect_boton_etiqueta,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

_LBL_DATOS_COMPACTO = "Datos locales:"


class OverlayOpciones:
    """Opciones globales: nombre, tooltips, emojis, informes y borrado local (TFG)."""

    ANCHO_BTN_CICLO = 40
    ALTO_CTRL = 36
    GAP_CICLO = 8
    ANCHO_CICLO = 200

    _GAP_ZONA_BORRADO = 22
    _GAP_BORRADO_FILAS = 8
    _GAP_BORRADO_COLUMNAS = 16
    _MARGEN_PANEL_INFERIOR = 18
    _GAP_TRAS_INFORMES = 18
    _GAP_LBL_DATOS = 10

    _OFFSETS_NORMAL: dict[str, int] = {
        "titulo": 30,
        "subtitulo": 50,
        "campo_nombre": 92,
        "tooltips_lbl": 148,
        "tooltips_fila": 172,
        "emojis_lbl": 220,
        "emojis_fila": 244,
        "informes_lbl": 292,
        "informes_fila": 316,
    }

    def __init__(
        self,
        fuentes: dict[str, pygame.font.Font],
        *,
        on_cerrar: Callable[[], None],
    ) -> None:
        self.fuentes = fuentes
        self.on_cerrar = on_cerrar
        y_superior, y_inferior = zona_segura_panel_modal()
        self._y_inferior_seguro = y_inferior
        self.panel = pygame.Rect(
            MARGEN,
            y_superior,
            ANCHO - 2 * MARGEN,
            y_inferior - y_superior,
        )
        self._off = dict(self._OFFSETS_NORMAL)
        prefs = cargar_preferencias()
        self.mostrar_tooltips = prefs.mostrar_tooltips
        self.mostrar_emojis = prefs.mostrar_emojis
        self.guardar_informes_txt = prefs.guardar_informes_txt
        self.campo_nombre = CampoTexto(
            pygame.Rect(self.panel.x + 48, 0, self.panel.width - 96, 40),
            texto_inicial=nombre_inicial(),
            placeholder="Nombre del jugador",
            longitud_max=20,
        )
        py = self.panel.y
        self.campo_nombre.rect.y = py + self._off["campo_nombre"]
        self._y_etiquetas = {
            "tooltips": py + self._off["tooltips_lbl"],
            "emojis": py + self._off["emojis_lbl"],
            "informes": py + self._off["informes_lbl"],
        }
        self._y_filas = {
            "tooltips": py + self._off["tooltips_fila"],
            "emojis": py + self._off["emojis_fila"],
            "informes": py + self._off["informes_fila"],
        }
        self._crear_ciclos()
        self._crear_botones_borrado()
        self._reposicionar_campo_nombre()
        self._y_borrado_lbl_dibujo = 0
        self._mostrar_lbl_datos = True
        self.boton_listo = Boton(
            "Listo",
            rect_boton_etiqueta(
                "Listo",
                self.fuentes["menu"],
                x_centro=ANCHO // 2,
                y=0,
                ancho_min=200,
                alto_min=48,
            ),
            self.guardar_y_cerrar,
            tooltip="Guarda los cambios y cierra el panel.",
        )
        self._reposicionar_inferior()

    def _ajustar_altura_panel(self) -> None:
        alto_necesario = (
            self.boton_listo.rect.bottom + self._MARGEN_PANEL_INFERIOR - self.panel.y
        )
        alto_maximo = self._y_inferior_seguro - self.panel.y
        self.panel.height = min(alto_maximo, max(280, alto_necesario))

    def _crear_ciclos(self) -> None:
        self._botones_ciclo: dict[str, tuple[Boton, Boton]] = {}
        for clave, y in self._y_filas.items():
            x_ciclo = ANCHO // 2 - self.ANCHO_CICLO // 2
            rect_izq = pygame.Rect(x_ciclo, y, self.ANCHO_BTN_CICLO, self.ALTO_CTRL)
            rect_der = pygame.Rect(
                x_ciclo + self.ANCHO_CICLO - self.ANCHO_BTN_CICLO,
                y,
                self.ANCHO_BTN_CICLO,
                self.ALTO_CTRL,
            )
            menos = Boton("◀", rect_izq, capturar(self._ciclar, clave))
            mas = Boton("▶", rect_der, capturar(self._ciclar, clave))
            self._botones_ciclo[clave] = (menos, mas)
        self._rects_valor = {
            clave: pygame.Rect(
                x_ciclo + self.ANCHO_BTN_CICLO + self.GAP_CICLO,
                y,
                self.ANCHO_CICLO - 2 * self.ANCHO_BTN_CICLO - 2 * self.GAP_CICLO,
                self.ALTO_CTRL,
            )
            for clave, y in self._y_filas.items()
            for x_ciclo in [ANCHO // 2 - self.ANCHO_CICLO // 2]
        }

    def _crear_botones_borrado(self) -> None:
        """Tres acciones como el TFG (sin export dataset)."""
        fuente_peq = self.fuentes["peque"]
        dir_datos = etiqueta_dir_datos_jugador()
        etiq_txt = etiqueta("Borrar informes y feedback", "🗑")
        etiq_prefs = etiqueta("Restablecer preferencias", "↺")
        etiq_stats = etiqueta("Restablecer estadísticas", "↺")
        self.boton_borrar_txt = Boton(
            etiq_txt,
            rect_boton_etiqueta(etiq_txt, fuente_peq, x_centro=0, y=0, alto_min=36),
            lambda: self._solicitar_borrado("txt"),
            tooltip=f"Elimina informe_*.txt y feedback_*.txt en {dir_datos}/.",
        )
        self.boton_vaciar_preferencias = Boton(
            etiq_prefs,
            rect_boton_etiqueta(etiq_prefs, fuente_peq, x_centro=0, y=0, alto_min=36),
            lambda: self._solicitar_borrado("preferencias"),
            tooltip="Restablece preferencias a valores por defecto.",
        )
        self.boton_vaciar_estadisticas = Boton(
            etiq_stats,
            rect_boton_etiqueta(etiq_stats, fuente_peq, x_centro=0, y=0, alto_min=36),
            lambda: self._solicitar_borrado("estadisticas"),
            tooltip="Restablece estadísticas (Info) e historial (H).",
        )

    def _reposicionar_campo_nombre(self) -> None:
        margen = 48
        x0 = self.panel.x + margen
        y = self.panel.y + self._off["campo_nombre"]
        self.campo_nombre.rect.topleft = (x0, y)
        self.campo_nombre.rect.width = self.panel.width - 2 * margen

    def _y_inferior_fila_informes(self) -> int:
        return self.panel.y + self._off["informes_fila"] + self.ALTO_CTRL

    def _colocar_fila_dos_botones(self, izq: Boton, der: Boton, y: int) -> int:
        gap = self._GAP_BORRADO_COLUMNAS
        margen = 48
        ancho_util = self.panel.width - 2 * margen
        col_w = max(120, (ancho_util - gap) // 2)
        izq.rect.width = col_w
        der.rect.width = col_w
        alto_fila = max(izq.rect.height, der.rect.height)
        total = col_w + gap + col_w
        x0 = ANCHO // 2 - total // 2
        izq.rect.topleft = (x0, y)
        der.rect.topleft = (x0 + col_w + gap, y)
        izq.rect.centery = y + alto_fila // 2
        der.rect.centery = y + alto_fila // 2
        return alto_fila

    def _colocar_datos_locales(self, y: int) -> int:
        """Como el TFG sin export: informes arriba; preferencias | estadísticas abajo."""
        margen = 48
        self.boton_borrar_txt.rect.width = self.panel.width - 2 * margen
        self.boton_borrar_txt.rect.midtop = (ANCHO // 2, y)
        y2 = y + self.boton_borrar_txt.rect.height + self._GAP_BORRADO_FILAS
        alto2 = self._colocar_fila_dos_botones(
            self.boton_vaciar_preferencias, self.boton_vaciar_estadisticas, y2
        )
        return self.boton_borrar_txt.rect.height + self._GAP_BORRADO_FILAS + alto2

    def _reposicionar_inferior(self) -> None:
        fuente_peq = self.fuentes["peque"]
        y = self._y_inferior_fila_informes() + self._GAP_TRAS_INFORMES
        self._mostrar_lbl_datos = True
        self._y_borrado_lbl_dibujo = y
        y += fuente_peq.get_height() + self._GAP_LBL_DATOS
        alto_bloque = self._colocar_datos_locales(y)
        y += alto_bloque + self._GAP_ZONA_BORRADO
        self.boton_listo.rect.midtop = (ANCHO // 2, y)
        self._ajustar_altura_panel()

    def _ciclar(self, clave: str) -> None:
        if clave == "tooltips":
            self.mostrar_tooltips = ciclar_tooltips(self.mostrar_tooltips)
        elif clave == "emojis":
            self.mostrar_emojis = ciclar_emojis(self.mostrar_emojis)
        elif clave == "informes":
            self.guardar_informes_txt = ciclar_guardar_informes(self.guardar_informes_txt)

    def _solicitar_borrado(self, accion: str) -> None:
        # Silencioso como el TFG (sin mensaje verde).
        if accion == "txt":
            borrar_txt_feedback()
            return
        if accion == "preferencias":
            vaciar_preferencias_locales()
            prefs = Preferencias()
            self.mostrar_tooltips = prefs.mostrar_tooltips
            self.mostrar_emojis = prefs.mostrar_emojis
            self.guardar_informes_txt = prefs.guardar_informes_txt
            self.campo_nombre.texto = ""
            return
        if accion == "estadisticas":
            vaciar_estadisticas_locales()
            vaciar_historial_local()

    def _texto_valor(self, clave: str) -> str:
        if clave == "tooltips":
            return "Sí" if self.mostrar_tooltips else "No"
        if clave == "emojis":
            return "Sí" if self.mostrar_emojis else "No"
        if clave == "informes":
            return "Sí" if self.guardar_informes_txt else "No"
        return ""

    def guardar_y_cerrar(self) -> None:
        efectivo = nombre_efectivo(self.campo_nombre.texto)
        guardar_preferencias(
            Preferencias(
                nombre_jugador="" if es_anonimo(efectivo) else efectivo,
                mostrar_tooltips=self.mostrar_tooltips,
                mostrar_emojis=self.mostrar_emojis,
                guardar_informes_txt=self.guardar_informes_txt,
            )
        )
        self.on_cerrar()

    def _botones(self) -> list[Boton]:
        out = [
            self.boton_listo,
            self.boton_borrar_txt,
            self.boton_vaciar_preferencias,
            self.boton_vaciar_estadisticas,
        ]
        for par in self._botones_ciclo.values():
            out.extend(par)
        return out

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if evento.type == pygame.MOUSEMOTION:
            for boton in self._botones():
                boton.actualizar_hover(evento.pos)
            return
        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            if self.campo_nombre.manejar_evento(evento):
                return
            self.campo_nombre.desactivar()
            for boton in self._botones():
                if boton.manejar_click(evento.pos):
                    return
            return
        if evento.type == pygame.KEYDOWN and self.campo_nombre.activo:
            self.campo_nombre.manejar_evento(evento)

    def campo_texto_activo(self) -> bool:
        return self.campo_nombre.activo

    def dibujar(self, superficie: pygame.Surface) -> None:
        self._reposicionar_inferior()
        dibujar_overlay(superficie)
        dibujar_panel(superficie, self.panel, color=COLOR_BOTON)
        rect_titulo = dibujar_texto_centro(
            superficie,
            "OPCIONES",
            (ANCHO // 2, self.panel.y + self._off["titulo"]),
            self.fuentes["titulo"],
            (25, 25, 30),
            bold=True,
        )
        fuente_peq = self.fuentes["peque"]
        # Offset TFG (50) asume tipografía más baja; con la Font real dejamos aire.
        y_sub = max(self.panel.y + self._off["subtitulo"], rect_titulo.bottom + 4)
        dibujar_texto(
            superficie,
            "Ajustes de esta instalación (se guardan en el equipo).",
            fuente_peq,
            COLOR_ETIQUETA_PANEL,
            midtop=(ANCHO // 2, y_sub),
        )
        self.campo_nombre.dibujar(superficie, self.fuentes["menu"])

        etiquetas = {
            "tooltips": "Ayudas al pasar el ratón:",
            "emojis": "Emojis en botones y barra:",
            "informes": "Guardar informes .txt al terminar:",
        }
        for clave in self._y_filas:
            dibujar_texto(
                superficie,
                etiquetas[clave],
                fuente_peq,
                COLOR_ETIQUETA_PANEL,
                midtop=(ANCHO // 2, self._y_etiquetas[clave]),
            )
            dibujar_caja_valor_ciclo(
                superficie,
                self._rects_valor[clave],
                self._texto_valor(clave),
                fuente_peq,
            )
            menos, mas = self._botones_ciclo[clave]
            menos.dibujar(superficie, self.fuentes["menu"])
            mas.dibujar(superficie, self.fuentes["menu"])

        if self._mostrar_lbl_datos:
            dibujar_texto(
                superficie,
                _LBL_DATOS_COMPACTO,
                fuente_peq,
                COLOR_ETIQUETA_PANEL,
                midtop=(ANCHO // 2, self._y_borrado_lbl_dibujo),
            )

        self.boton_borrar_txt.dibujar(superficie, fuente_peq)
        self.boton_vaciar_preferencias.dibujar(superficie, fuente_peq)
        self.boton_vaciar_estadisticas.dibujar(superficie, fuente_peq)
        self.boton_listo.dibujar(superficie, self.fuentes["menu"])

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones(self._botones())
