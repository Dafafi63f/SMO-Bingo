#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI básica del Simulador Rush (barra, atajos con foco, menú). Requiere pygame-ce."""

from __future__ import annotations

import unittest
from typing import TYPE_CHECKING, Any

from Tests.simulator_support import (
    ensure_simulator_path,
    pygame_disponible,
    preparar_pygame_dummy,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

ensure_simulator_path()

_REQUIERE_PYGAME = unittest.skipUnless(
    pygame_disponible(),
    "Instala pygame-ce: pip install -r Simulator/requirements.txt",
)

if TYPE_CHECKING:
    from Comun.goals import SetCombined
    from Grafico.app import Aplicacion
    from Grafico.pantallas import PantallaMenu, PantallaPartida


@_REQUIERE_PYGAME
class TestCampoTexto(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        preparar_pygame_dummy()

    def test_escritura_y_esc_quita_foco(self) -> None:
        import pygame

        from Grafico.ui import CampoTexto

        campo = CampoTexto(pygame.Rect(0, 0, 200, 36), longitud_max=20)
        campo.activo = True
        campo.manejar_evento(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, unicode="a", mod=0)
        )
        self.assertEqual(campo.texto, "a")
        campo.manejar_evento(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0)
        )
        self.assertFalse(campo.activo)

    def test_solo_digitos(self) -> None:
        import pygame

        from Grafico.ui import CampoTexto

        campo = CampoTexto(pygame.Rect(0, 0, 200, 36), solo_digitos=True)
        campo.activo = True
        campo.manejar_evento(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, unicode="a", mod=0)
        )
        self.assertEqual(campo.texto, "")
        campo.manejar_evento(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1, unicode="1", mod=0)
        )
        self.assertEqual(campo.texto, "1")


@_REQUIERE_PYGAME
class TestAppBarraYAtajos(unittest.TestCase):
    combined: SetCombined
    _Aplicacion: type[Aplicacion]

    @classmethod
    def setUpClass(cls) -> None:
        preparar_pygame_dummy()
        from Comun.goals import cargar_combined
        from Grafico.app import Aplicacion

        cls.combined = cargar_combined()
        cls._Aplicacion = Aplicacion

    def setUp(self) -> None:
        self.app = self._Aplicacion(self.combined)

    def tearDown(self) -> None:
        self.app.en_ejecucion = False

    def _menu(self) -> PantallaMenu:
        from Grafico.pantallas import PantallaMenu

        self.assertIsInstance(self.app.pantalla, PantallaMenu)
        assert isinstance(self.app.pantalla, PantallaMenu)
        return self.app.pantalla

    def test_barra_cinco_iconos(self) -> None:
        from Grafico.barra import TIPOS_BARRA

        self.assertEqual(len(self.app._botones_fijos), 5)
        self.assertEqual(tuple(t for _, t in self.app._botones_fijos), TIPOS_BARRA)

    def test_atajo_letra_bloqueado_con_campo_activo(self) -> None:
        import pygame

        self._menu().campo_nombre.activo = True
        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_o, unicode="o", mod=0)
        self.assertFalse(self.app._manejar_barra(ev))
        self.assertIsNone(self.app._opciones)

    def test_esc_con_campo_activo_no_abre_pausa(self) -> None:
        import pygame

        self._menu().campo_nombre.activo = True
        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0)
        self.assertFalse(self.app._manejar_barra(ev))
        self.assertIsNone(self.app._pausa)

    def test_esc_sin_campo_abre_pausa(self) -> None:
        import pygame

        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0)
        self.assertTrue(self.app._manejar_barra(ev))
        self.assertIsNotNone(self.app._pausa)

    def test_matriz_barra_en_partida_solo_pausa(self) -> None:
        from Grafico.pantallas import PantallaPartida, crear_partida

        partida = crear_partida(self.combined, seed=9, duracion_s=60.0)
        self.app.pantalla = PantallaPartida(
            self.app.fuentes, partida, al_menu=self.app._ir_menu
        )
        self.assertTrue(self.app._tipo_barra_permitido("pausa"))
        self.assertFalse(self.app._tipo_barra_permitido("diarios"))
        self.assertFalse(self.app._tipo_barra_permitido("opciones"))

    def test_abrir_diarios_y_toggle_vuelve(self) -> None:
        from Grafico.pantallas import PantallaMenu
        from Grafico.pantallas_diarios import PantallaDiarios

        self.assertIsInstance(self.app.pantalla, PantallaMenu)
        self.app._abrir_diarios()
        self.assertIsInstance(self.app.pantalla, PantallaDiarios)
        self.app._abrir_diarios()
        self.assertIsInstance(self.app.pantalla, PantallaMenu)


@_REQUIERE_PYGAME
class TestPantallaMenuTeclado(unittest.TestCase):
    fuentes: dict[str, Any]
    combined: SetCombined

    @classmethod
    def setUpClass(cls) -> None:
        preparar_pygame_dummy()
        from Comun.goals import cargar_combined
        from Grafico.pantallas import PantallaMenu, crear_fuentes

        cls.fuentes = crear_fuentes()
        cls.combined = cargar_combined()

    def test_return_con_foco_solo_blur(self) -> None:
        import pygame

        from Grafico.pantallas import PantallaMenu

        jugadas: list[object] = []
        menu = PantallaMenu(
            self.fuentes,
            self.combined,
            al_jugar=lambda *a: jugadas.append(a),
            al_salir=lambda: None,
        )
        menu.campo_nombre.activo = True
        menu.manejar_evento(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r", mod=0)
        )
        self.assertEqual(jugadas, [])
        self.assertFalse(menu.campo_nombre.activo)


@_REQUIERE_PYGAME
class TestPantallaPartidaQuiz(unittest.TestCase):
    fuentes: dict[str, Any]
    combined: SetCombined

    @classmethod
    def setUpClass(cls) -> None:
        preparar_pygame_dummy()
        from Comun.goals import cargar_combined
        from Grafico.pantallas import crear_fuentes

        cls.fuentes = crear_fuentes()
        cls.combined = cargar_combined()

    def test_skip_sigue_disponible(self) -> None:
        from Grafico.pantallas import PantallaPartida, crear_partida

        partida = crear_partida(self.combined, seed=11, duracion_s=60.0)
        partida.respuesta_correcta = 3
        partida.respuestas_correctas = (3,)
        scr = PantallaPartida(self.fuentes, partida, al_menu=lambda: None)
        self.assertEqual(len(scr.botones_opcion), 4)
        skip_btn = scr.botones_opcion[3]
        self.assertIsNotNone(skip_btn.on_click)
        assert skip_btn.on_click is not None
        skip_btn.on_click()
        scr._cerrar_feedback_y_aplicar()
        self.assertEqual(len(scr.botones_opcion), 4)
        self.assertEqual(scr.botones_opcion[3].letra, "D")
        partida.respuesta_correcta = 3
        partida.respuestas_correctas = (3,)
        skip_btn = scr.botones_opcion[3]
        self.assertIsNotNone(skip_btn.on_click)
        assert skip_btn.on_click is not None
        skip_btn.on_click()
        scr._cerrar_feedback_y_aplicar()
        self.assertEqual(len(scr.botones_opcion), 4)
        self.assertEqual(partida.skips, 2)

    def test_feedback_avanza_por_temporizador(self) -> None:
        """Tras responder, el set avanza solo al cumplirse la espera TFG."""
        import time

        from Grafico.feedback_partida import SEGUNDOS_FEEDBACK_ACIERTO
        from Grafico.pantallas import PantallaPartida, crear_partida

        partida = crear_partida(self.combined, seed=11, duracion_s=60.0)
        partida.respuesta_correcta = 0
        partida.respuestas_correctas = (0,)
        scr = PantallaPartida(self.fuentes, partida, al_menu=lambda: None)
        set_antes = partida.set_actual
        scr.responder(0)
        self.assertTrue(scr._en_feedback)
        self.assertEqual(partida.set_actual, set_antes)
        scr._inicio_feedback = time.monotonic() - (SEGUNDOS_FEEDBACK_ACIERTO + 0.05)
        scr.actualizar(0.016)
        self.assertFalse(scr._en_feedback)
        self.assertEqual(partida.set_actual, set_antes + 1)


@_REQUIERE_PYGAME
class TestOverlayPanelScroll(unittest.TestCase):
    fuentes: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        preparar_pygame_dummy()
        from Grafico.pantallas import crear_fuentes

        cls.fuentes = crear_fuentes()

    def test_rueda_desplaza_contenido_largo(self) -> None:
        import pygame

        from Grafico.overlays import OverlayPanel

        panel = OverlayPanel(
            self.fuentes,
            titulo="INFO",
            lineas=[f"  Linea {i}" for i in range(60)],
            on_cerrar=lambda: None,
        )
        self.assertGreater(panel._max_scroll(), 0)
        panel.manejar_evento(pygame.event.Event(pygame.MOUSEWHEEL, y=-2))
        self.assertGreater(panel.scroll, 0)
        panel.manejar_evento(pygame.event.Event(pygame.MOUSEWHEEL, y=20))
        self.assertEqual(panel.scroll, 0)


@_REQUIERE_PYGAME
class TestMapaPartida(unittest.TestCase):
    combined: SetCombined
    _Aplicacion: type[Aplicacion]

    @classmethod
    def setUpClass(cls) -> None:
        preparar_pygame_dummy()
        from Comun.goals import cargar_combined
        from Grafico.app import Aplicacion

        cls.combined = cargar_combined()
        cls._Aplicacion = Aplicacion

    def setUp(self) -> None:
        from Grafico.pantallas import PantallaPartida, crear_partida

        self.app = self._Aplicacion(self.combined)
        partida = crear_partida(self.combined, seed=7, duracion_s=60.0)
        self.app.pantalla = PantallaPartida(
            self.app.fuentes,
            partida,
            al_menu=self.app._ir_menu,
            al_mapa=self.app._toggle_mapa,
        )

    def tearDown(self) -> None:
        self.app.en_ejecucion = False

    def _cartas_vista(self) -> PantallaPartida:
        from Grafico.pantallas import PantallaPartida

        self.assertIsInstance(self.app.pantalla, PantallaPartida)
        assert isinstance(self.app.pantalla, PantallaPartida)
        return self.app.pantalla

    def test_atajo_m_cambia_vista_cartas_mapa(self) -> None:
        import pygame

        from Comun.partida import FasePartida
        from Grafico.mapa import PantallaMapa
        from Grafico.pantallas import PantallaPartida

        self.app._cartas = self._cartas_vista()
        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, unicode="m", mod=0)
        self.assertTrue(self.app._manejar_barra(ev))
        self.assertIsInstance(self.app.pantalla, PantallaMapa)
        assert isinstance(self.app.pantalla, PantallaMapa)
        self.assertIs(self.app.pantalla.partida.fase, FasePartida.JUGANDO)

        self.assertTrue(self.app._manejar_barra(ev))
        self.assertIs(self._cartas_vista().partida.fase, FasePartida.JUGANDO)

    def test_mapa_muestra_cuatro_columnas_y_pasos(self) -> None:
        from Grafico.mapa import PantallaMapa, _N_COLS

        partida = self._cartas_vista().partida
        for _ in range(3):
            idx = partida.respuesta_correcta
            partida.aplicar_respuesta(idx)
        vista = PantallaMapa(
            self.app.fuentes,
            partida,
            on_responder=lambda _i: None,
            feedback_eleccion=lambda: None,
            al_cartas=lambda: None,
            al_actualizar=lambda _dt: None,
        )
        self.assertEqual(_N_COLS, 4)
        self.assertEqual(vista._n_cols(), 4)
        self.assertGreaterEqual(len(vista.pasos), 3)
        self.assertEqual(len(vista.pasos[0].celdas), 3)
        self.assertIsNone(vista.pasos[-1].eleccion)
        letra, l1, l2 = vista._lineas_col(vista.pasos[-1], 3)
        self.assertEqual(letra, "D")
        self.assertEqual(l1, "Skip")
        self.assertEqual(l2, "Saltar set")

    def test_mapa_abreviia_ground_pound_como_gp(self) -> None:
        from Grafico.mapa import _texto_celda_mapa

        self.assertEqual(
            _texto_celda_mapa("2 Sand Ground Pound Moons", kingdom="sand"),
            "2 Sand GP Moons",
        )
        self.assertEqual(_texto_celda_mapa("7 Ground Pound Moons"), "7 GP Moons")

    def test_mapa_abreviia_koopa_trace_walking(self) -> None:
        from Grafico.mapa import _texto_celda_mapa

        self.assertEqual(
            _texto_celda_mapa("1 Koopa Trace-Walking Moon", kingdom="sand"),
            "1 Koopa Moon",
        )
        self.assertEqual(
            _texto_celda_mapa("2 Koopa Trace-Walking Moons", kingdom="snow"),
            "2 Koopa Moons",
        )

    def test_mapa_abreviia_regional_coins(self) -> None:
        from Comun.emojis_ui import texto_goal_ui
        from Grafico.mapa import _texto_celda_mapa

        self.assertEqual(
            texto_goal_ui("8 Sand Tostarena Regional Coins", kingdom="sand"),
            "8 Tostarena Regionals",
        )
        self.assertEqual(
            _texto_celda_mapa("12 Sand Ruins Regional Coins", kingdom="sand"),
            "12 Ruins Regionals",
        )
        self.assertEqual(
            texto_goal_ui("1 Cap Regional Coin", kingdom="cap"),
            "1 Regional",
        )
        self.assertEqual(
            texto_goal_ui("All Regional Coins in 2 Kingdoms"),
            "All Regionals in 2 Kingdoms",
        )
        # Con reino arriba → se quita del texto.
        self.assertEqual(
            texto_goal_ui("Cascade Moon Rock", kingdom="cascade"),
            "Moon Rock",
        )
        # GP de reino: no quitar Sand (confundible con GP global).
        self.assertEqual(
            texto_goal_ui("2 Sand Ground Pound Moons"),
            "2 Sand GP Moons",
        )
        self.assertEqual(
            _texto_celda_mapa("4 Sand Ground Pound Moons", kingdom="sand"),
            "4 Sand GP Moons",
        )
        self.assertEqual(
            _texto_celda_mapa("1 Seed Moon (No Time Travel)", kingdom="sand"),
            "1 Seed Moon NTT",
        )
        self.assertEqual(
            _texto_celda_mapa("3 Destructible Block Moons", kingdom="wooded"),
            "3 Block Moons",
        )
        self.assertEqual(
            _texto_celda_mapa("5 Pixel Cat Marios/Peaches", kingdom=""),
            "5 Marios/Peaches",
        )

    def test_mapa_letras_solape_mayus_seleccionada(self) -> None:
        from Grafico.mapa import formatear_letras_mapa

        self.assertEqual(formatear_letras_mapa(("m",), ()), "m")
        self.assertEqual(formatear_letras_mapa(("m",), ("m", "l")), "M/l")
        self.assertEqual(formatear_letras_mapa(("l",), ("m", "l")), "m/L")
        self.assertEqual(formatear_letras_mapa(("m", "l"), ("m", "l")), "m/l")

    def test_barra_compartida_incluye_skips_y_seed(self) -> None:
        from Grafico.barra import chips_estado_partida

        partida = self._cartas_vista().partida
        partida.skips = 2
        chips = chips_estado_partida(partida)
        textos = [c[2] for c in chips]
        self.assertEqual(len(chips), 4)  # timer, OK, set, skips
        self.assertIn("2", textos)
        self.assertIsInstance(partida.tablero.seed, int)
        self.assertGreater(partida.tablero.seed, 0)

    def test_pasos_mapa_registran_eleccion(self) -> None:
        partida = self._cartas_vista().partida
        elegido = partida.respuesta_correcta
        partida.aplicar_respuesta(elegido)
        self.assertEqual(len(partida.historial_pasos), 1)
        self.assertEqual(partida.historial_pasos[0].eleccion, elegido)
        self.assertTrue(partida.historial_pasos[0].acierto)
        self.assertIn(elegido, partida.historial_pasos[0].correctas)

    def test_responder_desde_mapa_usa_misma_partida(self) -> None:
        """Cartas y mapa comparten feedback + aplicar_respuesta."""
        from Grafico.mapa import PantallaMapa

        pantalla = self._cartas_vista()
        partida = pantalla.partida
        set_antes = partida.set_actual
        vista = PantallaMapa(
            self.app.fuentes,
            partida,
            on_responder=pantalla.responder,
            feedback_eleccion=pantalla.indice_feedback,
            al_cartas=lambda: None,
            al_actualizar=pantalla.actualizar,
        )
        elegido = 0
        vista._intentar_respuesta(elegido)
        self.assertEqual(pantalla.indice_feedback(), elegido)
        self.assertEqual(partida.set_actual, set_antes)
        vista._intentar_respuesta(elegido)
        self.assertIsNone(pantalla.indice_feedback())
        self.assertEqual(partida.set_actual, set_antes + 1)
        self.assertEqual(len(partida.historial_pasos), 1)

    def test_scroll_mapa_persiste_entre_frames(self) -> None:
        """La rueda no debe anularse: refrescar sin anclar solo hace clamp."""
        from Grafico.mapa import PantallaMapa

        partida = self._cartas_vista().partida
        for _ in range(12):
            partida.aplicar_respuesta(partida.respuesta_correcta)
        vista = PantallaMapa(
            self.app.fuentes,
            partida,
            on_responder=lambda _i: None,
            feedback_eleccion=lambda: None,
            al_cartas=lambda: None,
            al_actualizar=lambda _dt: None,
        )
        self.assertGreater(vista._max_scroll(), 0)
        vista.scroll = 0
        vista.actualizar(0.0)
        self.assertEqual(vista.scroll, 0)
        vista.refrescar(anclar_al_final=True)
        self.assertEqual(vista.scroll, vista._max_scroll())

    def test_fin_por_timer_en_mapa_vuelve_a_cartas(self) -> None:
        """Countdown a 0 en mapa → resumen en PantallaPartida (contrato TFG)."""
        from Comun.partida import FasePartida
        from Grafico.mapa import PantallaMapa
        from Grafico.pantallas import PantallaPartida, crear_partida

        partida = crear_partida(self.combined, seed=7, duracion_s=0.5)
        cartas = PantallaPartida(
            self.app.fuentes,
            partida,
            al_menu=self.app._ir_menu,
            al_mapa=self.app._toggle_mapa,
        )
        self.app._cartas = cartas
        self.app.pantalla = PantallaMapa(
            self.app.fuentes,
            partida,
            on_responder=cartas.responder,
            feedback_eleccion=cartas.indice_feedback,
            al_cartas=self.app._toggle_mapa,
            al_actualizar=cartas.actualizar,
            on_tras_respuesta=self.app._tras_respuesta_mapa,
        )
        for _ in range(4):
            self.app.pantalla.actualizar(0.2)
        self.assertIs(partida.fase, FasePartida.TERMINADA)
        self.assertIsInstance(self.app.pantalla, PantallaPartida)

    def test_abandonar_desde_mapa_vuelve_a_cartas(self) -> None:
        from Comun.partida import FasePartida
        from Grafico.mapa import PantallaMapa
        from Grafico.pantallas import PantallaPartida

        cartas = self._cartas_vista()
        self.app._cartas = cartas
        self.app.pantalla = PantallaMapa(
            self.app.fuentes,
            cartas.partida,
            on_responder=cartas.responder,
            feedback_eleccion=cartas.indice_feedback,
            al_cartas=self.app._toggle_mapa,
            al_actualizar=cartas.actualizar,
            al_abandonar=self.app._abandonar_desde_mapa,
        )
        vista = self.app.pantalla
        self.assertIsInstance(vista, PantallaMapa)
        assert isinstance(vista, PantallaMapa)
        vista._abandonar()
        self.assertTrue(cartas.partida.abandonado)
        self.assertIs(cartas.partida.fase, FasePartida.TERMINADA)
        self.assertIsInstance(self.app.pantalla, PantallaPartida)


if __name__ == "__main__":
    unittest.main()
