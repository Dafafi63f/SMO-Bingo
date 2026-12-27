"""Generación de tablero Rush (90 celdas) a partir del Combined.

Modelo:
  1. Elegir **90 goals** (45 fijas = 0–1 umbral + 45 variables = 2+ umbrales).
  2. Expandir a **pool de individuales** (casi siempre >90 por multi-range).
  3. Colocar **90 celdas** fijas (sets 1–30, receta eee→nnn) desde el pool.
     Misma goal (otro umbral) no se repite dentro de un set A/B/C.
  4. Exigir ≥20 individuales por letra e/m/l/n (≥ demanda del plan).

Partida:
  - Sets 1–30: fijos por seed (``set_fresco``); step 1 = eee … step 30 = nnn.
  - Sets 31–50: sorteo **full random** del pool − completados (sin receta
    e/m/l/n ni otras restricciones de letra). Misma seed + mismas decisiones
    → mismos 50 sets.

Sin relajaciones: si no cierra → ``GeneracionInvalida`` (retry de seed).
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass, field

from Comun.goals import Objetivo, SetCombined
from Comun.rush_hub import (
    STORY_ORDER,
    indice_individuales,
    indice_reino_slug,
    meta_para_objetivo,
)
from Comun.zonas import plan_letras_tablero

from propia_cache import registrar_modulo

registrar_modulo(__file__)

TOTAL_GOALS = 90
SETS_FRESCOS = 30
SETS_RECIRCULO = 20
TOTAL_SETS = SETS_FRESCOS + SETS_RECIRCULO  # 50
MAX_INTENTOS_SEED = 64
CUOTA_FIJAS = 45
CUOTA_VARIABLES = 45
MIN_INDIVIDUALES_LETRA = 20

# Mid temprano (sets 1–9): Lake/Wooded OK; Lost/Cloud aún no (mismo ``m``).
# Solo simulador local: lockout.live no tiene techo por set; allí Cloud baja
# por ``WEIGHT_OVERRIDES`` en apply_progression_accessibility.
_SET_LOST_DESDE = 9  # set índice 9 = step 10
_IDX_LOST = STORY_ORDER.index("lost")
# mid_story / world_peace: no en eee ni eem (sets 1–6). Aún demasiado Early
# (p. ej. Wooded Warp-Painting mid junto a Sub-Area Regionals / Bullet Bill e).
_SET_DISP_TARDE_DESDE = 6  # set índice 6 = step 7 = primer bloque emm
_DISP_TARDE = frozenset({"mid_story", "world_peace"})


def _es_goal_fija(obj: Objetivo) -> bool:
    """Fija = sin ``range`` o un solo umbral (como ``n_fixed_goals`` del hub)."""
    return not obj.range or len(obj.range) <= 1


def _es_goal_variable(obj: Objetivo) -> bool:
    """Variable = 2+ umbrales en ``range`` (``n_normal_goals`` del hub)."""
    return bool(obj.range) and len(obj.range) > 1


class GeneracionInvalida(RuntimeError):
    """La seed no admite un tablero completo bajo las reglas duras."""


@dataclass(frozen=True)
class Celda:
    """Goal concreta colocada en el tablero (texto ya resuelto)."""

    objetivo_id: int
    texto: str
    valor_range: int | None
    progression: tuple[str, ...]
    board_categories: tuple[str, ...]
    tag: str | None = None
    tooltip: str | None = None
    goal_template: str = ""
    kingdom: str = ""
    disponibilidad: str = ""
    rush: int | None = None
    # Solape completo del umbral; en mapa MAYÚS = elegida, minúscula = descartada.
    progression_elegibles: tuple[str, ...] = ()


@dataclass
class TableroRush:
    """90 celdas fijas (sets 1–30) + pool completo de individuales (recirculo)."""

    celdas: list[Celda]  # len == 90 (subset del pool, orden fresco)
    pool: list[Celda]  # todas las individuales del mazo (≥90)
    seed: int
    avisos: list[str] = field(default_factory=list)

    def set_fresco(self, indice_set: int) -> tuple[Celda, Celda, Celda]:
        """Sets 0..29 → tres celdas consecutivas del tablero base."""
        if not 0 <= indice_set < SETS_FRESCOS:
            raise IndexError(indice_set)
        i = indice_set * 3
        return self.celdas[i], self.celdas[i + 1], self.celdas[i + 2]


@dataclass(frozen=True)
class _Individual:
    """Umbral concreto de una goal del mazo de 90."""

    obj: Objetivo
    valor: int | None
    letras: frozenset[str]


def _celda_de_objetivo(
    o: Objetivo,
    valor: int | None,
    *,
    letra_set: str | None = None,
) -> Celda:
    """Construye la celda.

    ``letra_set``: letra del slot del set (eee / eml / …). Si el umbral es
    multi-zona (solape real), aquí se **ancla** a esa letra — no random.
    Sin ``letra_set`` (pool fuera del fresco): se conservan todas las elegibles.
    """
    elegibles = _letras_umbral(o, valor)
    progression: tuple[str, ...]
    if letra_set and letra_set in elegibles:
        progression = (letra_set,)
    elif elegibles:
        _ord = {"e": 0, "m": 1, "l": 2, "n": 3}
        progression = tuple(sorted(elegibles, key=lambda z: _ord.get(z, 9)))
    else:
        progression = o.progression
    _ord = {"e": 0, "m": 1, "l": 2, "n": 3}
    pool_letras = (
        tuple(sorted(elegibles, key=lambda z: _ord.get(z, 9))) if elegibles else ()
    )
    meta = meta_para_objetivo(
        o.goal,
        progression=progression,
        board_categories=o.board_categories,
        tag=o.tag,
        texto=o.texto_con(valor),
        valor_range=valor,
    )
    return Celda(
        objetivo_id=o.id,
        texto=o.texto_con(valor),
        valor_range=valor,
        progression=progression,
        board_categories=o.board_categories,
        tag=o.tag,
        tooltip=o.tooltip,
        goal_template=o.goal,
        kingdom=meta.kingdom,
        disponibilidad=meta.disponibilidad,
        rush=meta.rush,
        progression_elegibles=pool_letras,
    )


def _letras_por_solape(
    prog: tuple[str, ...], n_rango: int, idx: int
) -> frozenset[str]:
    """Solape Lockout progressive_ranges: umbral idx puede tocar varias zonas."""
    n_p = len(prog)
    if n_p <= 0 or n_rango <= 0:
        return frozenset()
    if n_p == 1:
        return frozenset({prog[0]})
    owners: list[str] = []
    for e, zone in enumerate(prog):
        t, a = e / n_p, (e + 1) / n_p
        o, s = idx / n_rango, (idx + 1) / n_rango
        if o < a and s > t:
            owners.append(zone)
    return frozenset(owners) if owners else frozenset({prog[min(n_p - 1, idx)]})


def _letras_umbral(obj: Objetivo, valor: int | None) -> frozenset[str]:
    """Letras e/m/l/n válidas para el umbral (todas las del solape, no solo la 1ª)."""
    if valor is not None:
        ind = indice_individuales().get(obj.texto_con(valor))
        if ind:
            zonas = ind.get("zonas") or ()
            if isinstance(zonas, (list, tuple)) and zonas:
                return frozenset(str(z) for z in zonas if z)
    prog = tuple(obj.progression or ())
    if not prog:
        return frozenset()
    if valor is None or not obj.range:
        return frozenset(prog)
    try:
        idx = list(obj.range).index(valor)
    except ValueError:
        return frozenset(prog)
    if obj.progressive_ranges and len(prog) > 1:
        return _letras_por_solape(prog, len(obj.range), idx)
    return frozenset({prog[min(len(prog) - 1, idx)]})


def _letras_de_objetivo(obj: Objetivo) -> frozenset[str]:
    letras: set[str] = set()
    if obj.range:
        for valor in obj.range:
            letras |= set(_letras_umbral(obj, valor))
    else:
        letras |= set(_letras_umbral(obj, None))
    return frozenset(letras)


def _expandir_individuales(goals: list[Objetivo]) -> list[_Individual]:
    """Individuales del mazo: un ítem por umbral (fija = uno con todas sus letras)."""
    out: list[_Individual] = []
    vistos: set[int] = set()
    for obj in goals:
        if obj.id in vistos:
            continue
        vistos.add(obj.id)
        if obj.range:
            for valor in obj.range:
                letras = _letras_umbral(obj, valor)
                if not letras:
                    raise GeneracionInvalida(
                        f"Umbral sin progression: {obj.goal!r}={valor}"
                    )
                out.append(_Individual(obj, valor, letras))
        else:
            letras = _letras_umbral(obj, None)
            if not letras:
                raise GeneracionInvalida(
                    f"Goal fija sin progression: {obj.goal!r}"
                )
            out.append(_Individual(obj, None, letras))
    return out


def _weighted_sample(
    objetivos: list[Objetivo], k: int, rng: random.Random
) -> list[Objetivo]:
    """Sample sin reemplazo sesgado por ``weighting`` (no excluye del pool)."""
    if k <= 0 or not objetivos:
        return []
    bag = list(objetivos)
    out: list[Objetivo] = []
    for _ in range(min(k, len(bag))):
        weights = [max(1, min(100, o.weighting)) for o in bag]
        pick = rng.choices(bag, weights=weights, k=1)[0]
        out.append(pick)
        bag.remove(pick)
    return out


def _demanda_letras(tamano: int) -> dict[str, int]:
    """Conteo de letras del plan eee→nnn (sin barajar; mismos totales)."""
    from Comun.zonas import SETS_FRESCOS, receta_mezcla

    n_sets = tamano // 3
    dem = {L: 0 for L in "emln"}
    for s in range(min(n_sets, SETS_FRESCOS)):
        for L in receta_mezcla(s):
            dem[L] += 1
    return dem


def _conteo_individuales_por_letra(mazo: list[Objetivo]) -> dict[str, int]:
    """Cuántas individuales del mazo pueden servir cada letra."""
    c = {L: 0 for L in "emln"}
    for ind in _expandir_individuales(mazo):
        for L in ind.letras:
            c[L] += 1
    return c


def _seleccionar_mazos(
    vivos: list[Objetivo], tamano: int, rng: random.Random
) -> list[Objetivo]:
    """90 **goals**: 45 fijas + 45 con range; el pool expandido debe tener
    ≥20 umbrales por letra (y ≥ demanda del plan eee→nnn).

    Weighting solo sesga dentro de cada cubo. Swaps misma clase si falta
    cobertura. Luego se eligen 90 celdas de ese pool (>90).
    """
    if tamano != CUOTA_FIJAS + CUOTA_VARIABLES:
        raise GeneracionInvalida(
            f"tamano={tamano} != {CUOTA_FIJAS}+{CUOTA_VARIABLES}"
        )
    demanda = _demanda_letras(tamano)
    min_letra = {
        L: max(MIN_INDIVIDUALES_LETRA, demanda[L]) for L in "emln"
    }

    fijas = [o for o in vivos if _es_goal_fija(o) and _letras_de_objetivo(o)]
    variables = [
        o for o in vivos if _es_goal_variable(o) and _letras_de_objetivo(o)
    ]
    if len(fijas) < CUOTA_FIJAS:
        raise GeneracionInvalida(
            f"Solo {len(fijas)} fijas (hacen falta {CUOTA_FIJAS})."
        )
    if len(variables) < CUOTA_VARIABLES:
        raise GeneracionInvalida(
            f"Solo {len(variables)} variables (hacen falta {CUOTA_VARIABLES})."
        )

    mazo_f = _weighted_sample(fijas, CUOTA_FIJAS, rng)
    mazo_v = _weighted_sample(variables, CUOTA_VARIABLES, rng)
    mazo = mazo_f + mazo_v
    ids = {o.id for o in mazo}

    def _swap_ayuda(L: str) -> bool:
        """Sustituye una goal del mazo por otra fuera que aporte ``L``."""
        nonlocal mazo, ids
        fuera_f = [
            o for o in fijas if o.id not in ids and L in _letras_de_objetivo(o)
        ]
        fuera_v = [
            o
            for o in variables
            if o.id not in ids and L in _letras_de_objetivo(o)
        ]
        for es_var, fuera in ((False, fuera_f), (True, fuera_v)):
            if not fuera:
                continue
            entrante = rng.choice(fuera)
            salibles = [o for o in mazo if _es_goal_variable(o) == es_var]
            if not salibles:
                continue
            sin_L = [o for o in salibles if L not in _letras_de_objetivo(o)]
            pool_sal = sin_L or salibles
            saliente = rng.choice(pool_sal)
            mazo = [entrante if o.id == saliente.id else o for o in mazo]
            ids.discard(saliente.id)
            ids.add(entrante.id)
            return True
        return False

    for _ in range(tamano * 4):
        counts = _conteo_individuales_por_letra(mazo)
        deficit = [L for L in "emln" if counts[L] < min_letra[L]]
        if not deficit:
            break
        L = rng.choice(deficit)
        if not _swap_ayuda(L):
            raise GeneracionInvalida(
                f"No se pudo cubrir individuales {L} "
                f"({counts[L]} < {min_letra[L]})."
            )
    else:
        counts = _conteo_individuales_por_letra(mazo)
        for L, need in min_letra.items():
            if counts[L] < need:
                raise GeneracionInvalida(
                    f"Mazo sin individuales {L}: {counts[L]} < {need}."
                )

    n_f = sum(1 for o in mazo if _es_goal_fija(o))
    n_v = sum(1 for o in mazo if _es_goal_variable(o))
    if n_f != CUOTA_FIJAS or n_v != CUOTA_VARIABLES:
        raise GeneracionInvalida(
            f"Balance fija/var roto: {n_f}/{n_v} (esperado "
            f"{CUOTA_FIJAS}/{CUOTA_VARIABLES})."
        )
    rng.shuffle(mazo)
    return mazo


def _puede_umbrales_ascendentes(
    obj: Objetivo,
    valor: int | None,
    pos: int,
    colocadas: list[tuple[int, int | None]],
) -> bool:
    """Varias copias de la misma goal: umbrales en orden ascendente por set.

    Evita el gratis 5→3 (p. ej. Jaxi stands): completar el mayor ya cubre el menor.
    Aplica aunque no haya ``progressive_ranges`` (p. ej. solo progression ``e``).
    """
    if not obj.range or valor is None or not colocadas:
        return True
    for pos_prev, val_prev in colocadas:
        if val_prev is None:
            continue
        if val_prev == valor:
            return False
        if pos_prev < pos and val_prev > valor:
            return False
        if pos_prev > pos and val_prev < valor:
            return False
    return True


def _ids_en_set(celdas: list[Celda | None], pos: int) -> set[int]:
    """objetivo_id ya colocados en el mismo set de 3 (A/B/C)."""
    inicio = (pos // 3) * 3
    ids: set[int] = set()
    for i in range(inicio, pos):
        c = celdas[i]
        if c is not None:
            ids.add(c.objetivo_id)
    return ids


def _techo_reino_set(indice_set: int) -> int | None:
    """Tope de reino en Mid temprano; None = sin tope (manda la letra)."""
    if indice_set < _SET_LOST_DESDE:
        return _IDX_LOST - 1  # wooded
    return None


def _idx_reino_individual(ind: _Individual) -> int | None:
    """Índice de reino del umbral; None = blank (siempre permitido)."""
    texto = ind.obj.texto_con(ind.valor)
    meta = meta_para_objetivo(
        ind.obj.goal,
        progression=ind.obj.progression,
        board_categories=ind.obj.board_categories,
        tag=ind.obj.tag,
        texto=texto,
        valor_range=ind.valor,
    )
    if not meta.kingdom:
        return None
    return indice_reino_slug(meta.kingdom)


def _reino_cabe_en_pos(ind: _Individual, pos: int) -> bool:
    techo = _techo_reino_set(pos // 3)
    if techo is None:
        return True
    idx = _idx_reino_individual(ind)
    if idx is None:
        return True
    return idx <= techo


def _disp_cabe_en_pos(ind: _Individual, pos: int) -> bool:
    """mid_story/world_peace solo desde bloque emm (no eee/eem)."""
    texto = ind.obj.texto_con(ind.valor)
    meta = meta_para_objetivo(
        ind.obj.goal,
        progression=ind.obj.progression,
        board_categories=ind.obj.board_categories,
        tag=ind.obj.tag,
        texto=texto,
        valor_range=ind.valor,
    )
    disp = (meta.disponibilidad or "").strip().lower()
    if disp not in _DISP_TARDE:
        return True
    return (pos // 3) >= _SET_DISP_TARDE_DESDE


def _prog_cabe_en_pos(ind: _Individual, pos: int, letra: str) -> bool:
    """Sets monoletra (eee/nnn): solo umbrales de esa letra pura (sin E/m).

    Desde eem (step 4) se permiten solapes reales multi-zona anclados al slot
    (p. ej. Goomba m/l); no lockout distinto de progression.
    """
    from Comun.zonas import es_receta_monoletra

    if not es_receta_monoletra(pos // 3):
        return True
    return ind.letras == frozenset({letra})


def _colocar_tablero(
    mazo: list[Objetivo],
    individuales: list[_Individual],
    *,
    tamano: int,
    rng: random.Random,
) -> list[Celda]:
    """Elige 90 celdas del pool de individuales (>90) según letra del set."""
    del mazo
    letras_pos = plan_letras_tablero(rng, sets_frescos=tamano // 3)
    if len(letras_pos) < tamano:
        raise GeneracionInvalida("Plan de letras incompleto.")

    limite: dict[int, int] = {}
    for ind in individuales:
        limite[ind.obj.id] = ind.obj.individual_limit

    usados_id: dict[int, int] = defaultdict(int)
    usados_valor: dict[int, set[int | None]] = defaultdict(set)
    tags_usados: set[str] = set()
    colocadas_por_id: dict[int, list[tuple[int, int | None]]] = defaultdict(list)
    celdas: list[Celda | None] = [None] * tamano
    pool = list(individuales)

    for pos in range(tamano):
        letra = letras_pos[pos]
        ids_set = _ids_en_set(celdas, pos)
        cands = [
            ind
            for ind in pool
            if letra in ind.letras
            and usados_id[ind.obj.id] < limite[ind.obj.id]
            and ind.valor not in usados_valor[ind.obj.id]
            and ind.obj.id not in ids_set
            and not (ind.obj.tag and ind.obj.tag in tags_usados)
            and _puede_umbrales_ascendentes(
                ind.obj, ind.valor, pos, colocadas_por_id[ind.obj.id]
            )
            and _reino_cabe_en_pos(ind, pos)
            and _disp_cabe_en_pos(ind, pos)
            and _prog_cabe_en_pos(ind, pos, letra)
        ]
        if not cands:
            raise GeneracionInvalida(
                f"Sin individual para pos={pos} letra={letra} "
                f"(pool restante={len(pool)})."
            )
        ind = rng.choice(cands)
        o = ind.obj
        usados_id[o.id] += 1
        usados_valor[o.id].add(ind.valor)
        colocadas_por_id[o.id].append((pos, ind.valor))
        if o.tag:
            tags_usados.add(o.tag)
        celdas[pos] = _celda_de_objetivo(o, ind.valor, letra_set=letra)
        pool = [
            x
            for x in pool
            if not (x.obj.id == ind.obj.id and x.valor == ind.valor)
        ]

    finales = [c for c in celdas if c is not None]
    if len(finales) != tamano:
        raise GeneracionInvalida("Tablero incompleto tras colocación.")
    return finales


def _assert_sin_duplicados_en_set(celdas: list[Celda]) -> None:
    """Un set (A/B/C) no puede repetir la misma goal con otro umbral."""
    for s in range(0, len(celdas), 3):
        trio = celdas[s : s + 3]
        if len(trio) < 3:
            continue
        ids = [c.objetivo_id for c in trio]
        if len(ids) != len(set(ids)):
            textos = [c.texto for c in trio]
            raise GeneracionInvalida(
                f"misma goal repetida en set {s // 3 + 1}: {textos}"
            )


def _assert_umbrales_ascendentes(celdas: list[Celda], mazo: list[Objetivo]) -> None:
    """Misma goal en varios sets → umbrales no decrecientes (anti-gratis)."""
    by_obj = {o.id: o for o in mazo}
    por_id: dict[int, list[tuple[int, int | None]]] = defaultdict(list)
    for i, c in enumerate(celdas):
        por_id[c.objetivo_id].append((i, c.valor_range))
    for oid, pares in por_id.items():
        o = by_obj[oid]
        if not o.range or len(pares) < 2:
            continue
        vals = [v for _, v in sorted(pares)]
        if any(v is None for v in vals):
            continue
        if vals != sorted(vals):  # type: ignore[type-var]
            raise GeneracionInvalida(
                f"umbrales fuera de orden (gratis): {o.goal} → {vals}"
            )
        if len(vals) != len(set(vals)):
            raise GeneracionInvalida(f"range repetido: {o.goal}")


def _generar_tablero_una(
    combined: SetCombined,
    seed: int,
    tamano: int,
) -> TableroRush:
    rng = random.Random(seed)
    vivos = [o for o in combined.objectives if not o.disabled and o.goal]
    if len(vivos) < tamano:
        raise GeneracionInvalida(
            f"Combined tiene {len(vivos)} goals (< {tamano})."
        )

    mazo = _seleccionar_mazos(vivos, tamano, rng)
    individuales = _expandir_individuales(mazo)
    if len(individuales) < tamano:
        raise GeneracionInvalida(
            f"Pool de individuales corto: {len(individuales)} < {tamano}."
        )

    celdas = _colocar_tablero(mazo, individuales, tamano=tamano, rng=rng)
    _assert_umbrales_ascendentes(celdas, mazo)
    _assert_sin_duplicados_en_set(celdas)
    # Pool completo: mismas Celda que el fresco cuando coinciden (id+valor).
    pool_por_clave: dict[tuple[int, int | None], Celda] = {
        (c.objetivo_id, c.valor_range): c for c in celdas
    }
    pool: list[Celda] = []
    for ind in individuales:
        clave = (ind.obj.id, ind.valor)
        if clave in pool_por_clave:
            pool.append(pool_por_clave[clave])
        else:
            pool.append(_celda_de_objetivo(ind.obj, ind.valor))
    return TableroRush(
        celdas=celdas,
        pool=pool,
        seed=seed,
        avisos=[
            f"mazo={len(mazo)} goals; pool={len(pool)} individuales"
        ],
    )


def generar_tablero(
    combined: SetCombined,
    seed: int | None = None,
    tamano: int = TOTAL_GOALS,
    *,
    max_intentos: int = MAX_INTENTOS_SEED,
) -> TableroRush:
    """Genera 90 celdas fijas (mazo → individuales → colocación dura).

    - ``seed`` fija: un intento; si falla → ``GeneracionInvalida``.
    - ``seed is None``: reintenta random.
    """
    if seed is not None:
        return _generar_tablero_una(combined, int(seed), tamano)
    return generar_tablero_valido(
        combined, seed=None, tamano=tamano, max_intentos=max_intentos
    )


def generar_tablero_valido(
    combined: SetCombined,
    seed: int | None = None,
    tamano: int = TOTAL_GOALS,
    *,
    max_intentos: int = MAX_INTENTOS_SEED,
) -> TableroRush:
    """Prueba ``seed`` (si hay) y luego random hasta un tablero válido."""
    rng = random.Random()
    probados: set[int] = set()
    cola: list[int] = []
    if seed is not None:
        cola.append(int(seed))
    for _ in range(max_intentos):
        if cola:
            s = cola.pop(0)
        else:
            s = rng.randint(0, 2**31 - 1)
            while s in probados:
                s = rng.randint(0, 2**31 - 1)
        if s in probados:
            continue
        probados.add(s)
        try:
            return _generar_tablero_una(combined, s, tamano)
        except GeneracionInvalida:
            continue
    raise GeneracionInvalida(
        f"Ninguna seed válida en {max_intentos} intentos."
    )
