#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dominio del Simulador Rush (Comun/) — semillas, preferencias, tablero, partida."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from Tests.simulator_support import ensure_simulator_path

from propia_cache import registrar_modulo

registrar_modulo(__file__)

ensure_simulator_path()

from Comun.emojis_ui import con_emoji, etiqueta  # noqa: E402
from Comun.generador import (  # noqa: E402
    TOTAL_GOALS,
    TOTAL_SETS,
    GeneracionInvalida,
    generar_tablero,
    generar_tablero_valido,
)
from Comun.goals import SetCombined, cargar_combined  # noqa: E402
from Comun.historial import (  # noqa: E402
    RegistroPartida,
    cargar_historial,
    guardar_registro,
    vaciar_historial,
)
from Comun.partida import FasePartida, PartidaRush, formatear_tiempo  # noqa: E402
from Comun.preferencias import (  # noqa: E402
    Preferencias,
    clamp_duracion_min,
    cargar_preferencias,
    guardar_preferencias,
    nombre_efectivo,
)
from Comun.semillas import (  # noqa: E402
    etiqueta_fecha_diaria,
    formatear_semilla_diaria,
    semilla_diaria,
    semilla_partida_aleatoria,
)
from Grafico.atajos_teclado import campo_texto_activo, desactivar_campos_texto  # noqa: E402


class TestSemillas(unittest.TestCase):
    def test_diaria_formato_ddmmaaaa(self) -> None:
        self.assertEqual(semilla_diaria(date(2026, 9, 14)), 14_09_2026)
        self.assertEqual(formatear_semilla_diaria(1_01_2026), "01012026")

    def test_etiqueta_fecha(self) -> None:
        self.assertEqual(etiqueta_fecha_diaria(date(2026, 9, 14)), "14/09/2026")

    def test_aleatoria_en_rango_y_varia(self) -> None:
        semillas = {semilla_partida_aleatoria() for _ in range(20)}
        self.assertGreater(len(semillas), 1)
        for s in semillas:
            self.assertGreaterEqual(s, 1)
            self.assertLessEqual(s, 99_999_999)


class TestPreferencias(unittest.TestCase):
    def test_nombre_efectivo_y_clamp(self) -> None:
        self.assertEqual(nombre_efectivo("  "), "Anonimo")
        self.assertEqual(nombre_efectivo(" Ana "), "Ana")
        self.assertEqual(clamp_duracion_min(1), 5)
        self.assertEqual(clamp_duracion_min(999), 120)

    def test_guardar_y_cargar_en_tmp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "preferencias.json"
            with patch("Comun.preferencias._ruta_preferencias", return_value=ruta):
                guardar_preferencias(
                    Preferencias(
                        nombre_jugador="Tester",
                        mostrar_tooltips=False,
                        mostrar_emojis=False,
                        guardar_informes_txt=False,
                    )
                )
                prefs = cargar_preferencias()
        self.assertEqual(prefs.nombre_jugador, "Tester")
        self.assertFalse(prefs.mostrar_tooltips)
        self.assertFalse(prefs.mostrar_emojis)
        self.assertFalse(prefs.guardar_informes_txt)
        self.assertFalse(hasattr(prefs, "modo_timer"))


class TestHistorial(unittest.TestCase):
    def test_guardar_y_vaciar(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "historial.json"
            with patch("Comun.historial._ruta", return_value=ruta):
                with patch(
                    "Comun.historial.guardar_informes_txt_habilitados",
                    return_value=False,
                ):
                    vaciar_historial()
                    self.assertEqual(cargar_historial(), [])
                    guardar_registro(
                        RegistroPartida(
                            nombre="A",
                            completados=3,
                            sets=2,
                            seed=42,
                            modo_timer="countdown",
                            tiempo_s=10.0,
                            duracion_s=1800.0,
                        )
                    )
                    hist = cargar_historial()
                    self.assertEqual(len(hist), 1)
                    self.assertEqual(hist[0].seed, 42)
                    vaciar_historial()
                    self.assertEqual(cargar_historial(), [])


class TestGeneradorYPartida(unittest.TestCase):
    combined: SetCombined

    @classmethod
    def setUpClass(cls) -> None:
        cls.combined = cargar_combined()

    def test_combined_tiene_objetivos(self) -> None:
        self.assertGreaterEqual(len(self.combined.objectives), 90)

    def test_umbral_con_lockout_multi_zona_es_elegible_en_todas(self) -> None:
        """Solape Lockout (p. ej. 3 Goomba → m+l): elegible en ambas letras."""
        from Comun.generador import _letras_por_solape, _letras_umbral
        from Comun.rush_hub import indice_individuales

        ind = indice_individuales().get("3 Goomba Moons")
        self.assertIsNotNone(ind)
        assert ind is not None
        zonas = ind["zonas"]
        self.assertIsInstance(zonas, tuple)
        assert isinstance(zonas, tuple)
        self.assertEqual(set(zonas), {"m", "l"})

        goomba = next(
            o for o in self.combined.objectives if o.goal == "{{X}} Goomba Moon[[s]]"
        )
        self.assertEqual(_letras_umbral(goomba, 1), frozenset({"m"}))
        self.assertEqual(_letras_umbral(goomba, 3), frozenset({"m", "l"}))
        self.assertEqual(_letras_umbral(goomba, 5), frozenset({"l", "n"}))
        self.assertEqual(_letras_umbral(goomba, 7), frozenset({"n"}))
        self.assertEqual(
            _letras_por_solape(("m", "l", "n"), 4, 1),
            frozenset({"m", "l"}),
        )

    def test_progression_real_no_usa_lockout_para_rellenar_set(self) -> None:
        """8 Sand Ruins: progression e / lockout m → solo e (no hueco m falso)."""
        from Comun.generador import _letras_umbral
        from Comun.rush_hub import indice_individuales

        ind = indice_individuales().get("8 Sand Ruins Moons")
        self.assertIsNotNone(ind)
        assert ind is not None
        self.assertEqual(ind["zonas"], ("e",))

        ruins = next(
            o
            for o in self.combined.objectives
            if o.goal == "{{X}} Sand Ruins Moons"
        )
        self.assertEqual(_letras_umbral(ruins, 8), frozenset({"e"}))
        self.assertEqual(_letras_umbral(ruins, 10), frozenset({"m"}))

        for seed in (7, 42, 12345, 99, 1001):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            for c in tablero.celdas:
                if c.texto != "8 Sand Ruins Moons":
                    continue
                self.assertEqual(
                    c.progression,
                    ("e",),
                    f"seed={seed}: 8 Ruins anclado a {c.progression}",
                )

    def test_doble_progresion_ancla_letra_del_slot(self) -> None:
        """En el fresco, la celda queda con 1 letra (la del hueco), no el solape."""
        from Comun.generador import _letras_umbral

        vistos_doble = 0
        for seed in (7, 42, 12345, 99, 1001):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            by_goal = {o.id: o for o in self.combined.objectives}
            for c in tablero.celdas:
                self.assertEqual(
                    len(c.progression),
                    1,
                    f"seed={seed} {c.texto} prog={c.progression}",
                )
                obj = by_goal.get(c.objetivo_id)
                if obj is None:
                    continue
                elegibles = _letras_umbral(obj, c.valor_range)
                self.assertIn(
                    c.progression[0],
                    elegibles,
                    f"seed={seed} {c.texto}: {c.progression} ∉ {elegibles}",
                )
                if len(elegibles) >= 2:
                    vistos_doble += 1
        self.assertGreater(
            vistos_doble,
            0,
            "Ningún umbral multi-zona en los tableros de prueba",
        )

    def test_tablero_reproducible(self) -> None:
        a = generar_tablero_valido(self.combined, seed=12345)
        b = generar_tablero(self.combined, seed=a.seed)
        self.assertEqual(len(a.celdas), TOTAL_GOALS)
        self.assertEqual([c.texto for c in a.celdas], [c.texto for c in b.celdas])
        self.assertEqual([c.texto for c in a.pool], [c.texto for c in b.pool])
        self.assertGreaterEqual(len(a.pool), TOTAL_GOALS)

    def test_recirculo_usa_pool_completo(self) -> None:
        """Tras 30 frescos, pendientes ≈ pool − 30 (no solo 90 − 30)."""
        from Comun.generador import SETS_FRESCOS

        tablero = generar_tablero_valido(self.combined, seed=7)
        self.assertGreater(len(tablero.pool), TOTAL_GOALS)
        claves_fresco = {
            (c.objetivo_id, c.valor_range, c.texto) for c in tablero.celdas
        }
        fuera_fresco = [
            c
            for c in tablero.pool
            if (c.objetivo_id, c.valor_range, c.texto) not in claves_fresco
        ]
        self.assertGreater(len(fuera_fresco), 0)

        p = PartidaRush(tablero=tablero, duracion_s=9999, modo_timer="countdown")
        # Puede ser < pool: max en fresco retira umbrales menores del recirculo.
        self.assertLessEqual(len(p.pendientes_recirculo), len(tablero.pool))
        self.assertGreater(len(p.pendientes_recirculo), TOTAL_GOALS // 2)
        for _ in range(SETS_FRESCOS):
            self.assertTrue(p.completar(0))
        self.assertEqual(p.set_actual, SETS_FRESCOS)
        # Exactas −30; puede ser menos si completar N retira umbrales ≤ N.
        self.assertLessEqual(
            len(p.pendientes_recirculo),
            len(tablero.pool) - SETS_FRESCOS,
        )
        self.assertGreater(len(p.pendientes_recirculo), 0)
        vivo = p.set_vivo
        self.assertIsNotNone(vivo)
        assert vivo is not None
        self.assertTrue(vivo.es_recirculo)
        # Algún set de recirculo puede traer individuales nunca vistas en fresco.
        vistos_pool_extra = False
        for _ in range(5):
            if p.set_vivo is None:
                break
            for c in p.set_vivo.celdas:
                if (c.objetivo_id, c.valor_range, c.texto) not in claves_fresco:
                    vistos_pool_extra = True
                    break
            if vistos_pool_extra:
                break
            p.completar(0)
        self.assertTrue(vistos_pool_extra)

    def test_recirculo_reproducible_con_mismas_elecciones(self) -> None:
        """Misma seed + mismos completes → mismos trios random en 31–50."""
        from Comun.generador import SETS_FRESCOS

        def _corrida(seed: int) -> list[tuple[str, str, str]]:
            t = generar_tablero(self.combined, seed=seed)
            p = PartidaRush(tablero=t, duracion_s=9999, modo_timer="countdown")
            for _ in range(SETS_FRESCOS):
                p.completar(0)
            out: list[tuple[str, str, str]] = []
            for _ in range(5):
                s = p.set_vivo
                assert s is not None
                out.append(tuple(c.texto for c in s.celdas))  # type: ignore[arg-type]
                p.completar(0)
            return out

        seed = generar_tablero_valido(self.combined, seed=99).seed
        primera = _corrida(seed)
        segunda = _corrida(seed)
        self.assertEqual(primera, segunda)

    def test_umbrales_misma_goal_siempre_ascendentes(self) -> None:
        """Misma goal 2× (p. ej. Jaxi con progressive_ranges): nunca 5 antes que 3."""
        from collections import defaultdict

        vistos_pares = 0
        for seed in (7, 42, 99, 12345, 1001, 555, 917445224):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            por_id: dict[int, list[tuple[int, int | None]]] = defaultdict(list)
            for i, c in enumerate(tablero.celdas):
                por_id[c.objetivo_id].append((i, c.valor_range))
            for pares in por_id.values():
                if len(pares) < 2:
                    continue
                vals = [v for _, v in sorted(pares)]
                if any(v is None for v in vals):
                    continue
                vistos_pares += 1
                self.assertEqual(
                    vals,
                    sorted(vals),  # type: ignore[type-var]
                    f"seed={seed} umbrales={vals}",
                )
        self.assertGreater(vistos_pares, 0)

    def test_set_fresco_sin_misma_goal_repetida(self) -> None:
        """En un set A/B/C no puede salir la misma goal con otro umbral."""
        for seed in (7, 42, 99, 12345, 1001, 555, 917445224, 20260920):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            for s in range(30):
                a, b, c = tablero.set_fresco(s)
                ids = {a.objetivo_id, b.objetivo_id, c.objetivo_id}
                self.assertEqual(
                    len(ids),
                    3,
                    f"seed={seed} set={s + 1}: {[a.texto, b.texto, c.texto]}",
                )

    def test_completar_umbral_alto_retira_menores(self) -> None:
        """Completar Jaxi 5 saca 1/3/5 del pool de recirculo (el 3 no vuelve gratis)."""
        from Comun.generador import Celda, TableroRush

        jaxi5 = Celda(
            objetivo_id=99,
            texto="Call Jaxi from 5 Stands",
            valor_range=5,
            progression=("e",),
            board_categories=("sand",),
            goal_template="Call Jaxi from {{X}} Stand[[s]]",
            kingdom="sand",
        )
        jaxi3 = Celda(
            objetivo_id=99,
            texto="Call Jaxi from 3 Stands",
            valor_range=3,
            progression=("e",),
            board_categories=("sand",),
            goal_template="Call Jaxi from {{X}} Stand[[s]]",
            kingdom="sand",
        )
        jaxi1 = Celda(
            objetivo_id=99,
            texto="Call Jaxi from 1 Stand",
            valor_range=1,
            progression=("e",),
            board_categories=("sand",),
            goal_template="Call Jaxi from {{X}} Stand[[s]]",
            kingdom="sand",
        )
        otra = Celda(
            objetivo_id=1,
            texto="2 Spark Pylon Moons",
            valor_range=2,
            progression=("e",),
            board_categories=("cap",),
            goal_template="{{X}} Spark Pylon Moons",
            kingdom="cap",
        )
        # 90 celdas mínimas: rellenar con dummies distintos.
        filler = [
            Celda(
                objetivo_id=1000 + i,
                texto=f"Filler {i}",
                valor_range=None,
                progression=("e",),
                board_categories=("misc",),
            )
            for i in range(88)
        ]
        celdas = [jaxi5, otra] + filler
        self.assertEqual(len(celdas), 90)
        pool = [jaxi5, jaxi3, jaxi1, otra] + filler
        tablero = TableroRush(celdas=celdas, pool=pool, seed=1)
        p = PartidaRush(tablero=tablero, duracion_s=9999, modo_timer="countdown")
        # Max (5) en fresco → 1 y 3 ya no están en recirculo.
        self.assertEqual(len(p.pendientes_recirculo), len(pool) - 2)
        self.assertTrue(p.completar(0))  # Jaxi 5
        restantes = {pool[i].texto for i in p.pendientes_recirculo}
        self.assertNotIn("Call Jaxi from 5 Stands", restantes)
        self.assertNotIn("Call Jaxi from 3 Stands", restantes)
        self.assertNotIn("Call Jaxi from 1 Stand", restantes)
        self.assertIn("2 Spark Pylon Moons", restantes)

    def test_max_en_fresco_bloquea_menores_en_recirculo(self) -> None:
        """Recirculo solo max: umbrales menores nunca entran (haya o no max en fresco)."""
        from Comun.generador import Celda, TableroRush

        t8 = Celda(
            7,
            "8 Sand Tostarena Regional Coins",
            8,
            ("e",),
            ("sand",),
            goal_template="{{X}} Sand Tostarena Regional Coins",
            kingdom="sand",
        )
        t16 = Celda(
            7,
            "16 Sand Tostarena Regional Coins",
            16,
            ("e",),
            ("sand",),
            goal_template="{{X}} Sand Tostarena Regional Coins",
            kingdom="sand",
        )
        t24 = Celda(
            7,
            "24 Sand Tostarena Regional Coins",
            24,
            ("e", "m"),
            ("sand",),
            goal_template="{{X}} Sand Tostarena Regional Coins",
            kingdom="sand",
        )
        otra = Celda(
            1,
            "Sand Talkatoo",
            None,
            ("e",),
            ("sand",),
            goal_template="Sand Talkatoo",
            kingdom="sand",
        )
        filler = [
            Celda(1000 + i, f"Filler {i}", None, ("e",), ("misc",))
            for i in range(88)
        ]
        # Fresco solo trae 8 (no el max); recirculo igual solo ofrece 24.
        celdas = [t8, otra] + filler
        pool = [t8, t16, t24, otra] + filler
        p = PartidaRush(
            TableroRush(celdas=celdas, pool=pool, seed=1),
            duracion_s=9999,
            modo_timer="countdown",
        )
        textos = {pool[i].texto for i in p.pendientes_recirculo}
        self.assertNotIn("8 Sand Tostarena Regional Coins", textos)
        self.assertNotIn("16 Sand Tostarena Regional Coins", textos)
        self.assertIn("24 Sand Tostarena Regional Coins", textos)
        self.assertIn("Sand Talkatoo", textos)
        # Elegir la otra goal: el max sigue; Talkatoo (completada) sale.
        self.assertTrue(p.completar(1))
        textos2 = {pool[i].texto for i in p.pendientes_recirculo}
        self.assertIn("24 Sand Tostarena Regional Coins", textos2)
        self.assertNotIn("Sand Talkatoo", textos2)

    def test_skip_no_retira_umbral_maximo(self) -> None:
        """Skip: el max multi-range sigue en recirculo hasta completarlo."""
        from Comun.generador import Celda, TableroRush

        t24 = Celda(
            7,
            "24 T",
            24,
            ("e",),
            ("sand",),
            goal_template="T",
            kingdom="sand",
        )
        t8 = Celda(7, "8 T", 8, ("e",), ("sand",), goal_template="T", kingdom="sand")
        otra = Celda(1, "Otra", None, ("e",), ("cap",), kingdom="cap")
        filler = [
            Celda(1000 + i, f"F{i}", None, ("e",), ("misc",)) for i in range(88)
        ]
        pool = [t8, t24, otra] + filler
        p = PartidaRush(
            TableroRush(celdas=[t24, otra] + filler, pool=pool, seed=3),
            duracion_s=9999,
            modo_timer="countdown",
        )
        self.assertIn("24 T", {pool[i].texto for i in p.pendientes_recirculo})
        self.assertTrue(p.skip())
        self.assertIn("24 T", {pool[i].texto for i in p.pendientes_recirculo})

    def test_recirculo_solo_umbral_maximo(self) -> None:
        """Sets 31–50: toda goal con range sale en su umbral máximo."""
        from Comun.generador import SETS_FRESCOS

        tablero = generar_tablero_valido(self.combined, seed=42)
        p = PartidaRush(tablero=tablero, duracion_s=9999, modo_timer="countdown")
        for _ in range(SETS_FRESCOS):
            p.completar(0)
        vistos_con_range = 0
        for _ in range(10):
            vivo = p.set_vivo
            if vivo is None:
                break
            self.assertTrue(vivo.es_recirculo)
            for c in vivo.celdas:
                if c.valor_range is None:
                    continue
                vistos_con_range += 1
                mx = p._max_valor_por_id.get(c.objetivo_id)
                self.assertIsNotNone(mx)
                self.assertEqual(
                    c.valor_range,
                    mx,
                    f"recirculo no-max: {c.texto} (max={mx})",
                )
            p.completar(0)
        self.assertGreater(vistos_con_range, 0)

    def test_completar_max_bloquea_goal_entera(self) -> None:
        """Completar el umbral máximo retira todos los umbrales de esa goal."""
        from Comun.generador import Celda, TableroRush

        t8 = Celda(
            7,
            "8 T",
            8,
            ("e",),
            ("sand",),
            goal_template="T",
            kingdom="sand",
        )
        t24 = Celda(
            7,
            "24 T",
            24,
            ("e",),
            ("sand",),
            goal_template="T",
            kingdom="sand",
        )
        otra = Celda(1, "Otra", 1, ("e",), ("cap",), kingdom="cap")
        filler = [
            Celda(1000 + i, f"F{i}", None, ("e",), ("misc",)) for i in range(88)
        ]
        pool = [t8, t24, otra] + filler
        p = PartidaRush(
            TableroRush(celdas=[t24, otra] + filler, pool=pool, seed=2),
            duracion_s=9999,
            modo_timer="countdown",
        )
        self.assertTrue(p.completar(0))  # 24 = max
        ids = {pool[i].objetivo_id for i in p.pendientes_recirculo}
        self.assertNotIn(7, ids)
        self.assertIn(1, ids)

    def test_mazo_45_fijas_45_variables(self) -> None:
        """El mazo respeta 45/45 y ≥20 individuales por letra."""
        import random

        from Comun.generador import (
            CUOTA_FIJAS,
            CUOTA_VARIABLES,
            MIN_INDIVIDUALES_LETRA,
            _conteo_individuales_por_letra,
            _seleccionar_mazos,
        )

        vivos = [
            o
            for o in self.combined.objectives
            if not o.disabled and o.goal
        ]
        ok = 0
        for s in range(40):
            try:
                mazo = _seleccionar_mazos(vivos, TOTAL_GOALS, random.Random(s))
            except GeneracionInvalida:
                continue
            ok += 1
            n_f = sum(1 for o in mazo if not o.range or len(o.range) <= 1)
            n_v = sum(1 for o in mazo if o.range and len(o.range) > 1)
            self.assertEqual(n_f, CUOTA_FIJAS)
            self.assertEqual(n_v, CUOTA_VARIABLES)
            counts = _conteo_individuales_por_letra(mazo)
            for L in "emln":
                self.assertGreaterEqual(
                    counts[L],
                    MIN_INDIVIDUALES_LETRA,
                    f"seed={s} letra={L} counts={counts}",
                )
        self.assertGreaterEqual(ok, 20)

    def test_ledge_grab_2_no_en_early(self) -> None:
        """2 Ledge Grab (lake/m) no debe salir en el bloque eee (sets 1–4)."""
        from Comun.zonas import es_bloque_solo_early

        for seed in (7, 42, 12345, 917445224):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            for i, c in enumerate(tablero.celdas):
                if c.texto != "2 Ledge Grab Moons":
                    continue
                self.assertFalse(
                    es_bloque_solo_early(i // 3),
                    f"seed={seed} pos={i} set={i // 3}: {c.texto}",
                )
                self.assertEqual(c.progression, ("m",))

    def test_mid_story_no_en_eee_ni_eem(self) -> None:
        """mid_story/world_peace no en sets 1–6 (eee/eem); Wooded WP es el caso.

        En eem (p. ej. S4) una pintura Wooded mid junto a Early es absurda.
        """
        from Comun.generador import _SET_DISP_TARDE_DESDE

        self.assertEqual(_SET_DISP_TARDE_DESDE, 6)
        for seed in (7, 42, 12345, 8, 116, 0, 33, 917445224):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            for i, c in enumerate(tablero.celdas[: _SET_DISP_TARDE_DESDE * 3]):
                disp = (c.disponibilidad or "").strip().lower()
                if disp in {"mid_story", "world_peace"}:
                    self.fail(
                        f"disp={disp} demasiado pronto seed={seed} "
                        f"set={i // 3 + 1} {c.texto}"
                    )

    def test_sets_monoletra_solo_umbrales_letra_pura(self) -> None:
        """eee (S1–3) y nnn: sin solapes tipo E/m; desde eem (S4) sí."""
        from Comun.generador import _letras_umbral
        from Comun.zonas import es_receta_monoletra, receta_mezcla

        self.assertTrue(es_receta_monoletra(0))
        self.assertTrue(es_receta_monoletra(2))
        self.assertFalse(es_receta_monoletra(3))  # eem
        self.assertTrue(es_receta_monoletra(29))
        self.assertEqual(receta_mezcla(0), ("e", "e", "e"))
        self.assertEqual(receta_mezcla(3), ("e", "e", "m"))

        vistos_solape_desde_s4 = 0
        for seed in (7, 42, 12345, 8, 116, 0, 33, 917445224, 521971597):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            by_goal = {o.id: o for o in self.combined.objectives}
            for i, c in enumerate(tablero.celdas):
                obj = by_goal.get(c.objetivo_id)
                if obj is None:
                    continue
                elegibles = _letras_umbral(obj, c.valor_range)
                set_i = i // 3
                if es_receta_monoletra(set_i):
                    self.assertEqual(
                        len(elegibles),
                        1,
                        f"solape en set monoletra seed={seed} "
                        f"set={set_i + 1} {c.texto} elegibles={sorted(elegibles)}",
                    )
                    self.assertEqual(
                        elegibles,
                        frozenset(c.progression),
                        f"seed={seed} set={set_i + 1} {c.texto}",
                    )
                elif len(elegibles) >= 2:
                    vistos_solape_desde_s4 += 1
        self.assertGreater(
            vistos_solape_desde_s4,
            0,
            "Ningún solape multi-zona fuera de sets monoletra",
        )

    def test_mezcla_eee_inicio_nnn_final(self) -> None:
        """Set 1 = eee y set 30 = nnn en la receta; celdas lo respetan si hay pool."""
        from Comun.zonas import PASO_MEZCLA_SETS, receta_mezcla

        self.assertEqual(PASO_MEZCLA_SETS, 3)
        self.assertEqual(receta_mezcla(0), ("e", "e", "e"))
        self.assertEqual(receta_mezcla(29), ("n", "n", "n"))
        esperadas = (
            "eee",
            "eem",
            "emm",
            "eml",
            "mml",
            "mll",
            "mln",
            "lln",
            "lnn",
            "nnn",
        )
        for bloque, exp in enumerate(esperadas):
            got = "".join(receta_mezcla(bloque * PASO_MEZCLA_SETS))
            self.assertEqual(got, exp, f"bloque {bloque}")
        tablero = generar_tablero_valido(self.combined, seed=521971597)
        for i, c in enumerate(tablero.celdas[:3]):
            self.assertIn(
                "e",
                c.progression,
                f"set1 pos={i} {c.texto} prog={c.progression}",
            )
        for i, c in enumerate(tablero.celdas[-3:]):
            self.assertIn(
                "n",
                c.progression,
                f"set30 pos={87 + i} {c.texto} prog={c.progression}",
            )

    def test_lost_cloud_no_en_mid_temprano(self) -> None:
        """Lost/Cloud (m) no en sets 1–9; Mid temprano = Lake/Wooded."""
        from Comun.rush_hub import STORY_ORDER

        techo = STORY_ORDER.index("wooded")
        for seed in (7, 42, 12345, 8, 116, 0, 33):
            try:
                tablero = generar_tablero(self.combined, seed=seed)
            except GeneracionInvalida:
                tablero = generar_tablero_valido(self.combined, seed=seed)
            for i, c in enumerate(tablero.celdas[: 9 * 3]):
                self.assertNotIn(
                    "Cloud Kingdom",
                    c.texto,
                    f"seed={seed} pos={i} set={i // 3 + 1}: {c.texto}",
                )
                if c.kingdom == "lost":
                    self.fail(
                        f"lost demasiado pronto seed={seed} set={i // 3 + 1} "
                        f"{c.texto}"
                    )
                if c.kingdom in STORY_ORDER:
                    self.assertLessEqual(
                        STORY_ORDER.index(c.kingdom),
                        techo,
                        f"seed={seed} set={i // 3 + 1} {c.kingdom} {c.texto}",
                    )

    def test_partida_completar_y_skip(self) -> None:
        tablero = generar_tablero_valido(self.combined, seed=7)
        p = PartidaRush(tablero=tablero, duracion_s=60, modo_timer="countdown")
        self.assertEqual(p.fase, FasePartida.JUGANDO)
        self.assertTrue(p.completar(0))
        self.assertEqual(p.completados, 1)
        self.assertEqual(p.set_actual, 1)
        self.assertTrue(p.skip())
        self.assertTrue(p.puede_skip)
        self.assertEqual(p.n_respuestas, 4)
        self.assertTrue(p.skip())
        self.assertEqual(p.skips, 2)
        self.assertTrue(p.completar(1))
        self.assertEqual(p.n_respuestas, 4)

    def test_timer_countdown_termina(self) -> None:
        tablero = generar_tablero_valido(self.combined, seed=1)
        p = PartidaRush(tablero=tablero, duracion_s=10, modo_timer="countdown")
        p.tick(10.5)
        self.assertEqual(p.fase, FasePartida.TERMINADA)

    def test_pausa_congela_timer(self) -> None:
        tablero = generar_tablero_valido(self.combined, seed=2)
        p = PartidaRush(tablero=tablero, duracion_s=100, modo_timer="countdown")
        p.pausar()
        resto = p.restante_s
        p.tick(5.0)
        self.assertEqual(p.restante_s, resto)
        p.reanudar()
        p.tick(5.0)
        self.assertLess(p.restante_s, resto)

    def test_formatear_tiempo(self) -> None:
        self.assertEqual(formatear_tiempo(65), "01:05")
        self.assertEqual(formatear_tiempo(3661), "1:01:01")

    def test_constantes_sets(self) -> None:
        self.assertEqual(TOTAL_SETS, 50)

    def test_abandonar_termina_partida(self) -> None:
        tablero = generar_tablero_valido(self.combined, seed=3)
        p = PartidaRush(tablero=tablero, duracion_s=100, modo_timer="countdown")
        self.assertTrue(p.completar(0))
        self.assertTrue(p.skip())
        p.abandonar()
        self.assertEqual(p.fase, FasePartida.TERMINADA)
        self.assertTrue(p.abandonado)
        self.assertEqual(p.completados, 1)
        self.assertEqual(p.skips, 1)
        self.assertIsNone(p.set_vivo)

    def test_respuesta_decision_v1(self) -> None:
        tablero = generar_tablero_valido(self.combined, seed=5)
        p = PartidaRush(tablero=tablero, duracion_s=100, modo_timer="countdown")
        self.assertIn(p.respuesta_correcta, range(4))
        p.respuesta_correcta = 1
        p.respuestas_correctas = (1,)
        self.assertTrue(p.es_acierto(1))
        set_antes = p.set_actual
        self.assertTrue(p.aplicar_respuesta(1))
        self.assertEqual(p.completados, 1)
        self.assertEqual(len(p.historial_celdas), 1)
        self.assertEqual(p.set_actual, set_antes + 1)
        p.respuesta_correcta = 0
        p.respuestas_correctas = (0,)
        set_antes = p.set_actual
        goals = p.completados
        self.assertFalse(p.aplicar_respuesta(2))
        self.assertEqual(p.completados, goals)
        self.assertEqual(p.set_actual, set_antes + 1)


class TestEstadisticasRush(unittest.TestCase):
    def test_registrar_y_panel(self) -> None:
        from Comun.estadisticas import (
            formatear_panel_estadisticas,
            registrar_cierre_partida,
            vaciar_estadisticas,
        )

        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "estadisticas_jugador.json"
            with patch("Comun.estadisticas.ruta_estadisticas", return_value=ruta):
                vaciar_estadisticas()
                registrar_cierre_partida(
                    nombre="Tester",
                    goals=5,
                    sets=8,
                    skips=2,
                    seed=42,
                    modo_timer="countdown",
                    tiempo_s=120,
                    abandonado=False,
                )
                registrar_cierre_partida(
                    nombre="Tester",
                    goals=2,
                    sets=3,
                    skips=0,
                    seed=7,
                    modo_timer="countup",
                    tiempo_s=60,
                    abandonado=True,
                )
                lineas = formatear_panel_estadisticas()
        texto = "\n".join(lineas)
        self.assertIn("Partidas jugadas: 2", texto)
        self.assertIn("Goals completadas: 7", texto)
        self.assertIn("Mejor run: 5 goals", texto)
        self.assertIn("Abandonos: 1", texto)


class TestEmojisUi(unittest.TestCase):
    def test_con_emoji_y_sin(self) -> None:
        self.assertEqual(con_emoji("Jugar", "▶", usar_emojis=True), "▶ Jugar")
        self.assertEqual(con_emoji("Jugar", "▶", usar_emojis=False), "Jugar")
        self.assertEqual(
            etiqueta("Rush", "📅", usar_emojis=True, posicion="simetrico"),
            "📅 Rush 📅",
        )


class TestDecisionV2(unittest.TestCase):
    combined: SetCombined

    @classmethod
    def setUpClass(cls) -> None:
        cls.combined = cargar_combined()

    def test_prefiere_progresion_acorde(self) -> None:
        from Comun.decision import decidir_set
        from Comun.generador import Celda

        early = Celda(0, "early", None, ("e",), ("cap",), kingdom="cap", disponibilidad="base")
        late = Celda(1, "late", None, ("n",), ("moon",), kingdom="moon", disponibilidad="base")
        mid = Celda(2, "mid", None, ("m",), ("sand",), kingdom="sand", disponibilidad="base")
        d = decidir_set(
            (early, late, mid),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 0)

    def test_skip_si_todas_fuera_de_zona(self) -> None:
        from Comun.decision import decidir_set
        from Comun.generador import Celda

        a = Celda(0, "a", 900, ("n",), ("moon",), kingdom="moon")
        b = Celda(1, "b", 800, ("n",), ("mushroom",), kingdom="mushroom")
        c = Celda(2, "c", 700, ("n",), ("darker",), kingdom="darker")
        d = decidir_set(
            (a, b, c),
            set_actual=0,
            completados=0,
            historial=[],
            umbral_skip=0.0,
        )
        self.assertEqual(d.indice_optimo, 3)
        self.assertTrue(d.motivo_skip)

    def test_skip_si_mejor_goal_es_lenta(self) -> None:
        """30 Sand Moons puede ganar por continuidad; aun así → Skip."""
        from Comun.decision import (
            _es_grind_absurdo,
            _es_opcion_lenta,
            decidir_set,
            set_demasiado_lento,
        )
        from Comun.generador import Celda

        hist = [
            Celda(9, "prev1", 2, ("e", "m"), ("sand",), kingdom="sand"),
            Celda(10, "prev2", 1, ("e", "m"), ("sand",), kingdom="sand"),
        ]
        grind = Celda(
            0,
            "30 Sand Moons",
            30,
            ("e", "m", "l"),
            ("sand", "kingdommoons"),
            kingdom="sand",
            disponibilidad="base",
            goal_template="{{X}} Sand Moons",
        )
        # Compañeras flojas (no grind) para que el grind lidere el score.
        pixel = Celda(
            1,
            "5 Pixel Cat Marios/Peaches",
            5,
            ("n",),
            ("mushroom", "moontype"),
            kingdom="mushroom",
            disponibilidad="revisit",
            goal_template="{{X}} Pixel Cat Marios/Peaches",
        )
        bowser = Celda(
            2,
            "1 Bowser Story Moon",
            1,
            ("l", "n"),
            ("bowser", "storymoons"),
            kingdom="bowser",
            disponibilidad="base",
            goal_template="{{X}} Bowser's Story Moon[[s]]",
        )
        trio = (grind, pixel, bowser)
        self.assertTrue(_es_grind_absurdo(grind))
        self.assertTrue(_es_opcion_lenta(grind))
        self.assertFalse(set_demasiado_lento(trio))
        d = decidir_set(
            trio,
            set_actual=12,
            completados=6,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 3)
        self.assertIn("grind", d.motivo_skip)

    def test_8bit_antes_que_skip_si_companeras_son_grind(self) -> None:
        """Step 1: 30 Total + 24 Sand (grind) no tiran el set si hay 3 8-Bit jugable."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        total = _cel(
            "30 Total Moons",
            30,
            ("e", "m", "l", "n"),
            ("kingdommoons",),
            "{{X}} Total Moons",
        )
        eight = _cel(
            "3 8-Bit Moons",
            3,
            ("e",),
            ("moontype",),
            "{{X}} 8-Bit Moons",
        )
        sand = _cel(
            "24 Sand Moons",
            24,
            ("e",),
            ("sand", "kingdommoons"),
            "{{X}} Sand Moons",
        )
        d = decidir_set(
            (total, eight, sand),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 1)
        self.assertIn(1, d.indices_optimos)
        self.assertNotEqual(d.indice_optimo, 3)
        self.assertFalse(d.motivo_skip)

    def test_continuidad_de_reino(self) -> None:
        from Comun.decision import decidir_set
        from Comun.generador import Celda

        hist = [Celda(9, "prev", 1, ("e", "m"), ("sand",), kingdom="sand")]
        misma = Celda(0, "sand2", 2, ("e", "m", "l"), ("sand",), kingdom="sand")
        lejos = Celda(1, "bowser", 1, ("e", "m", "l"), ("bowser",), kingdom="bowser")
        otra = Celda(2, "lake", 1, ("e", "m"), ("lake",), kingdom="lake")
        d = decidir_set(
            (lejos, misma, otra),
            set_actual=8,
            completados=3,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 1)

    def test_prefiere_disponibilidad_acorde(self) -> None:
        """Al inicio, base gana a world_peace aunque compartan zona e."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import sintetizar_rush

        board = ("sand", "storymoons")
        base_r = sintetizar_rush(
            progression=("e",), board_categories=board, disponibilidad="base", kingdom="sand"
        )
        paz_r = sintetizar_rush(
            progression=("e", "m"),
            board_categories=board,
            disponibilidad="world_peace",
            kingdom="sand",
        )
        base = Celda(
            0,
            "base",
            1,
            ("e",),
            board,
            kingdom="sand",
            disponibilidad="base",
            rush=base_r,
        )
        paz = Celda(
            1,
            "paz",
            1,
            ("e", "m"),
            board,
            kingdom="sand",
            disponibilidad="world_peace",
            rush=paz_r,
        )
        otra = Celda(
            2,
            "otra",
            1,
            ("e",),
            board,
            kingdom="sand",
            disponibilidad="world_peace",
            rush=paz_r,
        )
        d = decidir_set(
            (paz, base, otra),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 1)

    def test_fija_equivale_a_range_uno_en_umbral(self) -> None:
        from Comun.decision import esfuerzo_umbral, _score_umbral, valor_umbral_raw
        from Comun.generador import Celda

        fija = Celda(0, "fija", None, ("e",), ("cascade",), kingdom="cascade")
        uno = Celda(1, "uno", 1, ("e",), ("cascade", "storymoons"), kingdom="cascade")
        tres = Celda(2, "tres", 3, ("e",), ("sand", "storymoons"), kingdom="sand")
        self.assertEqual(valor_umbral_raw(fija), 1.0)
        self.assertEqual(valor_umbral_raw(uno), 1.0)
        self.assertEqual(valor_umbral_raw(tres), 3.0)
        ef, kf = esfuerzo_umbral(fija)
        e1, k1 = esfuerzo_umbral(uno)
        e3, _k3 = esfuerzo_umbral(tres)
        self.assertEqual(kf, "fija")
        self.assertEqual(k1, "moon")
        self.assertAlmostEqual(ef, e1, places=2)
        self.assertGreater(e3, e1)
        sf, _ = _score_umbral(fija, 0.0)
        s1, _ = _score_umbral(uno, 0.0)
        s3, _ = _score_umbral(tres, 0.0)
        self.assertAlmostEqual(sf, s1, places=2)
        self.assertGreater(sf, s3)

    def test_escala_coins_vs_moons(self) -> None:
        """5 monedas puede ser más rápido que 1 luna; 1000 coins ≠ 1000 lunas."""
        from Comun.decision import esfuerzo_umbral, _score_umbral
        from Comun.generador import Celda

        luna = Celda(
            0,
            "1 Sand Moon",
            1,
            ("e",),
            ("sand", "kingdommoons"),
            kingdom="sand",
            goal_template="{{X}} Sand Moons",
        )
        cinco_coins = Celda(
            1,
            "5 Coins",
            5,
            ("e",),
            ("sand",),
            kingdom="sand",
            goal_template="{{X}} Regular Coins",
        )
        mil_coins = Celda(
            2,
            "1000 Coins",
            1000,
            ("n",),
            ("snow",),
            kingdom="snow",
            goal_template="{{X}} Regular Coins",
        )
        e_luna, _ = esfuerzo_umbral(luna)
        e5, k5 = esfuerzo_umbral(cinco_coins)
        e1000, k1000 = esfuerzo_umbral(mil_coins)
        self.assertEqual(k5, "coin")
        self.assertEqual(k1000, "coin")
        self.assertLess(e5, e_luna)
        self.assertLess(e1000, 1000.0)  # escalado, no bruto
        self.assertLess(e1000, 8.0)  # ~1000/250
        s5, _ = _score_umbral(cinco_coins, 0.0)
        s_luna, _ = _score_umbral(luna, 0.0)
        self.assertGreaterEqual(s5, s_luna)

    def test_cascade_moon_rock_antes_que_sand_oasis(self) -> None:
        """Early: Cascade Moon Rock (fija≡1) > 3 Sand Oasis Moons (más larga)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_n = meta_para_objetivo("{{X}} Nature Moons")
        meta_s = meta_para_objetivo("{{X}} Sand Oasis Moons")
        meta_c = meta_para_objetivo("Cascade Moon Rock")
        nature = Celda(
            0,
            "5 Nature Moons",
            5,
            ("e", "m", "l", "n"),
            ("moontype",),
            kingdom=meta_n.kingdom,
            disponibilidad=meta_n.disponibilidad,
            rush=meta_n.rush,
        )
        oasis = Celda(
            1,
            "3 Sand Oasis Moons",
            3,
            ("e", "m"),
            ("moontype", "sand"),
            kingdom=meta_s.kingdom,
            disponibilidad=meta_s.disponibilidad,
            rush=meta_s.rush,
        )
        rock = Celda(
            2,
            "Cascade Moon Rock",
            None,
            ("e",),
            ("cascade", "moonrock"),
            kingdom=meta_c.kingdom,
            disponibilidad=meta_c.disponibilidad,
            rush=meta_c.rush,
        )
        d = decidir_set(
            (nature, oasis, rock),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 2)

    def test_cascade_moons_antes_que_cap_frog_en_cascade(self) -> None:
        """En Cascade: 14 Cascade Moons > 2 Cap Frog (revisit atrás); 30 Sand Skip."""
        from Comun.decision import _es_grind_absurdo, decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        frog = _cel(
            "2 Cap Frog Moons",
            2,
            ("e",),
            ("moontype", "cap"),
            "{{X}} Cap Frog Moons",
        )
        sand = _cel(
            "30 Sand Moons",
            30,
            ("e",),
            ("sand", "kingdommoons"),
            "{{X}} Sand Moons",
        )
        casc = _cel(
            "14 Cascade Moons",
            14,
            ("e",),
            ("cascade", "kingdommoons"),
            "{{X}} Cascade Moons",
        )
        hist = [
            _cel(
                "Cascade Talkatoo",
                None,
                ("e",),
                ("cascade", "talkatoo"),
                "Cascade Talkatoo",
            )
        ]
        self.assertFalse(_es_grind_absurdo(casc))
        self.assertTrue(_es_grind_absurdo(sand))
        d = decidir_set(
            (frog, sand, casc),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[2], scores[0])

    def test_cascade_talkatoo_antes_que_sand_pyramid(self) -> None:
        """Cascade Talkatoo (fija, reino antes) > 2 Sand Pyramid / regionals."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_p = meta_para_objetivo("{{X}} Sand Pyramid Moons")
        meta_t = meta_para_objetivo("Cascade Talkatoo")
        meta_r = meta_para_objetivo("{{X}} Sand Regional Coins")
        pyramid = Celda(
            0,
            "2 Sand Pyramid Moons",
            2,
            ("e", "m"),
            ("moontype", "sand"),
            kingdom=meta_p.kingdom,
            disponibilidad=meta_p.disponibilidad,
            rush=meta_p.rush,
        )
        talk = Celda(
            1,
            "Cascade Talkatoo",
            None,
            ("e",),
            ("cascade", "talkatoo"),
            kingdom=meta_t.kingdom,
            disponibilidad=meta_t.disponibilidad,
            rush=meta_t.rush,
        )
        coins = Celda(
            2,
            "50 Sand Regional Coins",
            50,
            ("e",),
            ("regionalcoins", "sand"),
            kingdom=meta_r.kingdom,
            disponibilidad=meta_r.disponibilidad,
            rush=meta_r.rush,
        )
        d = decidir_set(
            (pyramid, talk, coins),
            set_actual=2,
            completados=0,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 1)
        self.assertEqual(d.indices_optimos, (1,))
        # Pyramid y regionals pueden estar cerca entre sí, pero no con Talkatoo.
        self.assertNotIn(0, d.indices_optimos)
        self.assertNotIn(2, d.indices_optimos)

    def test_trex_mono_antes_que_moonshards_multi(self) -> None:
        """2 T-Rex (Cascade) > 3 Moon Shards (Cap+Sand); 3 Shards > 4 T-Rex."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo, n_reinos_para_umbral

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        self.assertEqual(n_reinos_para_umbral("{{X}} T-Rex Moons", 2), 1)
        self.assertEqual(n_reinos_para_umbral("{{X}} T-Rex Moons", 4), 2)
        self.assertEqual(n_reinos_para_umbral("{{X}} Moon Shard Moons", 3), 2)

        souv = _cel(
            "4 Souvenirs", 4, ("e",), ("shopping",), "{{X}} Souvenir[[s]]"
        )
        trex2 = _cel(
            "2 T-Rex Moons",
            2,
            ("e",),
            ("subarea",),
            "{{X}} T-Rex Moons",
        )
        shards3 = _cel(
            "3 Moon Shard Moons",
            3,
            ("e",),
            ("moontype",),
            "{{X}} Moon Shard Moons",
        )
        d = decidir_set(
            (souv, trex2, shards3),
            set_actual=1,
            completados=0,
            historial=[],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[2])

        trex4 = _cel(
            "4 T-Rex Moons",
            4,
            ("l",),
            ("subarea",),
            "{{X}} T-Rex Moons",
        )
        d2 = decidir_set(
            (trex4, shards3, souv),
            set_actual=8,
            completados=4,
            historial=[trex2],
        )
        scores2 = {e.indice: e.score for e in d2.evaluaciones}
        self.assertGreater(scores2[1], scores2[0])  # 3 shards > 4 trex

    def test_sand_jaxi_regionals_antes_que_cap_talkatoo_tras_cps(self) -> None:
        """Tras 1 Sand (4 CP): 12 Jaxi Regionals > Cap Talkatoo / 30 Moons.

        Jaxi en continuidad no está tan mal; Cap freebie no debe ganar solo
        por abandonar Sand con 1 goal.
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "4 Sand Checkpoints",
                4,
                ("e",),
                ("sand", "checkpoints"),
                "{{X}} Sand Checkpoints",
            )
        ]
        moons = _cel(
            "30 Sand Moons",
            30,
            ("e",),
            ("sand", "kingdommoons"),
            "{{X}} Sand Moons",
        )
        jaxi = _cel(
            "12 Sand Jaxi Regional Coins",
            12,
            ("e",),
            ("sand", "regionalcoins"),
            "{{X}} Sand Jaxi Regional Coins",
        )
        talk = _cel(
            "Cap Talkatoo",
            None,
            ("e",),
            ("cap", "talkatoo"),
            "Cap Talkatoo",
        )
        d = decidir_set(
            (moons, jaxi, talk),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 1)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[2])
        self.assertGreater(scores[1], scores[0])

    def test_sand_oasis_antes_que_jaxi_regionals(self) -> None:
        """Oasis (1 zona) > 8 Jaxi Regionals (mapa + subárea)."""
        from Comun.decision import decidir_set, _kind_umbral
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        jaxi = _cel(
            "8 Sand Jaxi Regional Coins",
            8,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Jaxi Regional Coins",
        )
        toad = _cel(
            "Cap Captain Toad Moon",
            None,
            ("e",),
            ("captaintoad", "cap"),
            "Cap Captain Toad Moon",
        )
        oasis = _cel(
            "3 Sand Oasis Moons",
            3,
            ("e",),
            ("sand", "moontype"),
            "{{X}} Sand Oasis Moons",
        )
        self.assertEqual(_kind_umbral(jaxi), "regional_sub")
        d = decidir_set(
            (jaxi, toad, oasis),
            set_actual=2,
            completados=1,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[2], scores[0])

    def test_cascade_trex_wp_antes_que_sand_checkpoints_en_step1(self) -> None:
        """S1: 2 T-Rex (cascade world_peace) > Sand Checkpoints base > Cap Shop revisit.

        T-Rex exige cerrar Cascade; no debe perder ante saltar a Sand solo porque
        checkpoints son ``base`` y T-Rex es ``world_peace``.
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        sand = _cel(
            "4 Sand Checkpoints",
            4,
            ("e",),
            ("checkpoints", "sand"),
            "{{X}} Sand Checkpoints",
        )
        trex = _cel(
            "2 T-Rex Moons",
            2,
            ("e",),
            ("subarea",),
            "{{X}} T-Rex Moons",
        )
        shop = _cel(
            "Cap Shop Moon",
            None,
            ("e",),
            ("cap", "shopping"),
            "Cap Shop Moon",
        )
        self.assertEqual(trex.kingdom, "cascade")
        self.assertEqual(trex.disponibilidad, "world_peace")
        self.assertEqual(sand.disponibilidad, "base")
        self.assertEqual(shop.disponibilidad, "revisit")
        d = decidir_set(
            (sand, trex, shop),
            set_actual=0,
            completados=0,
            historial=[],
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[1], scores[2])
        self.assertIn("cascade_wp_vs_salto", d.evaluaciones[1].detalle)

    def test_cap_regionals_antes_que_cascade_4cp_tras_cap(self) -> None:
        """Tras Cap Toad: 35 Cap Regionals (continuidad) > 4 Cascade CP.

        4 CP no son gratis; 2 CP sí (mínimo de run) → gana al set entero.
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "Cap Captain Toad Moon",
                None,
                ("e",),
                ("captaintoad", "cap"),
                "Cap Captain Toad Moon",
            )
        ]
        bird = _cel(
            "2 Sand Bird Moons",
            2,
            ("e",),
            ("sand", "moontype"),
            "{{X}} Sand Bird Moons",
        )
        cap = _cel(
            "35 Cap Regional Coins",
            35,
            ("e",),
            ("cap", "regionalcoins"),
            "{{X}} Cap Regional Coins",
        )
        cps4 = _cel(
            "4 Cascade Checkpoints",
            4,
            ("e",),
            ("cascade", "checkpoints"),
            "{{X}} Cascade Checkpoints",
        )
        d4 = decidir_set(
            (bird, cps4, cap),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d4.indice_optimo, 2)
        self.assertNotIn(1, d4.indices_optimos)
        scores4 = {e.indice: e.score for e in d4.evaluaciones}
        self.assertGreater(scores4[2], scores4[1])

        cps2 = _cel(
            "2 Cascade Checkpoints",
            2,
            ("e",),
            ("cascade", "checkpoints"),
            "{{X}} Cascade Checkpoints",
        )
        d2 = decidir_set(
            (bird, cps2, cap),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d2.indice_optimo, 1)
        self.assertIn(1, d2.indices_optimos)
        self.assertIn("cascade_cp_gratis", d2.evaluaciones[1].detalle)

    def test_cap_checkpoints_antes_que_sand_tras_cap(self) -> None:
        """Cap→Cap Checkpoints ≫ saltar a Sand Ruins (misma idea que Cascade T-Rex).

        Aunque Cap Checkpoints sea ``revisit`` en catálogo, si ya estás en Cap
        es continuidad; no debe perder ante Sand.
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Paragoomba Moons",
                2,
                ("e",),
                ("moontype", "cap"),
                "{{X}} Paragoomba Moons",
            )
        ]
        fauna = _cel(
            "3 Fauna Moons",
            3,
            ("e",),
            ("moontype",),
            "{{X}} Fauna Moons",
        )
        cps = _cel(
            "2 Cap Checkpoints",
            2,
            ("e",),
            ("checkpoints", "cap"),
            "{{X}} Cap Checkpoints",
        )
        ruins = _cel(
            "6 Sand Ruins Regional Coins",
            6,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Ruins Regional Coins",
        )
        self.assertEqual(cps.disponibilidad, "revisit")
        d = decidir_set(
            (fauna, cps, ruins),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[2])
        self.assertIn("K=mismo", d.evaluaciones[1].detalle)
        self.assertNotIn("mismo_revisit", d.evaluaciones[1].detalle)

    def test_cascade_trex_antes_que_sand_sheep_tras_volver_cascade(self) -> None:
        """Sand→Cascade (Shiny): estás en Cascade → 2 T-Rex ≫ Sheep/Ruins Sand.

        La posición actual (última goal) manda la continuidad; la frontera Sand
        no debe tratar T-Rex como backtrack tras haber vuelto a Cascade.
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "8 Sand Tostarena Regional Coins",
                8,
                ("e",),
                ("regionalcoins", "sand"),
                "{{X}} Sand Tostarena Regional Coins",
            ),
            _cel(
                "1 Shiny Rock Moon",
                1,
                ("e",),
                ("moontype",),
                "{{X}} Shiny Rock Moon[[s]]",
            ),
        ]
        ruins = _cel(
            "6 Sand Ruins Moons",
            6,
            ("e",),
            ("moontype", "sand"),
            "{{X}} Sand Ruins Moons",
        )
        trex = _cel(
            "2 T-Rex Moons",
            2,
            ("e",),
            ("subarea",),
            "{{X}} T-Rex Moons",
        )
        sheep = _cel(
            "Sand Sheep Moon",
            None,
            ("e",),
            ("sand", "moontype"),
            "Sand Sheep Moon",
        )
        d = decidir_set(
            (ruins, trex, sheep),
            set_actual=2,
            completados=2,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[2])
        self.assertGreater(scores[1], scores[0])
        self.assertIn("K=mismo", d.evaluaciones[1].detalle)
        self.assertTrue(
            "K=siguiente" in d.evaluaciones[2].detalle
            or "K=atras" in d.evaluaciones[2].detalle
            or "K=mismo" not in d.evaluaciones[2].detalle
        )

    def test_cascade_base_antes_que_sand_en_step1(self) -> None:
        """Step 1 (sin historial): Cascade base > Sand; no empate falso con f_set."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_t = meta_para_objetivo(
            "{{X}} T-Rex Moons", valor_range=2, texto="2 T-Rex Moons"
        )
        meta_c = meta_para_objetivo("Capture Big Chain Chomp")
        meta_s = meta_para_objetivo("Sand Moon Rock")
        trex = Celda(
            0,
            "2 T-Rex Moons",
            2,
            ("e",),
            ("moontype", "subarea"),
            kingdom=meta_t.kingdom,
            disponibilidad=meta_t.disponibilidad,
            rush=meta_t.rush,
            goal_template="{{X}} T-Rex Moons",
        )
        chomp = Celda(
            1,
            "Capture Big Chain Chomp",
            None,
            ("e",),
            ("cascade", "miscellaneous"),
            kingdom=meta_c.kingdom,
            disponibilidad=meta_c.disponibilidad,
            rush=meta_c.rush,
            goal_template="Capture Big Chain Chomp",
        )
        rock = Celda(
            2,
            "Sand Moon Rock",
            None,
            ("e",),
            ("moonrock", "sand"),
            kingdom=meta_s.kingdom,
            disponibilidad=meta_s.disponibilidad,
            rush=meta_s.rush,
            goal_template="Sand Moon Rock",
        )
        d = decidir_set(
            (trex, chomp, rock),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 1)
        self.assertEqual(d.indices_optimos, (1,))
        self.assertNotIn(2, d.indices_optimos)

    def test_empate_moe_eye_y_jaxi(self) -> None:
        """2 Sand Moe-Eye y 2 Sand Jaxi: empate → ambos correctos."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_m = meta_para_objetivo(
            "{{X}} Sand Moe-Eye Moons",
            texto="2 Sand Moe-Eye Moons",
            valor_range=2,
            board_categories=("sand", "subarea"),
        )
        meta_j = meta_para_objetivo(
            "{{X}} Sand Jaxi Moons",
            texto="2 Sand Jaxi Moons",
            valor_range=2,
            board_categories=("sand", "subarea"),
        )
        meta_t = meta_para_objetivo("{{X}} Talkatoos")
        moe = Celda(
            0,
            "2 Sand Moe-Eye Moons",
            2,
            ("e",),
            ("sand", "subarea"),
            kingdom=meta_m.kingdom,
            disponibilidad=meta_m.disponibilidad,
            rush=meta_m.rush,
            tag="moe_eye",
        )
        jaxi = Celda(
            1,
            "2 Sand Jaxi Moons",
            2,
            ("e", "m"),
            ("sand", "subarea"),
            kingdom=meta_j.kingdom,
            disponibilidad=meta_j.disponibilidad,
            rush=meta_j.rush,
            tag="jaxi",
        )
        talk = Celda(
            2,
            "3 Talkatoos",
            3,
            ("e", "m", "l", "n"),
            ("talkatoo",),
            kingdom=meta_t.kingdom,
            disponibilidad=meta_t.disponibilidad,
            rush=meta_t.rush,
        )
        d = decidir_set(
            (moe, jaxi, talk),
            set_actual=4,
            completados=1,
            historial=[],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0, 1}))
        self.assertNotIn(2, d.indices_optimos)
        self.assertNotIn(3, d.indices_optimos)
        self.assertEqual(d.clusters[0], d.indices_optimos)

    def test_shop_y_talkatoo_antes_que_subarea_regionals(self) -> None:
        """3 Shop Moons ≈ 3 Talkatoos; 12 Sub-Area Regional Coins es más lenta.

        Empate técnico A/B (ubicaciones por reino); C no debe ser óptima.
        """
        from Comun.decision import decidir_set, esfuerzo_umbral
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_s = meta_para_objetivo("{{X}} Shop Moons")
        meta_t = meta_para_objetivo("{{X}} Talkatoos")
        meta_r = meta_para_objetivo("{{X}} Sub-Area Regional Coins")
        shop = Celda(
            0,
            "3 Shop Moons",
            3,
            ("e", "m", "l", "n"),
            ("shopping",),
            kingdom=meta_s.kingdom,
            disponibilidad=meta_s.disponibilidad,
            rush=meta_s.rush,
            goal_template="{{X}} Shop Moons",
        )
        talk = Celda(
            1,
            "3 Talkatoos",
            3,
            ("e", "m", "l", "n"),
            ("talkatoo",),
            kingdom=meta_t.kingdom,
            disponibilidad=meta_t.disponibilidad,
            rush=meta_t.rush,
            goal_template="{{X}} Talkatoos",
        )
        sub = Celda(
            2,
            "12 Sub-Area Regional Coins",
            12,
            ("e", "m", "l", "n"),
            ("regionalcoins", "subarea"),
            kingdom=meta_r.kingdom,
            disponibilidad=meta_r.disponibilidad,
            rush=meta_r.rush,
            goal_template="{{X}} Sub-Area Regional Coins",
        )
        e_shop, k_shop = esfuerzo_umbral(shop)
        e_talk, k_talk = esfuerzo_umbral(talk)
        e_sub, k_sub = esfuerzo_umbral(sub)
        self.assertEqual(k_shop, "shop")
        self.assertEqual(k_talk, "visit")
        self.assertEqual(k_sub, "regional_sub")
        self.assertAlmostEqual(e_shop, e_talk, places=2)
        self.assertGreater(e_sub, e_shop)

        d = decidir_set(
            (shop, talk, sub),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0, 1}))
        self.assertNotIn(2, d.indices_optimos)
        self.assertNotIn(3, d.indices_optimos)

    def test_continuar_sand_antes_que_volver_cap(self) -> None:
        """Cap regionals 40 (grind) pierde frente a Sand Story local."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_a = meta_para_objetivo("All Checkpoints in {{X}} Kingdoms")
        meta_b = meta_para_objetivo("{{X}} Cap Regional Coins")
        meta_c = meta_para_objetivo("{{X}} Sand Story Moons")
        cps = Celda(
            0,
            "All Checkpoints in 2 Kingdoms",
            2,
            ("e", "m", "l", "n"),
            ("checkpoints",),
            kingdom=meta_a.kingdom,
            disponibilidad=meta_a.disponibilidad,
            rush=meta_a.rush,
            goal_template="All Checkpoints in {{X}} Kingdoms",
        )
        cap = Celda(
            1,
            "40 Cap Regional Coins",
            40,
            ("e",),
            ("cap", "regionalcoins"),
            kingdom=meta_b.kingdom,
            disponibilidad=meta_b.disponibilidad,
            rush=meta_b.rush,
            goal_template="{{X}} Cap Regional Coins",
        )
        sand = Celda(
            2,
            "2 Sand Story Moons",
            2,
            ("e",),
            ("sand", "storymoons"),
            kingdom=meta_c.kingdom,
            disponibilidad=meta_c.disponibilidad,
            rush=meta_c.rush,
            goal_template="{{X}} Sand Story Moons",
        )
        # Sin historial: el set ya marca frontera Sand → no premiar Cap early.
        d = decidir_set(
            (cps, cap, sand),
            set_actual=8,
            completados=3,
            historial=[],
        )
        self.assertEqual(d.indice_optimo, 2)
        self.assertIn(2, d.indices_optimos)
        self.assertNotIn(1, d.indices_optimos)

    def test_sand_no_historia_antes_que_multi(self) -> None:
        """Sand Multi (historia) pierde frente a Cap/Flora sin historia Sand."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        meta_a = meta_para_objetivo("{{X}} Spark Pylon Moons", valor_range=2)
        meta_b = meta_para_objetivo("{{X}} Sand Multi-Moon[[s]]", valor_range=1)
        meta_c = meta_para_objetivo("{{X}} Flora Moons", valor_range=2)
        spark = Celda(
            0,
            "2 Spark Pylon Moons",
            2,
            ("e",),
            ("moontype", "cap"),
            kingdom="cap",
            disponibilidad="base",
            rush=meta_a.rush,
            goal_template="{{X}} Spark Pylon Moons",
        )
        multi = Celda(
            1,
            "1 Sand Multi-Moon",
            1,
            ("e",),
            ("storymoons", "sand"),
            kingdom="sand",
            disponibilidad="base",
            rush=meta_b.rush,
            goal_template="{{X}} Sand Multi-Moon[[s]]",
            tag="multi_moon",
        )
        flora = Celda(
            2,
            "2 Flora Moons",
            2,
            ("e",),
            ("moontype",),
            kingdom=meta_c.kingdom,
            disponibilidad=meta_c.disponibilidad,
            rush=meta_c.rush,
            goal_template="{{X}} Flora Moons",
        )
        d = decidir_set(
            (spark, multi, flora),
            set_actual=0,
            completados=0,
            historial=[],
        )
        self.assertNotIn(1, d.indices_optimos)
        self.assertNotEqual(d.indice_optimo, 1)

    def test_cascade_checkpoints_antes_que_toad_wp(self) -> None:
        """Cascade: 2 Checkpoints (base) > Captain Toad (WP); mapa abierto."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        cps = _cel(
            "2 Cascade Checkpoints",
            2,
            ("e",),
            ("checkpoints", "cascade"),
            "{{X}} Cascade Checkpoints",
        )
        toad = _cel(
            "Cascade Captain Toad Moon",
            None,
            ("e",),
            ("captaintoad", "cascade"),
            "Cascade Captain Toad Moon",
        )
        lak = _cel(
            "1 Lakitu-Fishing Moon",
            1,
            ("e",),
            ("moontype",),
            "{{X}} Lakitu-Fishing Moon[[s]]",
        )
        self.assertEqual(cps.disponibilidad, "base")
        self.assertEqual(toad.disponibilidad, "world_peace")
        d = decidir_set(
            (cps, toad, lak),
            set_actual=1,
            completados=0,
            historial=[],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0}))

    def test_cascade_checkpoints_base_antes_que_sand_ruins(self) -> None:
        """Early: Cascade Checkpoints (base) > 8 Sand Ruins; T-Rex WP no empata."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        ruins = _cel(
            "6 Sand Ruins Regional Coins",
            6,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Ruins Regional Coins",
        )
        cps = _cel(
            "4 Cascade Checkpoints",
            4,
            ("e",),
            ("checkpoints", "cascade"),
            "{{X}} Cascade Checkpoints",
        )
        trex = _cel(
            "2 T-Rex Moons",
            2,
            ("e",),
            ("subarea",),
            "{{X}} T-Rex Moons",
        )
        self.assertEqual(cps.disponibilidad, "base")
        self.assertEqual(trex.disponibilidad, "world_peace")
        d = decidir_set(
            (ruins, cps, trex),
            set_actual=0,
            completados=0,
            historial=[],
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        # Checkpoints base gana; T-Rex WP no boost (hay mate Cascade base).
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[1], scores[2])
        self.assertNotIn("cascade_wp_vs_salto", d.evaluaciones[2].detalle)

    def test_cap_checkpoints_y_frogs_antes_que_seeds(self) -> None:
        """Early: Cap Checkpoints ≈ Cap Frog (empate); Seeds Planted no compensa."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        cps = _cel(
            "2 Cap Checkpoints",
            2,
            ("e",),
            ("checkpoints", "cap"),
            "{{X}} Cap Checkpoints",
        )
        seeds = _cel(
            "3 Seeds Planted",
            3,
            ("e",),
            ("miscellaneous", "sand"),
            "{{X}} Seeds Planted",
        )
        frog = _cel(
            "2 Cap Frog Moons",
            2,
            ("e",),
            ("moontype", "cap"),
            "{{X}} Cap Frog Moons",
        )
        d = decidir_set(
            (cps, seeds, frog),
            set_actual=0,
            completados=0,
            historial=[],
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0, 2}))
        self.assertNotIn(1, d.indices_optimos)
        self.assertGreater(scores[0], scores[1])
        self.assertGreater(scores[2], scores[1])

    def test_hint_art_y_painting_lentas_frente_a_cap(self) -> None:
        """Artistic (Hint Art / Warp-Painting) no gana a Cap base early."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        m_frog = meta_para_objetivo(
            "{{X}} Cap Frog Moons",
            progression=("e",),
            board_categories=("moontype", "cap"),
            texto="2 Cap Frog Moons",
            valor_range=2,
        )
        frog = Celda(
            0,
            "2 Cap Frog Moons",
            2,
            ("e",),
            ("moontype", "cap"),
            kingdom=m_frog.kingdom,
            disponibilidad=m_frog.disponibilidad,
            rush=m_frog.rush,
            goal_template="{{X}} Cap Frog Moons",
        )
        hint = Celda(
            0,
            "Lake Hint Art Moon",
            None,
            ("m",),
            ("artistic", "lake"),
            tag="hint_art",
            kingdom="lake",
            disponibilidad="base",
            goal_template="Lake Hint Art Moon",
        )
        paint = Celda(
            0,
            "2 Warp-Painting Moons",
            2,
            ("m",),
            ("artistic",),
            tag="painting",
            kingdom="",
            disponibilidad="base",
            goal_template="{{X}} Warp-Painting Moons",
        )
        d = decidir_set(
            (frog, hint, paint),
            set_actual=0,
            completados=0,
            historial=[],
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0}))
        self.assertGreater(scores[0], scores[1])
        self.assertGreater(scores[0], scores[2])
        self.assertTrue(
            "art=hint_art_lento" in d.evaluaciones[1].detalle
            or "art=hint_vs_paint" in d.evaluaciones[1].detalle
        )
        self.assertTrue(
            "art=painting_lento" in d.evaluaciones[2].detalle
            or "art=paint_mejor_que_hint" in d.evaluaciones[2].detalle
            or "art=paint_salida" in d.evaluaciones[2].detalle
        )

    def test_pintura_antes_que_hint_art_en_reino(self) -> None:
        """En un reino: atravesar pintura ≫ Hint Art + TP al otro."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Sand Moons",
                2,
                ("e",),
                ("moontype", "sand"),
                "{{X}} Sand Moons",
            ),
            _cel(
                "2 Lake Moons",
                2,
                ("m",),
                ("moontype", "lake"),
                "{{X}} Lake Moons",
            ),
        ]
        paint = Celda(
            0,
            "Sand Warp-Painting Moon",
            None,
            ("m",),
            ("artistic", "sand"),
            tag="painting",
            kingdom="sand",
            disponibilidad="base",
            rush=10201400,
            goal_template="Sand Warp-Painting Moon",
        )
        hint = Celda(
            0,
            "Lake Hint Art Moon",
            None,
            ("m",),
            ("artistic", "lake"),
            tag="hint_art",
            kingdom="lake",
            disponibilidad="base",
            rush=10311500,
            goal_template="Lake Hint Art Moon",
        )
        plant = Celda(
            0,
            "3 Seeds Planted",
            3,
            ("e",),
            ("miscellaneous", "sand"),
            kingdom="sand",
            disponibilidad="base",
            rush=1301500,
            goal_template="{{X}} Seeds Planted",
            tag="seeds",
        )
        d = decidir_set(
            (hint, paint, plant),
            set_actual=12,
            completados=12,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[0])
        self.assertIn("art=hint_vs_paint", d.evaluaciones[0].detalle)
        self.assertTrue(
            "art=paint_mejor_que_hint" in d.evaluaciones[1].detalle
            or "art=paint_salida" in d.evaluaciones[1].detalle
            or "K=paint_routing" in d.evaluaciones[1].detalle
        )

    def test_pintura_sand_antes_que_seed_lake(self) -> None:
        """En Lake: pintar hacia Sand/Luncheon ≫ Special Seed (Spiky Passage WP)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Sand Moons",
                2,
                ("e",),
                ("moontype", "sand"),
                "{{X}} Sand Moons",
            ),
            _cel(
                "2 Lake Moons",
                2,
                ("m",),
                ("moontype", "lake"),
                "{{X}} Lake Moons",
            ),
        ]
        seed = Celda(
            0,
            "1 Special Seed Moon",
            1,
            ("m",),
            ("miscellaneous", "lake"),
            kingdom="lake",
            disponibilidad="world_peace",
            rush=11401400,
            goal_template="{{X}} Special Seed Moon[[s]]",
            tag="seeds",
        )
        paint = Celda(
            0,
            "Sand Warp-Painting Moon",
            None,
            ("m",),
            ("artistic", "sand"),
            tag="painting",
            kingdom="sand",
            disponibilidad="base",
            rush=10201400,
            goal_template="Sand Warp-Painting Moon",
        )
        plant = Celda(
            0,
            "3 Seeds Planted",
            3,
            ("e",),
            ("miscellaneous", "sand"),
            kingdom="sand",
            disponibilidad="base",
            rush=1301500,
            goal_template="{{X}} Seeds Planted",
            tag="seeds",
        )
        d = decidir_set(
            (seed, paint, plant),
            set_actual=12,
            completados=12,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[1], scores[2])
        self.assertIn("seed=lake_vs_paint", d.evaluaciones[0].detalle)
        self.assertTrue(
            "art=paint_mejor_que_seed" in d.evaluaciones[1].detalle
            or "art=paint_salida" in d.evaluaciones[1].detalle
            or "K=paint_salida" in d.evaluaciones[1].detalle
        )

    def test_wooded_special_seed_antes_que_pintura(self) -> None:
        """En Wooded: Deep Woods special seed ≫ mid_story + Warp-Painting."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Lake Moons",
                2,
                ("m",),
                ("moontype", "lake"),
                "{{X}} Lake Moons",
            ),
            _cel(
                "2 Wooded Moons",
                2,
                ("m",),
                ("moontype", "wooded"),
                "{{X}} Wooded Moons",
            ),
        ]
        seed = Celda(
            0,
            "1 Special Seed Moon",
            1,
            ("m",),
            ("miscellaneous", "wooded"),
            kingdom="wooded",
            disponibilidad="base",
            rush=11401400,
            goal_template="{{X}} Special Seed Moon[[s]]",
            tag="seeds",
        )
        paint = Celda(
            0,
            "Wooded Warp-Painting Moon",
            None,
            ("m", "l"),
            ("artistic", "wooded"),
            tag="painting",
            kingdom="wooded",
            disponibilidad="mid_story",
            rush=10411400,
            goal_template="Wooded Warp-Painting Moon",
        )
        hint = Celda(
            0,
            "Lake Hint Art Moon",
            None,
            ("m",),
            ("artistic", "lake"),
            tag="hint_art",
            kingdom="lake",
            disponibilidad="base",
            rush=10311500,
            goal_template="Lake Hint Art Moon",
        )
        d = decidir_set(
            (paint, seed, hint),
            set_actual=14,
            completados=14,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertGreater(scores[1], scores[0])
        self.assertIn("seed=special_wooded", d.evaluaciones[1].detalle)
        self.assertTrue(
            "art=wooded_paint_vs_local" in d.evaluaciones[0].detalle
            or "art=wooded_paint_mid" in d.evaluaciones[0].detalle
        )

    def test_clusters_secundarios_no_son_correctos(self) -> None:
        """Empate 2.º–3.º no cuenta; solo el cluster de cabeza."""
        from Comun.decision import EvaluacionGoal, clusters_por_score

        evas = (
            EvaluacionGoal(0, 10.0, "best"),
            EvaluacionGoal(1, 7.01, "b"),
            EvaluacionGoal(2, 7.00, "c"),
        )
        clusters = clusters_por_score(evas, eps=0.06)
        self.assertEqual(clusters[0], (0,))
        self.assertEqual(frozenset(clusters[1]), frozenset({1, 2}))

    def test_celda_generada_trae_rush_hub(self) -> None:
        from Comun.generador import generar_tablero

        tablero = generar_tablero_valido(self.combined, seed=11)
        con_rush = [c for c in tablero.celdas if c.rush is not None]
        self.assertGreater(len(con_rush), 50)
        self.assertTrue(any(c.kingdom or c.disponibilidad for c in con_rush))

    def test_cascade_moon_rock_tras_sand_antes_que_stickers(self) -> None:
        """Tras anclar Sand: Cascade Moon Rock (fija) > Stickers / regionals Cascade."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "Call Jaxi from 5 Stands",
                5,
                ("e",),
                ("miscellaneous", "sand"),
                "Call Jaxi from {{X}} Stand[[s]]",
            ),
            _cel("Sand Talkatoo", None, ("e",), ("sand", "talkatoo"), "Sand Talkatoo"),
        ]
        stickers = _cel("3 Stickers", 3, ("e",), ("shopping",), "{{X}} Stickers")
        regionals = _cel(
            "45 Cascade Regional Coins",
            45,
            ("e",),
            ("regionalcoins", "cascade"),
            "{{X}} Cascade Regional Coins",
        )
        rock = _cel(
            "Cascade Moon Rock",
            None,
            ("e",),
            ("cascade", "moonrock"),
            "Cascade Moon Rock",
        )
        d = decidir_set(
            (stickers, regionals, rock),
            set_actual=2,
            completados=2,
            historial=hist,
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        self.assertNotIn(0, d.indices_optimos)
        self.assertNotIn(1, d.indices_optimos)

    def test_orden_bca_destructible_antes_que_sand_regionals(self) -> None:
        """En Sand: 1 Destructible Block > 6 8-Bit Regional > 50 Sand Regional."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        sand = _cel(
            "50 Sand Regional Coins",
            50,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Regional Coins",
        )
        dest = _cel(
            "1 Destructible Block Moon",
            1,
            ("e",),
            ("moontype",),
            "{{X}} Destructible Block Moon[[s]]",
        )
        bit = _cel(
            "6 8-Bit Regional Coins",
            6,
            ("e",),
            ("regionalcoins",),
            "{{X}} 8-Bit Regional Coins",
        )
        self.assertEqual(dest.kingdom, "sand")

        hist = [
            _cel(
                "Call Jaxi from 5 Stands",
                5,
                ("e",),
                ("miscellaneous", "sand"),
                "Call Jaxi from {{X}} Stand[[s]]",
            ),
            _cel("Sand Talkatoo", None, ("e",), ("sand", "talkatoo"), "Sand Talkatoo"),
        ]
        d = decidir_set(
            (sand, dest, bit),
            set_actual=8,
            completados=2,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        # Orden B > C > A
        self.assertGreater(scores[1], scores[2])
        self.assertGreater(scores[2], scores[0])
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertNotIn(0, d.indices_optimos)
        self.assertNotIn(2, d.indices_optimos)

    def test_early_sand_oasis_antes_que_ntt(self) -> None:
        """Sand temprano: Oasis > NTT (NTT aún espera ~20 min reales)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        oasis = _cel(
            "3 Sand Oasis Moons",
            3,
            ("e",),
            ("moontype", "sand"),
            "{{X}} Sand Oasis Moons",
        )
        shop = _cel(
            "3 Shop Moons",
            3,
            ("e",),
            ("shopping",),
            "{{X}} Shop Moons",
        )
        ntt = _cel(
            "1 Seed Moon (No Time Travel)",
            1,
            ("e",),
            ("miscellaneous",),
            "{{X}} Seed Moon (No Time Travel)",
        )
        d = decidir_set(
            (oasis, shop, ntt),
            set_actual=2,
            completados=0,
            historial=[],
        )
        # Ejemplo original: A correcta, C incorrecta (timer NTT).
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[0], scores[2])
        self.assertGreater(scores[0], scores[1])
        self.assertNotIn(2, d.indices_optimos)

    def test_sand_jaxi_antes_que_cascade_talkatoo_wp_tras_1_sand(self) -> None:
        """Tras 1 Sand: 12 Jaxi (continuidad) > Cascade Talkatoo WP / NTT.

        Talkatoo Cascade es WP (no freebie); Jaxi en Sand sí merece el set.
        """
        from Comun.decision import (
            _es_sencillo_cap_cascade,
            decidir_set,
        )
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        talk = _cel(
            "Cascade Talkatoo",
            None,
            ("e",),
            ("cascade", "talkatoo"),
            "Cascade Talkatoo",
        )
        shiny = _cel(
            "1 Shiny Rock Moon",
            1,
            ("e", "n"),
            ("moontype",),
            "{{X}} Shiny Rock Moon[[s]]",
        )
        ntt = _cel(
            "1 Seed Moon (No Time Travel)",
            1,
            ("e",),
            ("moontype", "sand"),
            "{{X}} Seed Moon (No Time Travel)",
        )
        jaxi = _cel(
            "12 Sand Jaxi Regional Coins",
            12,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Jaxi Regional Coins",
        )
        hist = [
            _cel(
                "8 Sand Tostarena Regional Coins",
                8,
                ("e",),
                ("regionalcoins", "sand"),
                "{{X}} Sand Tostarena Regional Coins",
            )
        ]
        self.assertEqual(talk.disponibilidad, "world_peace")
        self.assertEqual(shiny.disponibilidad, "revisit")
        self.assertFalse(_es_sencillo_cap_cascade(talk))
        self.assertTrue(_es_sencillo_cap_cascade(shiny))
        d = decidir_set(
            (talk, ntt, jaxi),
            set_actual=4,
            completados=1,
            historial=hist,
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        self.assertGreater(scores[2], scores[0])
        self.assertGreater(scores[2], scores[1])
        self.assertNotIn(1, d.indices_optimos)

    def test_sand_slots_antes_que_sheep(self) -> None:
        """En Sand: Slots (ciudad) > Sheep (pasadas las ruinas); no Cascade."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        slots = _cel(
            "1 Slots Moon",
            1,
            ("e",),
            ("moontype",),
            "{{X}} Slots Moon[[s]]",
        )
        shop = _cel(
            "Cascade Shop Moon",
            None,
            ("e",),
            ("cascade", "shopping"),
            "Cascade Shop Moon",
        )
        sheep = _cel(
            "Sand Sheep Moon",
            None,
            ("e",),
            ("moontype", "sand"),
            "Sand Sheep Moon",
        )
        hist = [
            _cel("Sand Talkatoo", None, ("e",), ("sand", "talkatoo"), "Sand Talkatoo"),
        ]
        d = decidir_set(
            (slots, shop, sheep),
            set_actual=5,
            completados=2,
            historial=hist,
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[0], scores[2])
        self.assertGreater(scores[0], scores[1])

    def test_sand_tostarena_moons_antes_que_ice_regionals(self) -> None:
        """Tras Talkatoo+Sheep: 4 Tostarena Moons (hub) > 4 Ice Regionals (cueva).

        Ice Caves es subárea lejos; 4 púrpuras no deben parecer más baratas
        que 4 lunas de ciudad.
        """
        from Comun.decision import (
            _kind_umbral,
            decidir_set,
            distancia_intra_reino,
            esfuerzo_umbral,
        )
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "Sand Talkatoo",
                None,
                ("e",),
                ("sand", "talkatoo"),
                "Sand Talkatoo",
            ),
            _cel(
                "Sand Sheep Moon",
                None,
                ("e",),
                ("sand", "moontype"),
                "Sand Sheep Moon",
            ),
        ]
        tost = _cel(
            "4 Sand Tostarena Moons",
            4,
            ("e",),
            ("sand", "moontype"),
            "{{X}} Sand Tostarena Moons",
        )
        cap = _cel(
            "40 Cap Regional Coins",
            40,
            ("e",),
            ("cap", "regionalcoins"),
            "{{X}} Cap Regional Coins",
        )
        ice = _cel(
            "4 Sand Ice Regional Coins",
            4,
            ("e",),
            ("sand", "regionalcoins"),
            "{{X}} Sand Ice Regional Coins",
        )
        self.assertEqual(_kind_umbral(ice), "regional_sub")
        self.assertGreater(distancia_intra_reino(ice), distancia_intra_reino(tost))
        e_ice, _ = esfuerzo_umbral(ice)
        self.assertGreater(e_ice, 1.0)  # no “casi gratis” como regional abierto
        d = decidir_set(
            (tost, cap, ice),
            set_actual=2,
            completados=2,
            historial=hist,
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[0], scores[2])

    def test_sand_slots_antes_que_ruins_regionals(self) -> None:
        """1 Slots (Tostarena) > 6 Sand Ruins Regionals (más lejos)."""
        from Comun.decision import decidir_set, _kind_umbral
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        ruins = _cel(
            "6 Sand Ruins Regional Coins",
            6,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Ruins Regional Coins",
        )
        bino = _cel(
            "Capture 3 Binoculars",
            3,
            ("e",),
            ("miscellaneous",),
            "Capture {{X}} Binocular[[s]]",
        )
        slots = _cel(
            "1 Slots Moon",
            1,
            ("e",),
            ("moontype",),
            "{{X}} Slots Moon[[s]]",
        )
        self.assertEqual(slots.kingdom, "sand")
        self.assertEqual(_kind_umbral(ruins), "regional")
        d = decidir_set(
            (ruins, bino, slots),
            set_actual=3,
            completados=1,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[2], scores[0])

    def test_sand_hub_shop_slots_tostarena_empate(self) -> None:
        """Early Sand: Shop ≳ Slots ≈ 4 Tostarena (triple cabeza; Shop gana fino)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        tos = _cel(
            "4 Sand Tostarena Moons",
            4,
            ("e",),
            ("moontype", "sand"),
            "{{X}} Sand Tostarena Moons",
        )
        shop = _cel(
            "Sand Shop Moon",
            None,
            ("e",),
            ("sand", "shopping"),
            "Sand Shop Moon",
        )
        slots = _cel(
            "1 Slots Moon",
            1,
            ("e",),
            ("moontype",),
            "{{X}} Slots Moon[[s]]",
        )
        d = decidir_set(
            (tos, shop, slots),
            set_actual=2,
            completados=0,
            historial=[],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({0, 1, 2}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreaterEqual(scores[1], scores[2])  # Shop ≳ Slots
        self.assertEqual(d.indice_optimo, 1)

    def test_sand_jaxi_stands_antes_que_checkpoints_altos(self) -> None:
        """Sand: 3/5/7 Call Jaxi ≫ 6/8 Checkpoints (unlock ≈ 4 CP).

        1 stand ≈ desbloquear Jaxi (~4 CP). Con Jaxi, farmear stands es más
        rápido que seguir pillando checkpoints altos.
        """
        from Comun.decision import decidir_set, esfuerzo_umbral
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        j1 = _cel(
            "Call Jaxi from 1 Stand",
            1,
            ("e",),
            ("miscellaneous", "sand"),
            "Call Jaxi from {{X}} Stand[[s]]",
        )
        cp4 = _cel(
            "4 Sand Checkpoints",
            4,
            ("e",),
            ("checkpoints", "sand"),
            "{{X}} Sand Checkpoints",
        )
        e1, k1 = esfuerzo_umbral(j1)
        e4, k4 = esfuerzo_umbral(cp4)
        self.assertEqual(k1, "jaxi_stand")
        self.assertEqual(k4, "checkpoint")
        self.assertAlmostEqual(e1, e4, places=2)  # unlock ≈ 4 CP

        pyr = _cel(
            "4 Sand Pyramid Moons",
            4,
            ("e", "m"),
            ("moontype", "sand"),
            "{{X}} Sand Pyramid Moons",
        )
        cp6 = _cel(
            "6 Sand Checkpoints",
            6,
            ("e",),
            ("checkpoints", "sand"),
            "{{X}} Sand Checkpoints",
        )
        j3 = _cel(
            "Call Jaxi from 3 Stands",
            3,
            ("e",),
            ("miscellaneous", "sand"),
            "Call Jaxi from {{X}} Stand[[s]]",
        )
        d = decidir_set(
            (pyr, cp6, j3),
            set_actual=0,
            completados=0,
            historial=[],
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        self.assertGreater(scores[2], scores[1])
        self.assertGreater(scores[2], scores[0])
        self.assertIn("umb_jaxi", d.evaluaciones[2].detalle)

        j5 = _cel(
            "Call Jaxi from 5 Stands",
            5,
            ("e",),
            ("miscellaneous", "sand"),
            "Call Jaxi from {{X}} Stand[[s]]",
        )
        cp8 = _cel(
            "8 Sand Checkpoints",
            8,
            ("e",),
            ("checkpoints", "sand"),
            "{{X}} Sand Checkpoints",
        )
        d2 = decidir_set(
            (cp8, j5, pyr),
            set_actual=2,
            completados=0,
            historial=[],
        )
        s2 = {e.indice: e.score for e in d2.evaluaciones}
        self.assertEqual(frozenset(d2.indices_optimos), frozenset({1}))
        self.assertGreater(s2[1], s2[0])

    def test_sand_orden_bac_tostarena_regionals_jaxi_checkpoints(self) -> None:
        """Early Sand: 16 Tostarena Regionals > Call Jaxi 1 > 8 Checkpoints.

        16 gana porque cabe en las ~20 púrpuras base de la ciudad (sin las ~9 WP).
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        jaxi = _cel(
            "Call Jaxi from 1 Stand",
            1,
            ("e",),
            ("miscellaneous", "sand"),
            "Call Jaxi from {{X}} Stand[[s]]",
        )
        reg = _cel(
            "16 Sand Tostarena Regional Coins",
            16,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Tostarena Regional Coins",
        )
        cp = _cel(
            "8 Sand Checkpoints",
            8,
            ("e",),
            ("checkpoints", "sand"),
            "{{X}} Sand Checkpoints",
        )
        d = decidir_set(
            (jaxi, reg, cp),
            set_actual=3,
            completados=1,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertNotEqual(d.indice_optimo, 3)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[0])  # B > A
        self.assertGreater(scores[0], scores[2])  # A > C

        # 24 ya pasa el pool base (~20) → WP; no debe ganar a Jaxi 1 early.
        reg24 = _cel(
            "24 Sand Tostarena Regional Coins",
            24,
            ("m",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Tostarena Regional Coins",
        )
        d24 = decidir_set(
            (jaxi, reg24, cp),
            set_actual=3,
            completados=1,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        s24 = {e.indice: e.score for e in d24.evaluaciones}
        self.assertGreater(s24[0], s24[1])  # Jaxi 1 > 24 Tostarena (WP)

    def test_sand_oasis_antes_que_ruins_regionals_completas(self) -> None:
        """Early Sand: 3 Oasis Moons ≥ 15 Ruins Regionals (casi pool; lejos)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        oasis = _cel(
            "3 Sand Oasis Moons",
            3,
            ("e",),
            ("moontype", "sand"),
            "{{X}} Sand Oasis Moons",
        )
        ruins = _cel(
            "15 Sand Ruins Regional Coins",
            15,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Ruins Regional Coins",
        )
        casc = _cel(
            "35 Cascade Regional Coins",
            35,
            ("e",),
            ("regionalcoins", "cascade"),
            "{{X}} Cascade Regional Coins",
        )
        d = decidir_set(
            (oasis, ruins, casc),
            set_actual=3,
            completados=1,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertEqual(d.indice_optimo, 0)
        self.assertIn(0, d.indices_optimos)
        self.assertGreaterEqual(scores[0], scores[1])  # Oasis ≥ Ruins 15
        self.assertGreater(scores[1], scores[2])  # Ruins > Cascade

    def test_sand_moe_eye_wp_tras_tostarena(self) -> None:
        """3 Moe-Eye = WP + lejos; 4 Tostarena (base, ciudad) es más rápida."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        moe = _cel(
            "3 Sand Moe-Eye Moons",
            3,
            ("e",),
            ("sand", "subarea"),
            "{{X}} Sand Moe-Eye Moons",
        )
        tos = _cel(
            "4 Sand Tostarena Moons",
            4,
            ("e",),
            ("moontype", "sand"),
            "{{X}} Sand Tostarena Moons",
        )
        reg = _cel(
            "75 Total Regional Coins",
            75,
            ("e",),
            ("regionalcoins",),
            "{{X}} Total Regional Coins",
        )
        self.assertEqual(moe.disponibilidad, "world_peace")
        self.assertEqual(tos.disponibilidad, "base")
        d = decidir_set(
            (moe, tos, reg),
            set_actual=5,
            completados=2,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[0])

    def test_tostarena_antes_que_koopa_y_shiny_revisit(self) -> None:
        """Early: 4 Tostarena (hub) > Koopa northwest > Cascade Shiny (revisit)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        shiny = _cel(
            "1 Shiny Rock Moon",
            1,
            ("e", "n"),
            ("moontype",),
            "{{X}} Shiny Rock Moon[[s]]",
        )
        tos = _cel(
            "4 Sand Tostarena Moons",
            4,
            ("e", "m"),
            ("moontype", "sand", "tostarena"),
            "{{X}} Sand Tostarena Moons",
        )
        koopa = _cel(
            "1 Koopa Trace-Walking Moon",
            1,
            ("e", "n"),
            ("moontype",),
            "{{X}} Koopa Trace-Walking Moon[[s]]",
        )
        self.assertEqual(shiny.disponibilidad, "revisit")
        self.assertEqual(shiny.kingdom, "cascade")
        self.assertEqual(tos.disponibilidad, "base")
        d = decidir_set(
            (shiny, tos, koopa),
            set_actual=1,
            completados=0,
            historial=[],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[2])  # Tostarena > Koopa
        self.assertGreater(scores[2], scores[0])  # Koopa > Shiny revisit

    def test_levers_antes_que_sand_ruins_regionals(self) -> None:
        """Activate 2 Levers > 12 Sand Ruins Regional; Broodals peor."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        bro = _cel(
            "3 Broodal Fights",
            3,
            ("e", "m"),
            ("miscellaneous",),
            "{{X}} Broodal Fights",
        )
        lev = _cel(
            "Activate 2 Levers",
            2,
            ("e",),
            ("miscellaneous",),
            "Activate {{X}} Lever[[s]]",
        )
        ru = _cel(
            "12 Sand Ruins Regional Coins",
            12,
            ("e",),
            ("regionalcoins", "sand"),
            "{{X}} Sand Ruins Regional Coins",
        )
        d = decidir_set(
            (bro, lev, ru),
            set_actual=6,
            completados=3,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[2])
        self.assertGreater(scores[1], scores[0])

    def test_8bit_antes_que_ntt_en_sand_temprano(self) -> None:
        """Sand temprano: 6 8-Bit Regional > NTT (aún espera ~20 min)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        reg = _cel(
            "50 Sand Regional Coins",
            50,
            ("e",),
            ("sand", "regionalcoins"),
            "{{X}} Sand Regional Coins",
        )
        ntt = _cel(
            "1 Seed Moon (No Time Travel)",
            1,
            ("e",),
            ("sand", "moontype"),
            "{{X}} Seed Moon (No Time Travel)",
        )
        bit = _cel(
            "6 8-Bit Regional Coins",
            6,
            ("e",),
            ("regionalcoins",),
            "{{X}} 8-Bit Regional Coins",
        )
        hist = [
            _cel("Sand Talkatoo", None, ("e",), ("sand", "talkatoo"), "Sand Talkatoo"),
        ]
        d = decidir_set(
            (reg, ntt, bit),
            set_actual=5,
            completados=2,
            historial=hist,
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({2}))
        self.assertNotIn(1, d.indices_optimos)

    def test_sand_story_antes_que_8bit_que_exige_cascade(self) -> None:
        """S4 en Sand: 2 Story local > 3 8-Bit (solo 2 en Sand → obliga Cascade)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel("Sand Moon Rock", None, ("e",), ("sand",), "Sand Moon Rock"),
            _cel(
                "2 Sand Moe-Eye Moons",
                2,
                ("e",),
                ("sand",),
                "{{X}} Sand Moe-Eye Moons",
            ),
            _cel("Sand Talkatoo", None, ("e",), ("sand",), "Sand Talkatoo"),
        ]
        lake = _cel(
            "Lake Shop Moon",
            None,
            ("m",),
            ("lake", "shop"),
            "Lake Shop Moon",
        )
        eight = _cel(
            "3 8-Bit Moons",
            3,
            ("e",),
            ("moontype",),
            "{{X}} 8-Bit Moons",
        )
        story = _cel(
            "2 Sand Story Moons",
            2,
            ("e",),
            ("sand", "storymoons"),
            "{{X}} Sand Story Moons",
        )
        d = decidir_set(
            (lake, eight, story),
            set_actual=3,
            completados=3,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 2)
        self.assertIn(2, d.indices_optimos)
        self.assertNotIn(1, d.indices_optimos)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[2], scores[1])
        self.assertIn("8bit_atras", d.evaluaciones[1].detalle)

    def test_sand_story_antes_que_volver_cascade_al_cerrar(self) -> None:
        """Tras 4 Sand: 2 Story local > 3 Cascade CP (no volver atrás al cerrar)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Sand Jaxi Moons",
                2,
                ("e",),
                ("sand",),
                "{{X}} Sand Jaxi Moons",
            ),
            _cel(
                "Call Jaxi from 1 Stand",
                1,
                ("e",),
                ("sand",),
                "Call Jaxi from {{X}} Stands",
            ),
            _cel(
                "Call Jaxi from 3 Stands",
                3,
                ("e",),
                ("sand",),
                "Call Jaxi from {{X}} Stands",
            ),
            _cel(
                "3 Sand Oasis Moons",
                3,
                ("e",),
                ("sand",),
                "{{X}} Sand Oasis Moons",
            ),
        ]
        story = _cel(
            "2 Sand Story Moons",
            2,
            ("e",),
            ("sand", "storymoons"),
            "{{X}} Sand Story Moons",
        )
        casc = _cel(
            "3 Cascade Checkpoints",
            3,
            ("e",),
            ("cascade", "checkpoints"),
            "{{X}} Cascade Checkpoints",
        )
        wood = _cel(
            "6 Wooded Checkpoints",
            6,
            ("m",),
            ("wooded", "checkpoints"),
            "{{X}} Wooded Checkpoints",
        )
        d = decidir_set(
            (story, casc, wood),
            set_actual=4,
            completados=4,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 0)
        self.assertIn(0, d.indices_optimos)
        self.assertNotIn(1, d.indices_optimos)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[0], scores[1])
        self.assertIn("hist_lenta_cierre", d.evaluaciones[0].detalle)
        self.assertIn("K=atras", d.evaluaciones[1].detalle)

    def test_cascade_2cp_gratis_aunque_sand_saturado(self) -> None:
        """2 Cascade CP es progresión garantizada → gana aunque Sand esté lleno."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Sand Jaxi Moons",
                2,
                ("e",),
                ("sand",),
                "{{X}} Sand Jaxi Moons",
            ),
            _cel(
                "Call Jaxi from 1 Stand",
                1,
                ("e",),
                ("sand",),
                "Call Jaxi from {{X}} Stands",
            ),
            _cel(
                "Call Jaxi from 3 Stands",
                3,
                ("e",),
                ("sand",),
                "Call Jaxi from {{X}} Stands",
            ),
            _cel(
                "3 Sand Oasis Moons",
                3,
                ("e",),
                ("sand",),
                "{{X}} Sand Oasis Moons",
            ),
        ]
        story = _cel(
            "2 Sand Story Moons",
            2,
            ("e",),
            ("sand", "storymoons"),
            "{{X}} Sand Story Moons",
        )
        casc = _cel(
            "2 Cascade Checkpoints",
            2,
            ("e",),
            ("cascade", "checkpoints"),
            "{{X}} Cascade Checkpoints",
        )
        wood = _cel(
            "6 Wooded Checkpoints",
            6,
            ("m",),
            ("wooded", "checkpoints"),
            "{{X}} Wooded Checkpoints",
        )
        d = decidir_set(
            (story, casc, wood),
            set_actual=4,
            completados=4,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 1)
        self.assertIn(1, d.indices_optimos)
        self.assertNotIn(0, d.indices_optimos)
        self.assertIn("cascade_cp_gratis", d.evaluaciones[1].detalle)
    def test_sand_gp_antes_que_skip_tras_cascade(self) -> None:
        """Tras 1 Cascade CP: 2 Sand GP > Skip / 4 Jaxi / 24 Sand Moons.

        GP son más rápidas que otros tipos; 2 GP salvan fluidez al avanzar a Sand.
        """
        from Comun.decision import decidir_set, set_rompe_fluidez, idx_frontera_historial
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
            *,
            tag: str | None = None,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
                tag=tag,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                tag=tag,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "3 Cascade Checkpoints",
                3,
                ("e",),
                ("cascade", "checkpoints"),
                "{{X}} Cascade Checkpoints",
            )
        ]
        moons = _cel(
            "24 Sand Moons",
            24,
            ("e",),
            ("sand", "kingdommoons"),
            "{{X}} Sand Moons",
        )
        jaxi = _cel(
            "4 Sand Jaxi Moons",
            4,
            ("e",),
            ("sand", "moontype"),
            "{{X}} Sand Jaxi Moons",
        )
        gp = _cel(
            "2 Sand Ground Pound Moons",
            2,
            ("e",),
            ("sand", "moontype"),
            "{{X}} Sand Ground Pound Moons",
            tag="ground_pound",
        )
        trio = (moons, jaxi, gp)
        self.assertFalse(
            set_rompe_fluidez(
                trio, hist, frontera=idx_frontera_historial(hist)
            )
        )
        d = decidir_set(
            trio,
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 2)
        self.assertNotEqual(d.indice_optimo, 3)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[2], scores[1])
        self.assertGreater(scores[2], scores[0])
        self.assertIn("umb_gp", d.evaluaciones[2].detalle)

    def test_sand_levers_cap_subarea_vs_toad_y_sand30(self) -> None:
        """Tras 1 Sand (Levers): Cap 2/4 pueden ganar; Cap 6 / Toad / 30 → no.

        Toad = 3 reinos (nunca); 30 Moons = grind (nunca); Cap 6 revisit lento
        → Skip; Cap 2–4 sí pueden abandonar Sand.
        """
        from Comun.decision import (
            _es_opcion_lenta,
            decidir_set,
            set_demasiado_lento,
        )
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "Activate 2 Levers",
                2,
                ("e",),
                ("sand", "storymoons"),
                "Activate {{X}} Levers",
            )
        ]
        toad = _cel(
            "3 Captain Toad Moons",
            3,
            ("e",),
            ("captaintoad",),
            "{{X}} Captain Toad Moons",
        )
        sand30 = _cel(
            "30 Sand Moons",
            30,
            ("e",),
            ("sand", "kingdommoons"),
            "{{X}} Sand Moons",
        )
        self.assertTrue(_es_opcion_lenta(toad))

        for n in (2, 4):
            cap = _cel(
                f"{n} Cap Sub-Area Moons",
                n,
                ("e",),
                ("cap", "subarea"),
                "{{X}} Cap Sub-Area Moons",
            )
            self.assertFalse(_es_opcion_lenta(cap), n)
            d = decidir_set(
                (toad, cap, sand30),
                set_actual=1,
                completados=1,
                historial=hist,
            )
            self.assertEqual(d.indice_optimo, 1, f"Cap {n} debería ganar")
            self.assertNotIn(0, d.indices_optimos)
            self.assertNotIn(2, d.indices_optimos)

        cap6 = _cel(
            "6 Cap Sub-Area Moons",
            6,
            ("e",),
            ("cap", "subarea"),
            "{{X}} Cap Sub-Area Moons",
        )
        trio6 = (toad, cap6, sand30)
        self.assertTrue(_es_opcion_lenta(cap6))
        self.assertTrue(set_demasiado_lento(trio6))
        d6 = decidir_set(
            trio6,
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d6.indice_optimo, 3)
        self.assertTrue(d6.motivo_skip)

    def test_fluidez_1_sand_globals_skip_cap_cascade_ok(self) -> None:
        """1 Sand: globals → Skip; Cap/Cascade sencillo → se coge (abandona Sand)."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Sand Moe-Eye Moons",
                2,
                ("e",),
                ("sand", "subarea"),
                "{{X}} Sand Moe-Eye Moons",
            )
        ]
        psw = _cel(
            "Activate 1 P-Switches",
            1,
            ("e",),
            ("storymoons",),
            "Activate {{X}} P-Switches",
        )
        stickers = _cel("3 Stickers", 3, ("e",), ("shopping",), "{{X}} Stickers")
        souv = _cel("4 Souvenirs", 4, ("e",), ("shopping",), "{{X}} Souvenirs")
        d_skip = decidir_set(
            (psw, stickers, souv),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d_skip.indice_optimo, 3)
        self.assertIn("fluidez", d_skip.motivo_skip)

        rock = _cel(
            "Cascade Moon Rock",
            None,
            ("e",),
            ("cascade", "moonrock"),
            "Cascade Moon Rock",
        )
        lake = _cel(
            "2 Lake Story Moons",
            2,
            ("e",),
            ("lake", "storymoons"),
            "{{X}} Lake Story Moons",
        )
        d_rock = decidir_set(
            (stickers, lake, rock),
            set_actual=1,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d_rock.indice_optimo, 2)
        self.assertNotEqual(d_rock.indice_optimo, 3)

    def test_sand_outfit_door_antes_que_cap_subarea_y_moe_eye(self) -> None:
        """Tras 1 Cascade: Sand Outfit Door (fija) > Cap 6 Sub-Area / 2 Moe-Eye.

        No forzar Skip por fluidez: el avance al siguiente reino con goal fija
        barata (Outfit Door en Tostarena) merece el set.
        """
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "Cascade Moon Rock",
                None,
                ("e",),
                ("cascade", "moonrock"),
                "Cascade Moon Rock",
            )
        ]
        cap = _cel(
            "6 Cap Sub-Area Moons",
            6,
            ("e",),
            ("cap", "subarea"),
            "{{X}} Cap Sub-Area Moons",
        )
        outfit = _cel(
            "Sand Outfit Door Moon",
            None,
            ("e",),
            ("subarea", "sand"),
            "Sand Outfit Door Moon",
        )
        moe = _cel(
            "2 Sand Moe-Eye Moons",
            2,
            ("e",),
            ("sand", "subarea"),
            "{{X}} Sand Moe-Eye Moons",
        )
        d = decidir_set(
            (cap, outfit, moe),
            set_actual=3,
            completados=1,
            historial=hist,
        )
        self.assertEqual(frozenset(d.indices_optimos), frozenset({1}))
        self.assertNotEqual(d.indice_optimo, 3)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[1], scores[2])

    def test_small_kingdom_regionals_tras_cascade(self) -> None:
        """En Cascade: All Regionals 1 Small Kingdom = continuidad; desde Sand no."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        para = _cel(
            "2 Paragoomba Moons",
            2,
            ("e",),
            ("moontype",),
            "{{X}} Paragoomba Moons",
        )
        small = _cel(
            "All Regional Coins in 1 Small Kingdom",
            1,
            ("e", "m"),
            ("regionalcoins",),
            "All Regional Coins in {{X}} Small Kingdom[[s]]",
        )
        timer = _cel(
            "4 Timer Challenge Moons",
            4,
            ("e",),
            ("moontype",),
            "{{X}} Timer Challenge Moon[[s]]",
        )
        hist_cas = [
            _cel(
                "Cascade Moon Rock",
                None,
                ("e",),
                ("cascade", "moonrock"),
                "Cascade Moon Rock",
            )
        ]
        d_cas = decidir_set(
            (para, small, timer),
            set_actual=1,
            completados=1,
            historial=hist_cas,
        )
        self.assertEqual(d_cas.indice_optimo, 1)
        self.assertNotEqual(d_cas.indice_optimo, 3)

        # Cascade Shop es revisit: pierde ante Small Kingdom regionals.
        shop = _cel(
            "Cascade Shop Moon",
            None,
            ("e",),
            ("cascade", "shopping"),
            "Cascade Shop Moon",
        )
        self.assertEqual(shop.disponibilidad, "revisit")
        d_shop = decidir_set(
            (small, shop, timer),
            set_actual=1,
            completados=1,
            historial=hist_cas,
        )
        self.assertEqual(d_shop.indice_optimo, 0)
        scores = {e.indice: e.score for e in d_shop.evaluaciones}
        self.assertGreater(scores[0], scores[1])

        hist_sand = [
            _cel(
                "2 Sand Moe-Eye Moons",
                2,
                ("e",),
                ("sand", "subarea"),
                "{{X}} Sand Moe-Eye Moons",
            )
        ]
        d_sand = decidir_set(
            (para, small, timer),
            set_actual=1,
            completados=1,
            historial=hist_sand,
        )
        self.assertEqual(d_sand.indice_optimo, 3)
        self.assertIn("fluidez", d_sand.motivo_skip)

    def test_sand_ruins_antes_que_large_kingdom_regionals(self) -> None:
        """En Sand: 8 Ruins > All Regionals Large (emln global); 10 WP → Skip."""
        from Comun.decision import decidir_set, esfuerzo_umbral
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
            *,
            dispon: str | None = None,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=dispon or m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        ruins8 = _cel(
            "8 Sand Ruins Moons",
            8,
            ("e", "m"),
            ("sand", "moontype"),
            "{{X}} Sand Ruins Moons",
        )
        large = _cel(
            "All Regional Coins in 1 Large Kingdom",
            1,
            ("e", "m", "l", "n"),
            ("regionalcoins",),
            "All Regional Coins in {{X}} Large Kingdom[[s]]",
        )
        shop = _cel(
            "3 Shop Moons",
            3,
            ("e", "m"),
            ("shopping",),
            "{{X}} Shop Moon[[s]]",
        )
        e_l, k_l = esfuerzo_umbral(large)
        self.assertEqual(k_l, "regional_all_large")
        self.assertGreaterEqual(e_l, 10.0)

        hist = [
            _cel(
                "2 Sand Moe-Eye Moons",
                2,
                ("e",),
                ("sand", "subarea"),
                "{{X}} Sand Moe-Eye Moons",
            )
        ]
        d = decidir_set(
            (ruins8, large, shop),
            set_actual=3,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d.indice_optimo, 0)
        scores = {e.indice: e.score for e in d.evaluaciones}
        self.assertGreater(scores[0], scores[1])
        self.assertGreater(scores[0], scores[2])

        ruins10 = _cel(
            "10 Sand Ruins Moons",
            10,
            ("m",),
            ("sand", "moontype"),
            "{{X}} Sand Ruins Moons",
            dispon="world_peace",
        )
        d_wp = decidir_set(
            (ruins10, large, shop),
            set_actual=3,
            completados=1,
            historial=hist,
        )
        self.assertEqual(d_wp.indice_optimo, 3)

    def test_fluidez_2_sand_permite_lake_segun_goal(self) -> None:
        """≥2 Sand: Lake/Wooded no fuerza Skip; el scorer elige según la goal."""
        from Comun.decision import decidir_set, set_rompe_fluidez, idx_frontera_historial
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        hist = [
            _cel(
                "2 Sand Moe-Eye Moons",
                2,
                ("e",),
                ("sand", "subarea"),
                "{{X}} Sand Moe-Eye Moons",
            ),
            _cel("Sand Talkatoo", None, ("e",), ("sand", "talkatoo"), "Sand Talkatoo"),
        ]
        lake = _cel(
            "1 Lake Story Moon",
            1,
            ("e",),
            ("lake", "storymoons"),
            "{{X}} Lake Story Moons",
        )
        stickers = _cel("3 Stickers", 3, ("e",), ("shopping",), "{{X}} Stickers")
        souv = _cel("4 Souvenirs", 4, ("e",), ("shopping",), "{{X}} Souvenirs")
        self.assertFalse(
            set_rompe_fluidez(
                (lake, stickers, souv),
                hist,
                frontera=idx_frontera_historial(hist),
            )
        )
        d = decidir_set(
            (lake, stickers, souv),
            set_actual=3,
            completados=2,
            historial=hist,
        )
        self.assertNotEqual(d.indice_optimo, 3)
        self.assertEqual(d.indice_optimo, 0)

    def test_skip_si_set_multi_nature_stickers(self) -> None:
        """Set feo (multi + nature + stickers): Skip por RNG, no por fallo del scorer."""
        from Comun.decision import decidir_set
        from Comun.generador import Celda
        from Comun.rush_hub import meta_para_objetivo

        def _cel(
            texto: str,
            val: int | None,
            prog: tuple[str, ...],
            cats: tuple[str, ...],
            goal: str,
        ) -> Celda:
            m = meta_para_objetivo(
                goal,
                progression=prog,
                board_categories=cats,
                texto=texto,
                valor_range=val,
            )
            return Celda(
                0,
                texto,
                val,
                prog,
                cats,
                kingdom=m.kingdom,
                disponibilidad=m.disponibilidad,
                rush=m.rush,
                goal_template=goal,
            )

        multi = _cel(
            "1 Sand Multi-Moon",
            1,
            ("e",),
            ("sand", "storymoons"),
            "{{X}} Sand Multi-Moon[[s]]",
        )
        nature = _cel(
            "5 Nature Moons",
            5,
            ("e", "m"),
            ("moontype",),
            "{{X}} Nature Moons",
        )
        stickers = _cel(
            "3 Stickers",
            3,
            ("e",),
            ("shopping",),
            "{{X}} Stickers",
        )
        d = decidir_set(
            (multi, nature, stickers),
            set_actual=4,
            completados=2,
            historial=[
                _cel(
                    "Sand Talkatoo",
                    None,
                    ("e",),
                    ("sand", "talkatoo"),
                    "Sand Talkatoo",
                )
            ],
        )
        self.assertEqual(d.indice_optimo, 3)
        self.assertEqual(d.indices_optimos, (3,))
        self.assertTrue(d.motivo_skip)


class TestAtajosFoco(unittest.TestCase):
    def test_campo_texto_activo_por_atributo(self) -> None:
        class _Campo:
            def __init__(self) -> None:
                self.activo = False

            def desactivar(self) -> None:
                self.activo = False

        class _Pantalla:
            def __init__(self) -> None:
                self.campo_nombre = _Campo()

        p = _Pantalla()
        self.assertFalse(campo_texto_activo(p))
        p.campo_nombre.activo = True
        self.assertTrue(campo_texto_activo(p))
        desactivar_campos_texto(p)
        self.assertFalse(campo_texto_activo(p))


if __name__ == "__main__":
    unittest.main()
