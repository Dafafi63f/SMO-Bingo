"""Bucle principal pygame (barra fija + overlays como el TFG)."""

from __future__ import annotations

import pygame

from Comun.goals import SetCombined
from Comun.preferencias import ModoTimer, DURACION_MIN_DEFECTO, MODO_TIMER_DEFECTO, nombre_efectivo, cargar_preferencias
from Comun.semillas import semilla_diaria, semilla_partida_aleatoria
from Grafico.atajos_teclado import campo_texto_activo, desactivar_campos_texto
from Grafico.barra import (
    TOOLTIP_DURANTE_OPCIONES,
    TOOLTIP_DURANTE_PANEL,
    TOOLTIP_DURANTE_PARTIDA,
    TOOLTIP_DURANTE_PAUSA,
    TOOLTIPS_BARRA,
    crear_botones_iconos_fijos,
    dibujar_icono_fijo,
    refrescar_etiquetas_barra,
    tooltip_barra,
)
from Grafico.overlays import (
    OverlayOpciones,
    OverlayPanel,
    OverlayPausa,
    overlay_ayuda,
    overlay_historial,
    overlay_info,
)
from Grafico.mapa import PantallaMapa
from Grafico.pantallas import (
    Pantalla,
    PantallaMenu,
    PantallaPartida,
    crear_fuentes,
    crear_partida,
)
from Grafico.pantallas_diarios import PantallaDiarios
from Grafico.pantallas_feedback import PantallaFeedback
from Grafico.tema import ALTO, ANCHO, FPS, TITULO_VENTANA
from Grafico.ui import dibujar_tooltip

from propia_cache import registrar_modulo

registrar_modulo(__file__)


class Aplicacion:
    def __init__(self, combined: SetCombined) -> None:
        pygame.init()
        pygame.display.set_caption(TITULO_VENTANA)
        self.pantalla_surf = pygame.display.set_mode((ANCHO, ALTO))
        self.clock = pygame.time.Clock()
        self.fuentes = crear_fuentes()
        self.combined = combined
        self.en_ejecucion = True
        self.pantalla: Pantalla = self._menu()
        self._anterior: Pantalla | None = None
        self._cartas: PantallaPartida | None = None
        self._pausa: OverlayPausa | None = None
        self._opciones: OverlayOpciones | None = None
        self._panel: OverlayPanel | None = None
        self._panel_tipo: str | None = None
        self._botones_fijos = crear_botones_iconos_fijos(
            {
                "pausa": self._toggle_pausa,
                "diarios": self._abrir_diarios,
                "info": lambda: self._toggle_panel("info"),
                "feedback": self._abrir_feedback,
                "opciones": self._toggle_opciones,
            }
        )

    def _menu(self) -> PantallaMenu:
        return PantallaMenu(
            self.fuentes,
            self.combined,
            al_jugar=self._iniciar_partida,
            al_salir=self._salir,
        )

    def _salir(self) -> None:
        self.en_ejecucion = False

    def _iniciar_partida(
        self, nombre: str, seed: int, duracion_s: float, modo_timer: ModoTimer
    ) -> None:
        self._cerrar_overlays()
        self._anterior = None
        partida = crear_partida(
            self.combined,
            seed,
            duracion_s,
            nombre_jugador=nombre,
            modo_timer=modo_timer,
        )
        self.pantalla = PantallaPartida(
            self.fuentes,
            partida,
            al_menu=self._ir_menu,
            al_repetir=lambda: self._repetir_partida(partida),
            al_nueva=lambda: self._nueva_partida(partida),
            al_mapa=self._toggle_mapa,
        )
        self._cartas = self.pantalla

    def _repetir_partida(self, previa: object) -> None:
        from Comun.partida import PartidaRush

        assert isinstance(previa, PartidaRush)
        self._iniciar_partida(
            previa.nombre_jugador,
            previa.tablero.seed,
            previa.duracion_s,
            previa.modo_timer,
        )

    def _nueva_partida(self, previa: object) -> None:
        from Comun.partida import PartidaRush

        assert isinstance(previa, PartidaRush)
        self._iniciar_partida(
            previa.nombre_jugador,
            semilla_partida_aleatoria(),
            previa.duracion_s,
            previa.modo_timer,
        )

    def _iniciar_partida_diaria(self) -> None:
        prefs = cargar_preferencias()
        nombre = nombre_efectivo(prefs.nombre_jugador)
        dur_s = float(DURACION_MIN_DEFECTO * 60)
        self._iniciar_partida(nombre, semilla_diaria(), dur_s, MODO_TIMER_DEFECTO)

    def _iniciar_partida_aleatoria_diarios(self) -> None:
        prefs = cargar_preferencias()
        nombre = nombre_efectivo(prefs.nombre_jugador)
        dur_s = float(DURACION_MIN_DEFECTO * 60)
        self._iniciar_partida(nombre, semilla_partida_aleatoria(), dur_s, MODO_TIMER_DEFECTO)

    def _ir_menu(self) -> None:
        self._cerrar_overlays()
        self._anterior = None
        self._cartas = None
        self.pantalla = self._menu()

    def _cerrar_overlays(self) -> None:
        partida = self._partida_activa()
        if partida is not None:
            partida.reanudar()
        self._pausa = None
        self._opciones = None
        self._panel = None
        self._panel_tipo = None
        refrescar_etiquetas_barra(self._botones_fijos)

    def _cerrar_opciones(self) -> None:
        self._opciones = None
        refrescar_etiquetas_barra(self._botones_fijos)
        if isinstance(self.pantalla, PantallaMenu):
            self.pantalla = self._menu()

    def _cerrar_opciones_guardando(self) -> None:
        if self._opciones is not None:
            self._opciones.guardar_y_cerrar()
        else:
            self._cerrar_opciones()

    def _cerrar_panel(self) -> None:
        self._panel = None
        self._panel_tipo = None

    def _partida_activa(self):
        if isinstance(self.pantalla, PantallaPartida):
            return self.pantalla.partida
        if isinstance(self.pantalla, PantallaMapa):
            return self.pantalla.partida
        if self._cartas is not None:
            return self._cartas.partida
        return None

    def _en_partida(self) -> bool:
        if isinstance(self.pantalla, (PantallaPartida, PantallaMapa)):
            return self.pantalla.en_partida()
        return False

    def _en_feedback(self) -> bool:
        return isinstance(self.pantalla, PantallaFeedback)

    def _en_diarios(self) -> bool:
        return isinstance(self.pantalla, PantallaDiarios)

    def _overlay_bloqueante(self) -> bool:
        return (
            self._pausa is not None
            or self._opciones is not None
            or self._panel is not None
        )

    def _titulo_contexto_pausa(self) -> str:
        if self._opciones is not None:
            return "Opciones"
        if self._panel is not None:
            return {
                "ayuda": "Ayuda",
                "historial": "Historial",
                "info": "Info",
            }.get(self._panel_tipo or "", self.pantalla.titulo_pausa())
        return self.pantalla.titulo_pausa()

    def _abrir_feedback(self) -> None:
        if self._en_feedback():
            self._restaurar_anterior()
            return
        # Como el TFG: no desde opciones; desde pausa se cierra la pausa.
        if self._opciones is not None:
            return
        if self._en_partida() and self._pausa is None:
            return
        desactivar_campos_texto(self.pantalla, self._opciones)
        self._pausa = None
        self._cerrar_panel()
        self._anterior = self.pantalla
        self.pantalla = PantallaFeedback(volver=self._restaurar_anterior)

    def _abrir_diarios(self) -> None:
        # Toggle: si ya estás en diarios, vuelves a la pantalla anterior.
        if self._en_diarios():
            self._restaurar_anterior()
            return
        if self._pausa is not None or self._opciones is not None:
            return
        if self._en_partida():
            return
        desactivar_campos_texto(self.pantalla)
        self._cerrar_panel()
        self._anterior = self.pantalla
        self.pantalla = PantallaDiarios(
            al_jugar_diario=self._iniciar_partida_diaria,
            al_jugar_aleatorio=self._iniciar_partida_aleatoria_diarios,
            al_volver=self._restaurar_anterior,
        )

    def _toggle_opciones(self) -> None:
        # Toggle overlay: segundo clic en opciones cierra y deja la pantalla de debajo.
        if self._pausa is not None:
            return
        if self._en_partida():
            return
        if self._panel is not None:
            self._cerrar_panel()
        if self._opciones is not None:
            self._cerrar_opciones_guardando()
            return
        desactivar_campos_texto(self.pantalla)
        self._opciones = OverlayOpciones(
            self.fuentes, on_cerrar=self._cerrar_opciones
        )

    def _abrir_pausa(self) -> None:
        if self._pausa is not None:
            return
        desactivar_campos_texto(self.pantalla, self._opciones)
        partida = self._partida_activa()
        if partida is not None:
            if partida.fase.name == "TERMINADA":
                return
            partida.pausar()
        en_partida = self._en_partida() and self._opciones is None and self._panel is None
        self._pausa = OverlayPausa(
            self.fuentes,
            en_partida=en_partida,
            titulo_contexto=self._titulo_contexto_pausa(),
            on_continuar=self._continuar_pausa,
            on_menu=self._ir_menu,
            on_salir=self._salir,
        )

    def _toggle_pausa(self) -> None:
        if self._pausa is not None:
            self._continuar_pausa()
            return
        self._abrir_pausa()

    def _continuar_pausa(self) -> None:
        if self._opciones is None and self._panel is None:
            partida = self._partida_activa()
            if partida is not None:
                partida.reanudar()
        self._pausa = None

    def _restaurar_anterior(self) -> None:
        if self._anterior is not None:
            self.pantalla = self._anterior
            self._anterior = None
        else:
            self.pantalla = self._menu()

    def _toggle_panel(self, tipo: str) -> None:
        # Toggle: mismo panel otra vez → cierra y vuelves a lo de debajo.
        if self._pausa is not None:
            return
        if self._opciones is not None:
            return
        if self._en_partida():
            return
        desactivar_campos_texto(self.pantalla)
        if self._panel is not None and self._panel_tipo == tipo:
            self._cerrar_panel()
            return
        if tipo == "ayuda":
            self._panel = overlay_ayuda(self.fuentes, self._cerrar_panel)
        elif tipo == "historial":
            self._panel = overlay_historial(self.fuentes, self._cerrar_panel)
        elif tipo == "info":
            self._panel = overlay_info(
                self.fuentes,
                combined_nombre=self.combined.set_name,
                n_objetivos=len(self.combined.objectives),
                archivo=self.combined.path.name,
                on_cerrar=self._cerrar_panel,
            )
        else:
            return
        self._panel_tipo = tipo

    def _mostrar_cartas(self) -> None:
        if self._cartas is not None:
            self.pantalla = self._cartas

    def _tras_respuesta_mapa(self) -> None:
        """Si la run acaba en el mapa, vuelve a cartas para el resumen."""
        partida = self._partida_activa()
        if partida is not None and partida.fase.name == "TERMINADA":
            self._mostrar_cartas()

    def _abandonar_desde_mapa(self) -> None:
        if self._cartas is None:
            return
        self._cartas._abandonar()
        self._mostrar_cartas()

    def _toggle_mapa(self) -> None:
        """Alterna vista cartas ↔ mapa (misma partida)."""
        if self._pausa is not None or self._opciones is not None:
            return
        if isinstance(self.pantalla, PantallaMapa):
            self._mostrar_cartas()
            return
        if not isinstance(self.pantalla, PantallaPartida):
            return
        if not self.pantalla.en_partida():
            return
        if self.pantalla.partida.fase.name == "TERMINADA":
            return
        if self._panel is not None:
            self._cerrar_panel()
        self._cartas = self.pantalla
        cartas = self.pantalla
        self.pantalla = PantallaMapa(
            self.fuentes,
            cartas.partida,
            on_responder=cartas.responder,
            feedback_eleccion=cartas.indice_feedback,
            al_cartas=self._toggle_mapa,
            al_actualizar=cartas.actualizar,
            al_abandonar=self._abandonar_desde_mapa,
            on_tras_respuesta=self._tras_respuesta_mapa,
        )

    def _tipo_barra_permitido(self, tipo: str) -> bool:
        """
        - Menú / diarios / feedback: barra completa
        - Partida: solo pausa
        - Pausa: pausa + feedback
        - Opciones: pausa + opciones
        - Info / ayuda / historial: pausa + info
          (A/H también hacen toggle del mismo panel)
        """
        if self._opciones is not None:
            return tipo in ("pausa", "opciones")
        if self._pausa is not None:
            return tipo in ("pausa", "feedback")
        if self._panel is not None:
            # Ayuda/historial/info: mismo trato; info en barra cierra o cambia panel.
            if self._panel_tipo in ("ayuda", "historial", "info"):
                return tipo in ("pausa", "info")
            return tipo == "pausa"
        if self._en_partida():
            return tipo == "pausa"
        return True

    def _actualizar_estado_barra(self) -> None:
        refrescar_etiquetas_barra(self._botones_fijos)
        en_partida = self._en_partida()
        for boton, tipo in self._botones_fijos:
            permitido = self._tipo_barra_permitido(tipo)
            boton.activo = permitido
            if not permitido:
                boton.hover = False
                if self._opciones is not None:
                    boton.tooltip = TOOLTIP_DURANTE_OPCIONES
                elif self._pausa is not None:
                    boton.tooltip = TOOLTIP_DURANTE_PAUSA
                elif self._panel is not None:
                    boton.tooltip = TOOLTIP_DURANTE_PANEL
                elif en_partida:
                    boton.tooltip = TOOLTIP_DURANTE_PARTIDA
                else:
                    boton.tooltip = TOOLTIPS_BARRA.get(tipo, boton.tooltip)
            else:
                boton.tooltip = TOOLTIPS_BARRA.get(tipo, boton.tooltip)

    def _manejar_barra(self, evento: pygame.event.Event) -> bool:
        if evento.type == pygame.MOUSEMOTION:
            for boton, _tipo in self._botones_fijos:
                boton.actualizar_hover(evento.pos)
            return False
        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for boton, _tipo in self._botones_fijos:
                if boton.activo and boton.rect.collidepoint(evento.pos):
                    boton.manejar_click(evento.pos)
                    return True
        if evento.type == pygame.KEYDOWN:
            # Con foco en un campo: no disparar atajos (Esc/letras van al campo).
            if campo_texto_activo(self.pantalla, self._opciones):
                return False
            if evento.key == pygame.K_ESCAPE:
                self._toggle_pausa()
                return True
            if self._pausa is not None:
                if evento.key == pygame.K_f and self._tipo_barra_permitido("feedback"):
                    self._abrir_feedback()
                    return True
                return False
            if evento.key == pygame.K_o and (
                self._tipo_barra_permitido("opciones") or self._opciones is not None
            ):
                self._toggle_opciones()
                return True
            if evento.key == pygame.K_d and self._tipo_barra_permitido("diarios"):
                self._abrir_diarios()
                return True
            # A/H: toggle ayuda/historial (segunda pulsación cierra y vuelve).
            if evento.key == pygame.K_a and self._pausa is None and self._opciones is None and not self._en_partida():
                self._toggle_panel("ayuda")
                return True
            if evento.key == pygame.K_h and self._pausa is None and self._opciones is None and not self._en_partida():
                self._toggle_panel("historial")
                return True
            if evento.key == pygame.K_i and (
                self._tipo_barra_permitido("info") or self._panel_tipo in ("info", "ayuda", "historial")
            ):
                self._toggle_panel("info")
                return True
            if evento.key == pygame.K_f and self._tipo_barra_permitido("feedback"):
                self._abrir_feedback()
                return True
            if evento.key == pygame.K_m and self._en_partida():
                self._toggle_mapa()
                return True
        return False

    def ejecutar(self) -> None:
        while self.en_ejecucion:
            dt = self.clock.tick(FPS) / 1000.0
            for evento in pygame.event.get():
                if evento.type == pygame.QUIT:
                    self.en_ejecucion = False
                    continue
                if self._manejar_barra(evento):
                    continue
                if self._pausa is not None:
                    self._pausa.manejar_evento(evento)
                    continue
                if self._opciones is not None:
                    self._opciones.manejar_evento(evento)
                    continue
                if self._panel is not None:
                    self._panel.manejar_evento(evento)
                    continue
                self.pantalla.manejar_evento(evento)

            if not self._overlay_bloqueante():
                self.pantalla.actualizar(dt)

            self._actualizar_estado_barra()
            self.pantalla.dibujar(self.pantalla_surf)
            if self._opciones is not None:
                self._opciones.dibujar(self.pantalla_surf)
            if self._panel is not None:
                self._panel.dibujar(self.pantalla_surf)
            if self._pausa is not None:
                self._pausa.dibujar(self.pantalla_surf)

            for boton, tipo in self._botones_fijos:
                dibujar_icono_fijo(self.pantalla_surf, self.fuentes["boton"], boton, tipo)
            tip = self._tooltip_activo()
            if tip is not None:
                dibujar_tooltip(
                    self.pantalla_surf, self.fuentes["peque"], tip[0], tip[1]
                )

            pygame.display.flip()
        pygame.quit()

    def _tooltip_activo(self) -> tuple[pygame.Rect, str] | None:
        """Capa superior primero; la barra fija siempre puede aportar ayuda."""
        tip = tooltip_barra(self._botones_fijos)
        if tip is not None:
            return tip
        if self._pausa is not None:
            return self._pausa.tooltip_hover()
        if self._opciones is not None:
            return self._opciones.tooltip_hover()
        if self._panel is not None:
            return self._panel.tooltip_hover()
        return self.pantalla.tooltip_hover()
