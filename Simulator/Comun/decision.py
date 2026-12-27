"""
Algoritmo de decisión Rush v2: ¿cuál de las 3 goals harías primero?

Usa metadatos hub ``kingdom`` / ``disponibilidad`` / ``rush`` (Z·K·D·B·T)
cuando la celda los trae; si no, sintetiza desde Combined.

Ideal (imposible): ~2–3 goals por reino en orden de historia, desde Sand.
Tras 1 sola en Sand, Cap/Cascade *sencillo* sí se coge (abandonas Sand).
La **posición actual** = reino de la última goal (dónde estás ahora); la
**frontera** = reino más avanzado tocado (progreso de run). Continuidad K
mira la posición: Sand→Cascade→… si vuelves a Cascade, seguir ahí ≫
regresar a Sand. La frontera sigue valiendo para globals / fluidez / Skip.
La **historia** (multi/story/boss) es lenta en casi todos los reinos; excepción
Cap/Cloud/Lost/Mushroom/Ruined/Moon (poca o ninguna). En reinos de mapa abierto
con historia (Cascade/Sand/Metro tras 1ª multi/…), secundaria/base ≫ WP/mid_story;
Wooded/Luncheon: varias zonas grandes abiertas pero desbloqueadas con la historia;
Bowser: tramos por spark pylon (tampoco forzar secundaria ≫ WP).
Tras llenar el cupo (~3), preferir el siguiente reino a seguir farmeando el
mismo; no atascarse ni saltar varios reinos de golpe (eso fuerza Skips).
Umbral multi-reino: menos reinos gana (2 T-Rex Cascade > 3 Moon Shards Cap+Sand;
3 Moon Shards > 4 T-Rex Cascade+Wooded).
Skip (D): set feo del RNG — 3 lentas (p. ej. 3 Captain Toad / 6 Cap
Sub-Area / 30 Sand), la *mejor* es un grind absurdo, o te empuja a
Lake/global sin dejar continuar el reino ni un freebie Cap/Cascade.
Raro en seeds buenas.
"""

from __future__ import annotations

from dataclasses import dataclass

from Comun.generador import TOTAL_SETS, Celda
from Comun.rush_hub import (
    BOARD_FAMILY_NONE,
    ORDEN_REINOS,
    RUSH_K_BLANK,
    RUSH_K_MULTI,
    STORY_ORDER,
    componentes_celda,
    indice_reino_slug,
    n_reinos_para_umbral,
    reinos_de_cats,
    reinos_para_umbral,
    sintetizar_rush,
)
from Comun.zonas import progreso_posicion, zona_cubre

from propia_cache import registrar_modulo

registrar_modulo(__file__)

# --- Pesos (v2) ---------------------------------------------------------------

PESO_ZONA = 3.5          # Z vs momento de la run + progression
PESO_DISP = 2.2          # D (base / mid_story / world_peace / revisit)
PESO_REINO = 2.8         # K / continuidad / orden historia
PESO_FAMILIA = 0.6       # B continuidad de familia de tablero
PESO_RUSH_BAND = 1.4     # rush relativo al “esperado” por progreso
PESO_UMBRAL = 0.7        # esfuerzo escalado por tipo (moon/regional/coin/…)
PESO_TAG = 0.25
PESO_SEED = 1.15  # semillas/NTT: casi nunca compensan (timer + routing)
PESO_ARTISTIC = 1.0  # hint art / paintings: lentas (menos que seeds)
PESO_PROX = 0.55  # distancia intra-reino (ciudad/hub vs periferia)
# Historia/multi en reinos de mapa abierto: secundaria (base) siempre más rápida.
PESO_HISTORIA_ABIERTA = 4.5
PESO_SAND_HISTORIA = PESO_HISTORIA_ABIERTA  # alias compat
# Umbral multi-reino: 1 reino ≫ 2+ (2 T-Rex Cascade > 3 Moon Shards Cap+Sand).
# Suave: no empujar globals early a Skip (3 Shop ≈ 3 Talkatoo).
PESO_MULTI_REINO = 1.05
# Misma reino: 1 zona (Oasis) ≫ varias (Jaxi mapa+subárea).
PESO_ZONAS_INTRA = 1.35

UMBRAL_SKIP = 0.0
# Densidad ideal por reino (bingo “perfecto”): 2–3, luego avanzar.
GOALS_POR_REINO_MIN = 2
GOALS_POR_REINO_IDEAL = 3
# Tras esto, seguir en el mismo reino se penaliza fuerte.
GOALS_POR_REINO_SATURADO = 4

# Índices de reino para ventanas de semilla (cloud = lost en catálogo).
_IDX_CASCADE = STORY_ORDER.index("cascade")
_IDX_SAND = STORY_ORDER.index("sand")
_IDX_LAKE = STORY_ORDER.index("lake")
_IDX_WOODED = STORY_ORDER.index("wooded")
_IDX_LOST = STORY_ORDER.index("lost")

# Bingo: small vs large (All Regional Coins in N Small/Large Kingdom).
REINOS_PEQUENOS = frozenset(
    {"cap", "cascade", "lake", "cloud", "lost", "ruined", "mushroom"}
)
REINOS_GRANDES = frozenset(
    {"sand", "wooded", "metro", "snow", "seaside", "luncheon", "bowser"}
)

# Distancia 0 (hub/ciudad) … 1 (lejos) dentro del mismo reino.
_ZONE_DIST: dict[str, float] = {
    "tostarena": 0.05,
    "plaza": 0.08,
    "town": 0.08,
    "oasis": 0.30,
    "inverted_pyramid": 0.45,
    "ruins": 0.55,
    "jaxi_ruins": 0.60,
    "northwest": 0.72,  # Sand: Tostarena Northwest Reaches (Koopa Trace)
    "ice_cave": 0.70,
    "southwest": 0.90,
    "sand_southwest": 0.90,
}
# Sand Tostarena regionals: ~20 base + ~9 WP (catálogo 24+5=29).
# Combined range [8, 16, 24]: 8/16 → e (cabe en base); 24 → m (mete WP).
_TOSTARENA_REGIONALS_BASE = 20
# Pistas por enunciado cuando board_categories no trae zona.
_GOAL_DIST_HINTS: tuple[tuple[str, float], ...] = (
    ("slots moon", 0.10),  # Sand: máquina en Tostarena (minijuego > compra)
    ("tostarena", 0.05),  # Sand: ciudad / cerca del inicio
    ("oasis", 0.30),  # Sand: una zona del mapa
    ("lever", 0.32),  # Palancas: tirones de camino, no farm
    ("ruins regional", 0.58),  # Sand Ruins púrpuras: más lejos que la ciudad
    ("jaxi regional", 0.72),  # Sand: mapa + subárea (varias zonas)
    ("ice regional", 0.70),  # Sand: Ice Caves (subárea lejos del hub)
    ("koopa trace-walking", 0.72),  # Sand: northwest (misma goal / minijuego)
    ("sheep", 0.90),  # Sand: pasadas las ruinas / southwest
    ("outfit door", 0.05),  # puerta cerca del hub (Tostarena / ciudad)
)

PENAL_REINO_ATRAS = 1.35
PENAL_REINO_ATRAS_SUAVE = 0.55  # sin historial, si el set ya ofrece un reino más avanzado
PENAL_SALTO_ADELANTE = 0.30

# Empate de cabeza (casi idénticos al mejor).
EMPATE_SCORE = 0.06
# Dilema continuar vs volver: si quedan cerca, ambas pueden ser correctas.
EMPATE_DILEMA = 0.55


@dataclass(frozen=True)
class EvaluacionGoal:
    indice: int  # 0..2
    score: float
    detalle: str


@dataclass(frozen=True)
class DecisionSet:
    """Resultado de la decisión.

    ``indices_optimos`` = cluster de cabeza (1..N goals empatadas a la mejor).
    Un empate entre el 2.º y 3.º (sin alcanzar al 1.º) no cuenta como correcto.
    Puede haber empate de 2, 3, … según el caso.
    """

    indice_optimo: int
    indices_optimos: tuple[int, ...]
    evaluaciones: tuple[EvaluacionGoal, ...]
    motivo_skip: str = ""
    # Clusters por cercanía de score (el [0] es la cabeza = índices óptimos).
    clusters: tuple[tuple[int, ...], ...] = ()


# Empate solo si casi igual al mejor del mismo cluster (no “casi” con el líder).
# (EMPATE_SCORE / EMPATE_DILEMA están arriba con las penas de reino.)


def reinos_de(celda: Celda) -> frozenset[str]:
    if celda.kingdom:
        return frozenset({celda.kingdom}) | reinos_de_cats(celda.board_categories)
    return reinos_de_cats(celda.board_categories)


def indice_reino_max(reinos: frozenset[str]) -> int | None:
    idxs: list[int] = []
    for slug in reinos:
        idx = indice_reino_slug(slug)
        if idx is not None:
            idxs.append(idx)
    return max(idxs) if idxs else None


def _slug_reino_idx(idx: int | None) -> str | None:
    if idx is None or idx < 0 or idx >= len(ORDEN_REINOS):
        return None
    return ORDEN_REINOS[idx]


def _tamano_all_regionals(celda: Celda) -> str | None:
    """``small`` / ``large`` si es All Regional Coins in N Small/Large Kingdom."""
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    if "small kingdom" in blob:
        return "small"
    if "large kingdom" in blob:
        return "large"
    return None


def _cubre_frontera_por_tamano(celda: Celda, frontera: int | None) -> bool:
    """Solo All Regionals **Small** cuenta como seguir en Cascade/Lake/…"""
    tam = _tamano_all_regionals(celda)
    slug = _slug_reino_idx(frontera)
    if tam != "small" or not slug:
        return False
    return slug in REINOS_PEQUENOS


def _es_all_regionals_kingdom(celda: Celda) -> bool:
    return _tamano_all_regionals(celda) is not None


def _es_progression_global(celda: Celda) -> bool:
    """True si la goal puede salir en cualquier tramo (e+m+l+n).

    Totales / All Regionals Small|Large Kingdom: Combined las pone emln a
    propósito; no son continuidad de un reino concreto.
    """
    letras = {str(x) for x in (celda.progression or ()) if x}
    return {"e", "m", "l", "n"} <= letras


def progreso_run(*, set_actual: int, completados: int) -> float:
    """Momento de la run 0–1 (mezcla set y goals hechas)."""
    p_set = progreso_posicion(set_actual, TOTAL_SETS)
    p_comp = min(1.0, completados / max(1.0, TOTAL_SETS * 0.7))
    return 0.65 * p_set + 0.35 * p_comp


def zona_esperada(progreso: float) -> float:
    """Z continua 0–3 según momento de la run."""
    p = max(0.0, min(1.0, progreso))
    # Aprox. centros e/m/l/n → interpolar.
    centros = (0.20, 0.40, 0.60, 0.80)
    if p <= centros[0]:
        return 0.0
    for i in range(3):
        if p <= centros[i + 1]:
            t = (p - centros[i]) / (centros[i + 1] - centros[i])
            return float(i) + t
    return 3.0


def disp_esperada(progreso: float) -> float:
    """D continua 0–2 (base→world_peace) según progreso."""
    if progreso < 0.22:
        return 0.0
    if progreso < 0.45:
        return 0.7
    if progreso < 0.70:
        return 1.5
    return 2.0


def _comps(celda: Celda) -> tuple[int, int, int, int, int]:
    return componentes_celda(
        rush=celda.rush,
        kingdom=celda.kingdom,
        disponibilidad=celda.disponibilidad,
        progression=celda.progression,
        board_categories=celda.board_categories,
        tag=celda.tag,
    )


def _score_zona(celda: Celda, progreso: float, z: int) -> tuple[float, str]:
    letras = celda.progression
    z_esp = zona_esperada(progreso)
    dist = abs(float(z) - z_esp)
    base = 1.0 - min(1.5, dist) * 0.9
    if letras and not zona_cubre(letras, progreso):
        return -2.2, f"Z={z}/fuera({''.join(letras)})"
    if letras and zona_cubre(letras, progreso):
        base = max(base, 0.35)
    return base, f"Z={z}~{z_esp:.1f}"


# Poca o ninguna historia de reino (no penalizar multi/story como “lenta”).
REINOS_SIN_HISTORIA = frozenset(
    {"cap", "cloud", "lost", "mushroom", "ruined", "moon"}
)
# Mapa usable al llegar + historia real: secundaria/base ≫ WP/mid_story.
# Metro: tras la 1ª multiluna queda 1 zona grande abierta.
REINOS_MAPA_ABIERTO = frozenset(
    {"cascade", "sand", "lake", "seaside", "snow", "metro"}
)
# Zonas grandes abiertas, pero no todas al inicio (van con la historia):
# Wooded/Luncheon. Bowser: tramos por spark pylon. No forzar secundaria ≫ WP.
REINOS_MAPA_CON_HISTORIA = frozenset({"wooded", "luncheon", "bowser"})


def _score_disp(
    d: int,
    progreso: float,
    disponibilidad: str,
    *,
    kingdom: str = "",
) -> tuple[float, str]:
    d_esp = disp_esperada(progreso)
    label = (disponibilidad or f"d{d}").strip().lower()
    k = (kingdom or "").strip().lower()
    # Mapa abierto con historia: WP/mid_story peor que base/secundaria.
    if (
        k in REINOS_MAPA_ABIERTO
        and label in {"world_peace", "mid_story"}
        and progreso < 0.50
    ):
        return 0.68, f"D={label}_sec_abierto"
    # World peace de reinos posteriores muy pronto: castigo fuerte.
    if d >= 2 and progreso < 0.28:
        return -1.2, "D=paz_temprana"
    # Revisit muy pronto: hay que haber salido del reino (Cascade Shiny Rock).
    # Cap revisit early (frogs/checkpoints): sigue siendo el primer reino.
    if label == "revisit" and progreso < 0.28:
        if k == "cap":
            return 0.25, "D=revisit_cap"
        return -0.85, "D=revisit_temprano"
    dist = abs(float(d) - d_esp)
    score = 1.0 - min(1.4, dist) * 0.75
    return score, f"D={label}~{d_esp:.1f}"


def _boost_cascade_wp_frente_salto(
    celda: Celda,
    set_mates: tuple[Celda, ...] | list[Celda],
    progreso: float,
    *,
    frontera_hist: int | None = None,
) -> tuple[float, str]:
    """Cascade world_peace early no pierde ante saltar a Sand+ base.

    Dentro de Cascade, ``sec_abierto`` sigue: base ≫ WP (Checkpoints > Toad).
    Solo si el set ofrece un reino posterior y no hay mate Cascade más fácil.
    Si el historial ya pasó Cascade (frontera Sand+), volver atrás no es “salto”.
    """
    if progreso >= 0.28:
        return 0.0, ""
    if (celda.kingdom or "").strip().lower() != "cascade":
        return 0.0, ""
    if (celda.disponibilidad or "").strip().lower() != "world_peace":
        return 0.0, ""
    idx_c = STORY_ORDER.index("cascade")
    if frontera_hist is not None and frontera_hist > idx_c:
        return 0.0, ""
    mates = tuple(set_mates or ())
    for m in mates:
        if (m.kingdom or "").strip().lower() != "cascade":
            continue
        md = (m.disponibilidad or "").strip().lower()
        if md in {"", "base", "mid_story"}:
            return 0.0, ""
    if not any(
        (i := indice_reino_max(reinos_de(m))) is not None and i > idx_c
        for m in mates
    ):
        return 0.0, ""
    # Neutraliza sec_abierto (0.68) → ~base (1.0) frente al salto.
    return 0.32, "D=cascade_wp_vs_salto"


def idx_frontera_historial(historial: list[Celda]) -> int | None:
    """Reino más avanzado tocado (progreso de run / techo de historia)."""
    idx = None
    for prev in historial:
        i = indice_reino_max(reinos_de(prev))
        if i is None:
            continue
        idx = i if idx is None else max(idx, i)
    return idx


def idx_posicion_actual(historial: list[Celda]) -> int | None:
    """Reino de la última goal anclada: dónde estás ahora (routing)."""
    for prev in reversed(historial):
        i = indice_reino_max(reinos_de(prev))
        if i is not None:
            return i
    return None


def _umbral_exige_atras(celda: Celda, pos: int | None) -> bool:
    """True si las N piezas del umbral incluyen un reino detrás de ``pos``.

    P. ej. 3 8-Bit desde Sand: pool early = Cascade+Sand → obliga a volver.
    Desde Cascade no aplica (Sand es adelante).
    """
    if pos is None or celda.valor_range is None:
        return False
    for reino in reinos_para_umbral(celda.goal_template or "", celda.valor_range):
        i = indice_reino_slug(reino)
        if i is not None and i < pos:
            return True
    return False


def idx_frontera_set(celdas: tuple[Celda, ...] | list[Celda]) -> int | None:
    """Reino más avanzado entre las opciones mono-reino del set."""
    idx = None
    for c in celdas:
        i = indice_reino_max(reinos_de(c))
        if i is None:
            continue
        idx = i if idx is None else max(idx, i)
    return idx


def _score_reino(
    celda: Celda,
    historial: list[Celda],
    k: int,
    *,
    frontera_hist: int | None = None,
    frontera_set: int | None = None,
    progreso: float = 0.0,
) -> tuple[float, str]:
    reinos_g = reinos_de(celda)
    idx_g = indice_reino_max(reinos_g)
    fr_tam = frontera_hist if frontera_hist is not None else frontera_set
    revisit = (celda.disponibilidad or "").strip().lower() == "revisit"

    # Goals globales / multi: útiles, pero peores que anclar reino.
    # El slug de la celda manda; rush MULTI del hub no anula un reino concreto.
    if idx_g is None:
        blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
        tam = _tamano_all_regionals(celda)
        # Small Kingdom regionals: única excepción de continuidad (Cascade…).
        if tam == "small" and _cubre_frontera_por_tamano(celda, fr_tam):
            return 1.10, "K=mismo_tamano"
        # Large Kingdom / emln “todo el run”: grind global, casi nunca.
        if tam == "large" or (
            _es_progression_global(celda) and tam != "small"
        ):
            return -0.85, "K=global_emln" if tam != "large" else "K=large_regionals"
        if tam == "small" and fr_tam is not None:
            return -0.55, "K=tamano_small_otro"
        if _es_progression_global(celda):
            # Small sin frontera: sigue siendo global de run.
            return -0.55, "K=global_emln"
        # 8-Bit early: Cap/Cascade/Sand. Si el umbral exige un reino detrás
        # (3 8-Bit desde Sand → Cascade), no premiar: mejor story local.
        if "8-bit" in blob or "8bit" in blob:
            pos = idx_posicion_actual(historial)
            if _umbral_exige_atras(celda, pos):
                return -0.90, "K=8bit_atras"
            fr = fr_tam
            if fr is not None and fr <= _IDX_SAND:
                return 0.45, "K=8bit_early"
            if not historial:
                return 0.15, "K=8bit_inicio"
        if not historial:
            return -0.25, "K=global_inicio"
        # Ya hay frontera: diluyen el foco de la run.
        return -0.40, "K=global"

    # Continuidad reciente.
    cont = 0.0
    for i, prev in enumerate(reversed(historial[-5:])):
        if reinos_g & reinos_de(prev):
            cont += 1.0 / (i + 1)

    # 2 Cascade CP: toda run normal los pisa → gratis siempre (≠ 3/4 CP).
    if _es_cascade_cp_garantizado(celda):
        return 1.35 + min(0.25, cont), "K=cascade_cp_gratis"

    idx_max_hist = frontera_hist
    if idx_max_hist is None:
        # Revisit (Cascade Shop / Cap frogs): no está en la primera visita.
        # Cap sin historial: sigue siendo early#0 (natural al abrir la run).
        if revisit and progreso < 0.35:
            if idx_g == 0 and not historial:
                denom = max(1, len(STORY_ORDER) - 1)
                early = 1.35 - (idx_g / denom) * 1.75
                return early * 0.92, "K=early_revisit#0"
            return -0.35, "K=revisit_early"
        # Sin historial: early ranking, salvo backtrack caro si el set ya
        # ofrece un reino más avanzado (p. ej. 40 Cap coins vs Sand story).
        # Cap/Cascade *base* early no es backtrack: es el orden natural de la run.
        if frontera_set is not None and idx_g < frontera_set:
            disp = (celda.disponibilidad or "").strip().lower()
            cap_casc_base = (
                idx_g <= _IDX_CASCADE
                and disp == "base"
                and progreso < 0.28
            )
            efu, _kind = esfuerzo_umbral(celda)
            if efu >= 2.5 and not cap_casc_base:
                delta = frontera_set - idx_g
                s = -PENAL_REINO_ATRAS_SUAVE * delta + min(0.35, cont)
                return s, f"K=atras_set(-{delta})"
        denom = max(1, len(STORY_ORDER) - 1)
        early = 1.35 - (idx_g / denom) * 1.75
        return early + min(0.4, cont), f"K=early#{idx_g}"

    # Continuidad / atras / siguiente: ancla = dónde estás (última goal),
    # no el techo de historia. Sand→Cascade: seguir Cascade ≫ volver a Sand.
    pos = idx_posicion_actual(historial)
    ancla = pos if pos is not None else idx_max_hist
    delta = idx_g - ancla
    n_front = _cuenta_goals_en_reino(historial, ancla)
    if delta < 0:
        # Atravesar pintura hacia otro reino: routing, no backtrack de farmeo.
        if (
            _es_goal_artistic(celda) == "painting"
            and idx_max_hist is not None
        ):
            return 0.65 + min(0.3, cont), "K=paint_routing"
        # Volver atrás: caro, pero Cap/Cascade sencillo tras 1 Sand sí se coge.
        # Cupo: goals en la frontera de run (Sand), no solo en la posición actual.
        n_techo = _cuenta_goals_en_reino(historial, idx_max_hist)
        if _es_sencillo_cap_cascade(celda) and n_techo < GOALS_POR_REINO_MIN:
            return 0.95 + min(0.3, cont), "K=cap_cascade_sencillo"
        efu, _kind = esfuerzo_umbral(celda)
        if efu <= 1.15:
            factor = 0.22
        elif efu <= 2.2:
            factor = 0.55
        else:
            factor = 1.0
        # Casi terminado el techo (4+ Sand): no merece volver a Cascade “barato”.
        if n_techo >= GOALS_POR_REINO_SATURADO:
            factor = max(factor, 1.35)
        elif n_techo >= GOALS_POR_REINO_IDEAL:
            factor = max(factor, 0.90)
        s = -PENAL_REINO_ATRAS * (-delta) * factor + min(0.45, cont)
        return s, f"K=atras({delta})"
    if delta == 0:
        # Revisit tras goal *base* del mismo reino: hay que salir y volver
        # (Cascade Moon Rock → Shop). Si la última ya era revisit (Cap
        # Paragoomba → Cap Checkpoints), estás en el reino: continuidad.
        if revisit and progreso < 0.35 and historial:
            last = historial[-1]
            last_i = indice_reino_max(reinos_de(last))
            last_disp = (last.disponibilidad or "").strip().lower()
            if last_i == idx_g and last_disp not in {"revisit", "world_peace"}:
                return -0.25 + min(0.2, cont), "K=mismo_revisit"
        efu, kind = esfuerzo_umbral(celda)
        # Cupo ~2–3/reino: no atascarse en Sand (u otro) para siempre.
        if n_front >= GOALS_POR_REINO_SATURADO:
            base = -0.15 + min(0.15, cont)
            det = "K=mismo_saturado"
        elif n_front >= GOALS_POR_REINO_IDEAL:
            base = 0.35 + min(0.25, cont)
            det = "K=mismo_lleno"
        else:
            base = 1.15 + min(0.7, cont)
            det = "K=mismo"
        if efu >= 2.5:
            if kind in {"regional", "regional_sub", "coin"}:
                if n_front < GOALS_POR_REINO_MIN:
                    # 1ª goal del reino: farm local (35 Cap Regionals) ≫ saltar.
                    pen = (efu - 1.2) * 0.22
                    base = max(0.55, base - pen)
                else:
                    # Farm de púrpuras/monedas en el mismo reino: sí castiga fuerte.
                    base = max(-0.55, base - (efu - 1.2) * 0.55)
            else:
                # Lunas ancladas (8 Ruins): no anular continuidad vs globals emln.
                pen = min(1.15, (efu - 1.2) * 0.20)
                base = max(0.35, base - pen)
        return base, det
    if delta == 1:
        efu, kind = esfuerzo_umbral(celda)
        # Empujar al siguiente tras el mínimo; premiar tras el cupo ideal.
        if n_front >= GOALS_POR_REINO_IDEAL:
            base = 1.20 + min(0.35, cont)
        elif n_front >= GOALS_POR_REINO_MIN:
            base = 0.95 + min(0.3, cont)
        else:
            # Con <2 en el reino actual, Lake/Wooded aún no es “siguiente natural”.
            base = 0.20 + min(0.2, cont)
            # 4 Cascade CP tras 1 Cap: no son “gratis en ruta”.
            if kind == "checkpoint" and efu >= 1.5:
                base = max(-0.35, base - (efu - 1.0) * 0.45)
        if efu >= 2.5:
            base = max(-0.55, base - (efu - 1.2) * 0.45)
        return base, "K=siguiente"
    # Salto +2 (p. ej. Sand→Wooded): aceptable suave si ya llenamos el cupo.
    if delta == 2 and n_front >= GOALS_POR_REINO_IDEAL:
        efu, _kind = esfuerzo_umbral(celda)
        base = 0.45 + min(0.2, cont)
        if efu >= 2.5:
            base = max(-0.40, base - (efu - 1.2) * 0.40)
        return base, "K=salto_suave(+2)"
    # Pintura hacia un reino más adelante: salto intencional (≪ Hint Art+TP).
    if _es_goal_artistic(celda) == "painting" and delta >= 1:
        return 0.70 + min(0.25, cont), "K=paint_routing"
    return -PENAL_SALTO_ADELANTE * (delta - 1) + min(0.2, cont), f"K=salto(+{delta})"


def _score_familia(b: int, historial: list[Celda]) -> tuple[float, str]:
    if not historial:
        return 0.0, f"B={b}"
    hits = 0.0
    for i, prev in enumerate(reversed(historial[-4:])):
        _z, _k, _d, pb, _t = _comps(prev)
        if pb == b and b != BOARD_FAMILY_NONE:
            hits += 1.0 / (i + 1)
    if hits > 0:
        return min(1.0, hits), f"B=cont({b})"
    return 0.0, f"B={b}"


def _score_rush_band(rush: int, progreso: float) -> tuple[float, str]:
    """Preferir rush cerca de la banda esperada (Z dominante)."""
    z_esp = zona_esperada(progreso)
    # Banda: Z esperado * peso + K típico ~ mitad de historia * progreso.
    k_esp = min(RUSH_K_BLANK - 1, int(round(progreso * (len(STORY_ORDER) - 1))))
    d_esp = int(round(disp_esperada(progreso)))
    esperado = int(z_esp) * 10_000_000 + k_esp * 100_000 + d_esp * 10_000
    # Escala: 1 zona ≈ 1e7; tolerancia ~ media zona.
    delta = abs(rush - esperado) / 5_000_000.0
    score = 1.0 - min(2.0, delta)
    return score, f"rushΔ={delta:.2f}"


def valor_umbral_raw(celda: Celda) -> float:
    """Valor numérico del umbral: fija ≡ 1."""
    if celda.valor_range is None:
        return 1.0
    v = float(celda.valor_range)
    return 1.0 if v <= 0 else v


def _kind_umbral(celda: Celda) -> str:
    """Tipo de métrica del umbral (no comparable en bruto entre kinds)."""
    tpl = (celda.goal_template or celda.texto or "").lower()
    cats = " ".join(str(c) for c in celda.board_categories).lower()
    blob = f"{tpl} {cats}"
    # Sub-área / Jaxi / Ice Caves púrpuras: no son púrpuras de mapa abierto.
    if (
        "sub-area" in blob
        or "subarea" in blob
        or "jaxi regional" in blob
        or "ice regional" in blob
    ) and ("regional coin" in blob or "regionalcoins" in blob):
        return "regional_sub"
    # «All Regional Coins in N Small/Large Kingdom»: 1 ≠ 1 moneda púrpura.
    if "all regional coins" in blob and "kingdom" in blob:
        if "large kingdom" in blob:
            return "regional_all_large"
        if "small kingdom" in blob:
            return "regional_all_small"
    if "regional coin" in blob or "regionalcoins" in blob:
        return "regional"
    if "regular coin" in blob or (
        "coin" in blob and "moon" not in blob and "regional" not in blob
    ):
        return "coin"
    if "talkatoo" in blob:
        return "visit"
    if "checkpoint" in blob:
        return "checkpoint"
    if "jaxi" in blob and "stand" in blob:
        return "jaxi_stand"
    if "lever" in blob:
        return "lever"
    if "broodal" in blob or "boss fight" in blob:
        return "boss"
    if "sticker" in blob:
        return "sticker"
    if "multi-moon" in blob or "multi moon" in blob:
        return "multi"
    if any(
        x in blob
        for x in (
            "shop moon",
            "shopping",
            "costume",
            " purchase",
            "hats",
            "outfit door",
        )
    ):
        return "shop"
    if celda.valor_range is None:
        return "fija"
    return "moon"


# raw / escala ≈ esfuerzo comparable a “1 luna / 1 acción”.
_ESCALA_UMBRAL: dict[str, float] = {
    "fija": 1.0,
    "moon": 1.0,
    "visit": 1.0,
    # Checkpoints: se van pillando en ruta (no 1 flag = 1 luna).
    "checkpoint": 2.0,
    # Call Jaxi: effort custom (unlock ≈ 4 CP; stands extra baratos).
    "jaxi_stand": 1.0,
    # Palancas: 2 tirones ≈ 1 acción de routing (mucho más barato que 2 lunas).
    "lever": 2.0,
    "shop": 1.0,
    # Stickers: varios Crazy Cap (reinos) → más lento que shop moon local.
    "sticker": 0.65,
    # Multi / Broodal = pelea/historia.
    "multi": 0.25,
    "boss": 0.35,
    # Púrpuras abiertas: 5–10 monedas regionales ≈ una luna rápida según reino.
    "regional": 10.0,
    # All regionals en 1 reino: Small ≈ 5 lunas de grind; Large ≈ 11+ (casi nunca).
    "regional_all_small": 0.20,
    "regional_all_large": 0.09,
    # Púrpuras en subárea: ~3–4 coins ≈ 1 acción de routing (entrar + farmear).
    "regional_sub": 3.0,
    # Amarillas: farmear (p. ej. Boxer Shorts) no escala 1:1 con el número.
    "coin": 250.0,
}


def _es_ruta_historia_lenta(celda: Celda) -> bool:
    """Story / multi / boss: lenta salvo reinos sin historia real.

    Cap/Cloud/Lost/Mushroom/Ruined/Moon quedan fuera.
    """
    k = (celda.kingdom or "").strip().lower()
    if not k or k in REINOS_SIN_HISTORIA:
        return False
    cats = {str(c).strip().lower() for c in (celda.board_categories or ())}
    if "storymoons" in cats:
        return True
    kind = _kind_umbral(celda)
    if kind in ("multi", "boss"):
        return True
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    if "story moon" in blob or "multi-moon" in blob or "multi moon" in blob:
        return True
    tags = {str(celda.tag or "").strip().lower()}
    if tags & {"multi_moon", "boss", "story_moon"}:
        return True
    return False


def _es_ruta_historia_mapa_abierto(celda: Celda) -> bool:
    """Compat: alias de historia lenta."""
    return _es_ruta_historia_lenta(celda)


def _es_sand_historia(celda: Celda) -> bool:
    """Compat: Sand Multi/Story bajo la regla de historia lenta."""
    return (
        (celda.kingdom or "").strip().lower() == "sand"
        and _es_ruta_historia_lenta(celda)
    )


def esfuerzo_umbral(celda: Celda) -> tuple[float, str]:
    """Esfuerzo comparable entre goals; el número crudo depende del tipo."""
    kind = _kind_umbral(celda)
    raw = valor_umbral_raw(celda)
    if kind == "jaxi_stand":
        # Desbloquear Jaxi ≈ 4 CP (effort 2). Con Jaxi, cada stand extra es barato:
        # 3/5/7 stands ≫ 6/8 checkpoints.
        n = max(1.0, float(raw))
        return 2.0 + (n - 1.0) * 0.2, kind
    escala = _ESCALA_UMBRAL.get(kind, 1.0)
    return raw / max(1e-6, escala), kind


# Compat tests / callers antiguos.
def coste_acciones(celda: Celda) -> float:
    """Deprecated alias: preferir esfuerzo_umbral (escala por tipo)."""
    e, _kind = esfuerzo_umbral(celda)
    return e


def _es_ground_pound(celda: Celda) -> bool:
    """Ground Pound / GP: lunas rápidas de mapa (≪ Jaxi / farm genérico)."""
    tag = (celda.tag or "").strip().lower()
    if "ground_pound" in tag:
        return True
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    return "ground pound" in blob or " gp moon" in f" {blob}"


def _es_goal_semilla(celda: Celda) -> bool:
    tpl = (celda.goal_template or celda.texto or "").lower()
    tag = (celda.tag or "").lower()
    if tag in {"seed", "seeds"}:
        return True
    return any(
        x in tpl
        for x in (
            "seed moon (no time travel)",
            "seeds planted",
            "seed planted",
            "special seed moon",
        )
    )


def _tipo_semilla(celda: Celda) -> str:
    tpl = (celda.goal_template or celda.texto or "").lower()
    if "no time travel" in tpl:
        return "ntt"
    if "planted" in tpl:
        return "plant"
    if "special seed" in tpl:
        return "special"
    return "seed"


def _semilla_plantada_en_run(historial: list[Celda]) -> bool:
    """True si ya se plantó (goal seeds) o se pasó por Sand (routing típico)."""
    for prev in historial:
        if _es_goal_semilla(prev) and _tipo_semilla(prev) in {"ntt", "plant"}:
            return True
        if "sand" in reinos_de(prev):
            return True
    return False


def _ventana_sand_temprano(progreso: float, frontera: int | None) -> bool:
    """Aún en/antes de Sand: timer NTT no ha madurado (~20 min real)."""
    if progreso > 0.32:
        return False
    if frontera is not None and frontera > _IDX_SAND:
        return False
    return True


def _ventana_cosecha_semilla(progreso: float, frontera: int | None) -> bool:
    """~30 min de run, frontera lake/wooded, antes de cloud/lost/metro."""
    if frontera is None:
        return False
    if frontera < _IDX_LAKE or frontera > _IDX_WOODED:
        return False
    return 0.26 <= progreso <= 0.58


# Pinturas que sirven de salida/routing (destino base): Sand/Luncheon.
# Lake special seed (WP) pierde frente a cruzar esa pintura.
_PINTURA_SALIDA_UTIL = frozenset({"sand", "luncheon"})


def _reino_blob(celda: Celda) -> str:
    """Slug de reino desde kingdom / board_categories / texto."""
    k = (celda.kingdom or "").strip().lower()
    if k:
        return k
    cats = {str(c).strip().lower() for c in (celda.board_categories or ())}
    for slug in STORY_ORDER:
        if slug in cats:
            return slug
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    for slug in STORY_ORDER:
        if slug in blob:
            return slug
    return ""


def _es_pintura_salida_util(celda: Celda) -> bool:
    """Warp-Painting hacia Sand/Luncheon (routing útil, base)."""
    if _es_goal_artistic(celda) != "painting":
        return False
    reino = _reino_blob(celda)
    if reino in _PINTURA_SALIDA_UTIL:
        return True
    # Multi «N Warp-Painting Moons» sin reino: suele incluir sand/luncheon base.
    if not reino and (celda.disponibilidad or "").lower() == "base":
        return True
    return False


def _es_pintura_wooded_mid(celda: Celda) -> bool:
    """Wooded Warp-Painting: exige mid_story antes de cruzar."""
    if _es_goal_artistic(celda) != "painting":
        return False
    if _reino_blob(celda) != "wooded":
        return False
    disp = (celda.disponibilidad or "").lower()
    return disp in {"mid_story", "world_peace"} or "m" in {
        str(p).lower() for p in (celda.progression or ())
    }


def _es_deep_woods(celda: Celda) -> bool:
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    cats = {str(c).strip().lower() for c in (celda.board_categories or ())}
    return "deep woods" in blob or "deep_woods" in cats or "deepwoods" in cats


def _contexto_seed_special(
    celda: Celda, *, frontera: int | None
) -> str:
    """'lake' | 'wooded' | 'seaside' | '' según reino / frontera / Deep Woods."""
    k = _reino_blob(celda)
    if k in {"lake", "wooded", "seaside"}:
        return k
    if _es_deep_woods(celda):
        return "wooded"
    disp = (celda.disponibilidad or "").lower()
    # 1 Special Seed blank+base → pool fácil = Wooded Deep Woods (no Lake WP).
    if not k and disp in {"", "base"}:
        if frontera == _IDX_LAKE:
            return "lake"
        return "wooded"
    if frontera == _IDX_LAKE:
        return "lake"
    if frontera == _IDX_WOODED:
        return "wooded"
    if disp == "world_peace":
        return "lake"
    return ""


def _score_semilla(
    celda: Celda,
    progreso: float,
    historial: list[Celda],
    *,
    frontera: int | None,
    set_mates: tuple[Celda, ...] | None = None,
) -> tuple[float, str]:
    """Seeds/NTT: casi nunca compensan; el contexto por reino cambia el peso.

    Lake special (WP / Spiky Passage) ≪ pintura-salida Sand/Luncheon.
    Wooded Deep Woods special ≫ Wooded painting (mid_story).
    """
    if not _es_goal_semilla(celda):
        return 0.0, ""
    tipo = _tipo_semilla(celda)
    plantada = _semilla_plantada_en_run(historial)
    mates = set_mates or ()

    # Cosecha NTT mid-run (ya plantada, frontera lake/wooded): menos malo, sigue floja.
    if (
        tipo == "ntt"
        and plantada
        and _ventana_cosecha_semilla(progreso, frontera)
    ):
        return -1.2, "seed=cosecha_ntt"

    if tipo == "ntt":
        return -5.4, "seed=ntt_lento"

    if tipo == "plant":
        # Plantar (Sand/Metro/Seaside) sigue lento; peor si el set ofrece
        # pintura-salida útil (routing ≫ gardening).
        if any(_es_pintura_salida_util(m) for m in mates):
            return -5.2, "seed=plantar_vs_paint"
        return -4.8, "seed=plantar_lento"

    if tipo == "special":
        ctx = _contexto_seed_special(celda, frontera=frontera)
        paint_salida = any(_es_pintura_salida_util(m) for m in mates)
        paint_wooded = any(_es_pintura_wooded_mid(m) for m in mates)

        # Deep Woods / Wooded special: local base; mejor que mid_story+pintura.
        if ctx == "wooded":
            if paint_wooded:
                return -0.6, "seed=special_wooded_vs_paint"
            return -1.5, "seed=special_wooded"

        # Lake Spiky Passage (WP): desvío lento; pierde vs pintura Sand/Luncheon.
        if ctx == "lake":
            if paint_salida:
                return -5.6, "seed=lake_vs_paint"
            return -4.8, "seed=special_lake"

        return -4.2, "seed=special_lento"

    return -3.8, "seed=lento"


def _es_goal_artistic(celda: Celda) -> str:
    """'' | 'hint_art' | 'painting' — familia artistic (bingo_groups)."""
    cats = {str(c).strip().lower() for c in (celda.board_categories or ())}
    tags = {
        p
        for p in str(celda.tag or "").lower().replace(",", " ").split()
        if p
    }
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    if (
        "hint_art" in tags
        or "hint art" in blob
        or "hint-art" in blob
    ):
        return "hint_art"
    if (
        "artistic" in cats
        or "painting" in tags
        or "warp-painting" in blob
        or "warp painting" in blob
        or "painting moon" in blob
    ):
        return "painting"
    return ""


def _score_artistic(
    celda: Celda,
    *,
    set_mates: tuple[Celda, ...] | None = None,
    frontera: int | None = None,
) -> tuple[float, str]:
    """Hint Art / Warp-Painting: lentas, pero el valor depende del reino.

    En general: atravesar pintura ≫ Hint Art + TP al otro reino.
    Sand/Luncheon (salida útil) ≫ Lake special seed.
    Wooded mid_story painting ≪ Deep Woods special seed.
    """
    kind = _es_goal_artistic(celda)
    if not kind:
        return 0.0, ""

    mates = set_mates or ()
    tiene_paint = any(_es_goal_artistic(m) == "painting" for m in mates)
    tiene_hint = any(_es_goal_artistic(m) == "hint_art" for m in mates)

    # Hint Art = leer mapa + dig (+ a menudo TP). Peor que cruzar una pintura.
    if kind == "hint_art":
        if tiene_paint:
            return -4.8, "art=hint_vs_paint"
        return -3.8, "art=hint_art_lento"

    reino = _reino_blob(celda)
    seed_lake = any(
        _es_goal_semilla(m)
        and _tipo_semilla(m) in {"special", "plant"}
        and _contexto_seed_special(m, frontera=frontera) == "lake"
        for m in mates
    )
    seed_wooded = any(
        (
            _es_goal_semilla(m)
            and _tipo_semilla(m) == "special"
            and _contexto_seed_special(m, frontera=frontera) == "wooded"
        )
        or _es_deep_woods(m)
        for m in mates
    )

    # Salida útil (Sand/Luncheon base): suave; gana a seed de Lake y a Hint Art.
    if _es_pintura_salida_util(celda):
        if seed_lake:
            return -0.9, "art=paint_mejor_que_seed"
        if tiene_hint:
            return -1.0, "art=paint_mejor_que_hint"
        return -1.5, "art=paint_salida"

    # Wooded painting mid_story: cara vs Deep Woods; aún así > Hint Art+TP.
    if _es_pintura_wooded_mid(celda) or reino == "wooded":
        if seed_wooded:
            return -3.8, "art=wooded_paint_vs_local"
        if tiene_hint:
            return -2.0, "art=paint_mejor_que_hint"
        disp = (celda.disponibilidad or "").lower()
        if disp in {"mid_story", "world_peace"}:
            return -3.4, "art=wooded_paint_mid"
        return -2.8, "art=wooded_paint"

    # Cualquier otra pintura: mejor routing que Hint Art + TP.
    if tiene_hint:
        return -1.4, "art=paint_mejor_que_hint"
    if reino == "lake":
        return -2.6, "art=lake_paint"
    return -2.4, "art=painting_lento"


def distancia_intra_reino(celda: Celda) -> float:
    """0 = hub/ciudad del reino, 1 = periferia (mismo reino)."""
    cats = {str(c).strip().lower() for c in celda.board_categories}
    best: float | None = None
    for cat in cats:
        if cat in _ZONE_DIST:
            d = _ZONE_DIST[cat]
            best = d if best is None else min(best, d)
    # Tag de zona (p. ej. tostarena en Sand Shop Moon del catálogo).
    for part in str(celda.tag or "").lower().replace(",", " ").split():
        if part in _ZONE_DIST:
            d = _ZONE_DIST[part]
            best = d if best is None else min(best, d)
    if best is not None:
        return best
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    # Crazy Cap del reino: compra en ciudad (Shop local ≫ Slots minijuego).
    if (celda.kingdom or "").strip() and (
        "shop moon" in blob or "shopping" in cats
    ):
        return 0.05
    for needle, dist in _GOAL_DIST_HINTS:
        if needle in blob:
            return dist
    # Moe-Eye habitat: lejos del inicio; umbral WP (3) aún más costoso de enrutar.
    if "moe-eye" in blob or "moe eye" in blob:
        if (celda.disponibilidad or "").lower() == "world_peace":
            return 0.78
        return 0.52
    # Reino pequeño (Cap/Cascade…): regionals ≈ hub, no periferia genérica.
    k = (celda.kingdom or "").strip().lower()
    if k in REINOS_PEQUENOS and (
        "regional coin" in blob or "regionalcoins" in cats
    ):
        return 0.08
    return 0.45


def _tiene_pista_distancia(celda: Celda) -> bool:
    """True si hay zona en cats/tag o hint por enunciado (Slots, Ruins, …)."""
    cats = {str(c).strip().lower() for c in celda.board_categories}
    if cats & _ZONE_DIST.keys():
        return True
    for part in str(celda.tag or "").lower().replace(",", " ").split():
        if part in _ZONE_DIST:
            return True
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    if (celda.kingdom or "").strip() and (
        "shop moon" in blob or "shopping" in cats
    ):
        return True
    return any(needle in blob for needle, _ in _GOAL_DIST_HINTS)


def _score_proximidad(celda: Celda) -> tuple[float, str]:
    """Preferir goals cerca del hub del reino (p. ej. Slots vs Sheep en Sand)."""
    if not celda.kingdom and not reinos_de(celda) and not _tiene_pista_distancia(celda):
        return 0.0, "prox=global"
    dist = distancia_intra_reino(celda)
    return 1.0 - dist, f"prox={dist:.2f}"


def _score_zonas_intra(celda: Celda) -> tuple[float, str]:
    """Dentro del reino: una zona (Oasis) ≫ varias (Jaxi mapa+subárea)."""
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    if "jaxi regional" in blob:
        # Multi-zona, pero con Jaxi en ruta Sand no es tan malo (pool=12).
        return -0.40, "zonas=multi"
    # Ice Caves: subárea al norte; peor routing que farmear Tostarena/hub.
    if "ice regional" in blob:
        return -0.65, "zona=ice_cave"
    if "oasis" in blob:
        return 0.45, "zona=unica"
    return 0.0, ""


def _regional_hub_cabe_en_base(celda: Celda, raw: float) -> bool:
    """Regionals de ciudad: True si el umbral cabe sin WP.

    Tostarena: umbral ≤ ``_TOSTARENA_REGIONALS_BASE`` (~20). Por encima
    (24) ya mete Strange Neighborhood WP → no tratarlo como hub barato.
    """
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    cats = " ".join(str(c) for c in celda.board_categories).lower()
    if "regional" not in blob and "regionalcoins" not in cats:
        return True  # no es regional → no restringe umb_hub
    if "tostarena" in blob:
        return raw <= _TOSTARENA_REGIONALS_BASE
    k = (celda.kingdom or "").strip().lower()
    # Cap es revisit desde el principio; farmear púrpuras ahí sigue siendo hub.
    if k == "cap" and ("regional" in blob or "regionalcoins" in cats):
        return raw <= 40
    disp = (celda.disponibilidad or "").strip().lower()
    return disp not in {"world_peace", "revisit", "mid_story"}


def _score_umbral(celda: Celda, progreso: float) -> tuple[float, str]:
    """Esfuerzo por tipo de goal (moons ≠ coins ≠ regionales).

    Fija ≡ 1 acción. El valor de ``range`` solo se interpreta tras escalar
    según la métrica (p. ej. 1000 monedas ≠ 1000 lunas).
    """
    e, kind = esfuerzo_umbral(celda)
    raw = valor_umbral_raw(celda)
    fija = celda.valor_range is None
    etiqueta = "fija≡1" if fija else f"{raw:g}/{kind}"

    # Expectativa en unidades de esfuerzo (~lunas), no en el número del range.
    esperado = 1.15 + progreso * 10.0
    ratio = e / max(0.35, esperado)
    volumen = min(1.0, max(0.0, (e - 1.0) / 8.0))

    if progreso < 0.38:
        if e <= 1.15:
            # Checkpoints cortos ≈ luna corta (empate Cap frogs), no fija≡1.
            if kind == "checkpoint":
                return 0.30 - 0.05 * volumen, f"umb_ruta({etiqueta})"
            return 0.85, f"umb={etiqueta}"
        # Call Jaxi: 1 stand ≈ unlock (4 CP); 3+ siempre más rápido que CP altos.
        if kind == "jaxi_stand":
            if raw <= 1:
                return 0.30 - 0.05 * volumen, f"umb_jaxi_unlock({etiqueta})"
            return 0.45 - 0.06 * volumen, f"umb_jaxi({etiqueta})"
        # Hub denso: lunas/regionals de ciudad ≈ acción corta *si caben en base*
        # (16 Tostarena < ~20 base ≫ 24 con WP; ≫ Jaxi 1 / 8 Checkpoints).
        prox = distancia_intra_reino(celda)
        if (
            prox <= 0.12
            and e <= 4.5
            and _regional_hub_cabe_en_base(celda, raw)
        ):
            return 0.80 - 0.08 * volumen, f"umb_hub({etiqueta})"
        blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
        # Oasis (1 zona, 3 lunas base): más rápido que farmear Ruins regionals.
        if "oasis" in blob and e <= 3.5:
            return 0.40 - 0.10 * volumen, f"umb_zona({etiqueta})"
        # Ground Pound: más rápido que otras lunas del mismo umbral (Jaxi, farm…).
        if _es_ground_pound(celda) and kind == "moon":
            if e <= 2.2:
                return 0.55 - 0.08 * volumen, f"umb_gp({etiqueta})"
            if e <= 4.5:
                return 0.22 - 0.10 * volumen, f"umb_gp({etiqueta})"
        if e <= 2.2:
            # Regionals lejos (Ruins/Jaxi): no band barata de ciudad.
            if kind in {"regional", "regional_sub"} and prox > 0.45:
                return -0.05 - 0.20 * volumen, f"umb_lejos({etiqueta})"
            # Checkpoints: se pillan en ruta (mejor que farmear N lunas).
            if kind == "checkpoint":
                return 0.30 - 0.08 * volumen, f"umb_ruta({etiqueta})"
            return 0.25 - 0.15 * volumen, f"umb={etiqueta}"
        # Jaxi/subárea hasta e=4 (p. ej. 12 Jaxi): lejos, pero no umb_larga plena.
        if kind == "regional_sub" and e <= 4.0 and prox > 0.45:
            return -0.08 - 0.18 * volumen, f"umb_lejos({etiqueta})"
        return (
            -0.25 - min(0.65, (e - 2.5) * 0.12) - 0.35 * volumen,
            f"umb_larga({etiqueta})",
        )

    if 0.5 <= ratio <= 2.2:
        return 0.55 - 0.2 * volumen, f"umb~{etiqueta}"
    if ratio < 0.5:
        return 0.2 - 0.1 * (0.5 - ratio), f"umb_corta({etiqueta})"
    return (
        -0.3 - min(0.55, (ratio - 2.2) * 0.15) - 0.2 * volumen,
        f"umb_larga({etiqueta})",
    )


def evaluar_goal(
    celda: Celda,
    *,
    indice: int,
    progreso: float,
    historial: list[Celda],
    frontera_hist: int | None = None,
    frontera_set: int | None = None,
    set_mates: tuple[Celda, ...] | None = None,
) -> EvaluacionGoal:
    z, k, d, b, t = _comps(celda)
    rush = celda.rush
    if rush is None:
        rush = sintetizar_rush(
            progression=celda.progression,
            board_categories=celda.board_categories,
            disponibilidad=celda.disponibilidad or "base",
            tag=celda.tag,
            kingdom=celda.kingdom,
        )

    partes: list[str] = []
    score = 0.0

    s, det = _score_zona(celda, progreso, z)
    score += PESO_ZONA * s
    partes.append(det)

    s, det = _score_disp(
        d, progreso, celda.disponibilidad, kingdom=celda.kingdom
    )
    score += PESO_DISP * s
    partes.append(det)

    s, det = _score_reino(
        celda,
        historial,
        k,
        frontera_hist=frontera_hist,
        frontera_set=frontera_set,
        progreso=progreso,
    )
    score += PESO_REINO * s
    partes.append(det)

    s, det = _score_familia(b, historial)
    score += PESO_FAMILIA * s
    partes.append(det)

    s, det = _score_rush_band(rush, progreso)
    score += PESO_RUSH_BAND * s
    partes.append(det)

    s, det = _score_umbral(celda, progreso)
    score += PESO_UMBRAL * s
    partes.append(det)

    if _es_ruta_historia_lenta(celda):
        # Cierre local corto (2 Story en Sand tras 4 picks): no castigar tanto.
        efu_hist, _ = esfuerzo_umbral(celda)
        pos_hist = idx_posicion_actual(historial)
        idx_hist = indice_reino_max(reinos_de(celda))
        n_cierre = (
            _cuenta_goals_en_reino(historial, pos_hist)
            if pos_hist is not None
            else 0
        )
        if (
            efu_hist <= 2.2
            and pos_hist is not None
            and idx_hist == pos_hist
            and n_cierre >= GOALS_POR_REINO_SATURADO
        ):
            score -= PESO_HISTORIA_ABIERTA * 0.4
            partes.append("hist_lenta_cierre")
        else:
            score -= PESO_HISTORIA_ABIERTA
            partes.append("hist_lenta")

    n_k = n_reinos_para_umbral(
        celda.goal_template or "", celda.valor_range
    )
    if n_k >= 2:
        score -= PESO_MULTI_REINO * (n_k - 1)
        partes.append(f"multi_k={n_k}")
    elif n_k == 1:
        partes.append("mono_k")

    s, det = _score_proximidad(celda)
    score += PESO_PROX * s
    partes.append(det)

    s_z, det_z = _score_zonas_intra(celda)
    if det_z:
        score += PESO_ZONAS_INTRA * s_z
        partes.append(det_z)

    frontera = frontera_hist if frontera_hist is not None else frontera_set
    mates = set_mates
    if mates is None:
        mates = ()

    s_boost, det_boost = _boost_cascade_wp_frente_salto(
        celda, mates, progreso, frontera_hist=frontera_hist
    )
    if det_boost:
        score += PESO_DISP * s_boost
        partes.append(det_boost)

    s_seed, det_seed = _score_semilla(
        celda,
        progreso,
        historial,
        frontera=frontera,
        set_mates=mates,
    )
    if det_seed:
        score += PESO_SEED * s_seed
        partes.append(det_seed)

    s_art, det_art = _score_artistic(
        celda, set_mates=mates, frontera=frontera
    )
    if det_art:
        score += PESO_ARTISTIC * s_art
        partes.append(det_art)

    if t or celda.tag:
        if s_seed <= 0.0:
            score -= PESO_TAG
            partes.append(f"T={t or celda.tag}")

    return EvaluacionGoal(indice=indice, score=score, detalle="; ".join(partes))


def _ampliar_empate_dilema(
    evas: tuple[EvaluacionGoal, ...],
    cabeza: tuple[int, ...],
    celdas: tuple[Celda, Celda, Celda],
    *,
    frontera: int | None,
) -> tuple[int, ...]:
    """Continuar vs volver cerca en score → ambas correctas."""
    if frontera is None or len(cabeza) >= 3:
        return cabeza
    mejor = max(evas, key=lambda e: e.score)
    extra: list[int] = []
    for e in evas:
        if e.indice in cabeza:
            continue
        if mejor.score - e.score > EMPATE_DILEMA:
            continue
        # Grind/lenta no entran en el dilema (30 Sand ≠ alternativa a Cap 2).
        if _es_grind_absurdo(celdas[e.indice]) or _es_opcion_lenta(
            celdas[e.indice]
        ):
            continue
        i_m = indice_reino_max(reinos_de(celdas[mejor.indice]))
        i_e = indice_reino_max(reinos_de(celdas[e.indice]))
        if i_m is None or i_e is None:
            continue
        m_cont = i_m >= frontera
        e_atras = i_e < frontera
        m_atras = i_m < frontera
        e_cont = i_e >= frontera
        if (m_cont and e_atras) or (m_atras and e_cont):
            extra.append(e.indice)
    if not extra:
        return cabeza
    return tuple(sorted(set(cabeza) | set(extra)))


def clusters_por_score(
    evaluaciones: tuple[EvaluacionGoal, ...] | list[EvaluacionGoal],
    *,
    eps: float = EMPATE_SCORE,
) -> tuple[tuple[int, ...], ...]:
    """Agrupa índices por cercanía al líder de cada cluster (score desc).

    El primer cluster es el de cabeza (ganadores / empate óptimo). Un empate
    entre 2.º y 3.º forma otro cluster y no los hace correctos.
    """
    orden = sorted(evaluaciones, key=lambda e: (-e.score, e.indice))
    if not orden:
        return ()
    out: list[tuple[int, ...]] = []
    i = 0
    n = len(orden)
    while i < n:
        cabeza = orden[i].score
        grupo = [orden[i].indice]
        j = i + 1
        while j < n and cabeza - orden[j].score <= eps:
            grupo.append(orden[j].indice)
            j += 1
        out.append(tuple(sorted(grupo)))
        i = j
    return tuple(out)


def _es_opcion_lenta(celda: Celda) -> bool:
    """Goal demasiado lenta para merecer el set (mejor Skip)."""
    e, kind = esfuerzo_umbral(celda)
    if kind == "multi":
        return True
    if kind == "boss":
        return e >= 2.5
    if kind == "sticker":
        return e >= 2.0
    if kind == "moon":
        n_k = n_reinos_para_umbral(
            celda.goal_template or "", celda.valor_range
        )
        # 3+ reinos (3 Captain Toad = Cap+Cascade+Sand WP). No aplica a
        # Shop/Talkatoo (kind shop/visit), que sí son multi-reino baratos.
        if n_k >= 3:
            return True
        disp = (celda.disponibilidad or "").strip().lower()
        # Revisit Cap/… con volumen (6 Cap Sub-Area): volver a farmear es lento.
        if disp == "revisit" and e >= 5.5:
            return True
        # Ancladas a un reino: 8 OK, 10+ lenta. Globales (Nature…): umbral más bajo.
        if celda.kingdom:
            return e >= 9.5
        return e >= 3.5
    if kind in {"regional_all_small", "regional_all_large"}:
        # Completar todas las púrpuras de un reino: casi nunca merece el set.
        return True
    if kind == "regional_sub":
        # 12 Jaxi (e=4) en continuidad Sand es jugable; 5+ ya es lento.
        return e >= 5.0
    if kind == "regional":
        return e >= 4.0
    if kind == "coin":
        return e >= 3.0
    if kind == "shop":
        return e >= 2.5  # 3 shops = varios Crazy Cap; no “barato”
    # fija / visit / shop moon corta: aceptables
    return False


def _es_grind_absurdo(celda: Celda) -> bool:
    """Grind de volumen que no debe ganar el set aunque lidere el score.

    Distinto de ``_es_opcion_lenta``: shops / All Regionals Small / multi
    pueden ser la opción correcta del set; 30 Sand Moons no.
    Reino pequeño (p. ej. 12–14 Cascade en continuidad) no es absurdo;
    umbral más alto que ``lenta`` (~9.5).
    """
    e, kind = esfuerzo_umbral(celda)
    if kind == "moon":
        if celda.kingdom:
            return e >= 20.0
        return e >= 3.5
    if kind == "coin":
        return e >= 3.0
    if kind == "regional_all_large":
        return True
    if kind == "regional_sub":
        # Alineado con lenta: 12 Jaxi (e=4) no es grind absurdo.
        return e >= 5.0
    if kind == "regional":
        return e >= 4.0
    return False


def set_demasiado_lento(celdas: tuple[Celda, Celda, Celda] | list[Celda]) -> bool:
    """Set feo (mala suerte del RNG): las 3 son largas → Skip, no forzar una."""
    return all(_es_opcion_lenta(c) for c in celdas)


def _cuenta_goals_en_reino(historial: list[Celda], idx_reino: int) -> int:
    n = 0
    for prev in historial:
        i = indice_reino_max(reinos_de(prev))
        if i == idx_reino:
            n += 1
    return n


def _es_cascade_cp_garantizado(celda: Celda) -> bool:
    """2 Cascade Checkpoints: mínimo de toda run normal → goal gratis siempre."""
    if indice_reino_max(reinos_de(celda)) != _IDX_CASCADE:
        return False
    if celda.valor_range != 2:
        return False
    cats = {str(c).strip().lower() for c in (celda.board_categories or ())}
    blob = f"{celda.goal_template or ''} {celda.texto or ''}".lower()
    return "checkpoint" in blob or "checkpoints" in cats


def _es_sencillo_cap_cascade(celda: Celda) -> bool:
    """Cap/Cascade barato: tras 1 Sand, sí se abandona el desierto por esto.

    Freebie (≤1.15) o Sub-Area 2–4 Moons; 6 Sub-Area ya es lento.
    2 Cascade CP cuenta siempre (progresión garantizada).
    ``world_peace`` no cuenta (Cascade Talkatoo WP no es freebie).
    En Sand+, Cap/Cascade ya batido: ``revisit`` cortos (Talkatoo Cap,
    Shiny Rock, Moon Rock…) sí son freefall.
    """
    if _es_cascade_cp_garantizado(celda):
        return True
    idx = indice_reino_max(reinos_de(celda))
    if idx is None or idx > _IDX_CASCADE:
        return False
    if (celda.disponibilidad or "").strip().lower() == "world_peace":
        return False
    efu, kind = esfuerzo_umbral(celda)
    if efu <= 1.15:
        return True
    if kind == "moon" and efu <= 4.5:
        cats = {str(c).strip().lower() for c in (celda.board_categories or ())}
        if "subarea" in cats:
            return True
    return False


def _es_avance_sencillo(celda: Celda, frontera: int) -> bool:
    """Siguiente reino, goal fija barata (Outfit Door, Moon Rock…).

    Con 1 sola goal en la frontera, no forzar Skip si el set ofrece el
    siguiente reino con ~1 acción. Tampoco Skip ante 2 Ground Pound del
    siguiente reino (rápidas). No vale grind alto ni saltar reinos
    (Cascade→Lake).
    """
    idx = indice_reino_max(reinos_de(celda))
    if idx is None or idx != frontera + 1:
        return False
    if (celda.disponibilidad or "").strip().lower() in {
        "world_peace",
        "revisit",
    }:
        return False
    efu, kind = esfuerzo_umbral(celda)
    if _es_ground_pound(celda) and kind == "moon" and efu <= 2.2:
        return True
    if celda.valor_range is not None:
        return False
    return efu <= 1.15


def set_rompe_fluidez(
    celdas: tuple[Celda, Celda, Celda] | list[Celda],
    historial: list[Celda],
    *,
    frontera: int | None,
) -> bool:
    """Poco en el reino frontera y el set no deja continuar.

    Ideal: 2–3 goals/reino (Sand→…). Continuidad = mismo reino, o All
    Regionals **Small** del tamaño del reino actual (p. ej. Cascade →
    «1 Small Kingdom»). Large Kingdom no cuenta (grind enorme).
    Un grind absurdo en el reino (30 Sand Moons) tampoco cuenta: no “salva”
    la fluidez frente a Cap lento / globals multi-reino.
    Cap/Cascade sencillo tras 1 Sand, o avance fija al siguiente, también vale.
    """
    if frontera is None or not historial:
        return False
    if any(
        indice_reino_max(reinos_de(c)) == frontera and not _es_grind_absurdo(c)
        for c in celdas
    ):
        return False
    if any(_cubre_frontera_por_tamano(c, frontera) for c in celdas):
        return False
    if _cuenta_goals_en_reino(historial, frontera) >= GOALS_POR_REINO_MIN:
        return False
    if any(_es_sencillo_cap_cascade(c) for c in celdas):
        return False
    if any(_es_avance_sencillo(c, frontera) for c in celdas):
        return False
    return True


def decidir_set(
    celdas: tuple[Celda, Celda, Celda],
    *,
    set_actual: int,
    completados: int,
    historial: list[Celda],
    umbral_skip: float = UMBRAL_SKIP,
) -> DecisionSet:
    """
    Devuelve 0..2 (mejor goal / empate de cabeza) o 3 (Skip).

    Preferir siempre una goal si hay alguna razonable. Skip si el set es feo
    (RNG: 3 lentas), si la mejor es un grind absurdo (p. ej. 30 Sand Moons),
    o si rompe la fluidez (~2–3 goals/reino) — no por defecto.
    """
    progreso = progreso_run(set_actual=set_actual, completados=completados)
    f_hist = idx_frontera_historial(historial)
    f_set = idx_frontera_set(celdas)
    evas = tuple(
        evaluar_goal(
            celdas[i],
            indice=i,
            progreso=progreso,
            historial=historial,
            frontera_hist=f_hist,
            frontera_set=f_set,
            set_mates=tuple(celdas[j] for j in range(3) if j != i),
        )
        for i in range(3)
    )
    if set_demasiado_lento(celdas):
        return DecisionSet(
            indice_optimo=3,
            indices_optimos=(3,),
            evaluaciones=evas,
            motivo_skip=(
                f"seed/set feo (RNG: 3 lentas); p={progreso:.2f}"
            ),
            clusters=((3,),),
        )
    if set_rompe_fluidez(celdas, historial, frontera=f_hist):
        n = _cuenta_goals_en_reino(historial, f_hist) if f_hist is not None else 0
        return DecisionSet(
            indice_optimo=3,
            indices_optimos=(3,),
            evaluaciones=evas,
            motivo_skip=(
                f"rompe fluidez (frontera goals={n}<{GOALS_POR_REINO_MIN}; "
                f"p={progreso:.2f})"
            ),
            clusters=((3,),),
        )
    mejor = max(evas, key=lambda e: e.score)
    if mejor.score < umbral_skip:
        return DecisionSet(
            indice_optimo=3,
            indices_optimos=(3,),
            evaluaciones=evas,
            motivo_skip=(
                f"ninguna goal >= {umbral_skip} "
                f"(mejor={mejor.score:.2f} @ {mejor.indice}; p={progreso:.2f})"
            ),
            clusters=((3,),),
        )
    # Continuidad puede hacer ganar un grind (30 Sand Moons). No forzar grind
    # ni alternativa lenta (3 Toad / 6 Cap Sub-Area). Cap 2–4 Sub-Area sí vale
    # aunque K=atras baje el score bajo el umbral. Sin ampliar empate con el
    # grind descartado (continuar vs volver).
    if 0 <= mejor.indice < 3 and _es_grind_absurdo(celdas[mejor.indice]):
        def _alt_ok(e: EvaluacionGoal) -> bool:
            c = celdas[e.indice]
            if _es_grind_absurdo(c) or _es_opcion_lenta(c):
                return False
            return e.score >= umbral_skip or _es_sencillo_cap_cascade(c)

        alts = [e for e in evas if _alt_ok(e)]
        if not alts:
            return DecisionSet(
                indice_optimo=3,
                indices_optimos=(3,),
                evaluaciones=evas,
                motivo_skip=(
                    f"mejor goal grind absurdo "
                    f"(idx={mejor.indice} score={mejor.score:.2f}); "
                    f"p={progreso:.2f}"
                ),
                clusters=((3,),),
            )
        mejor = max(alts, key=lambda e: e.score)
        evas_ok = tuple(e for e in evas if _alt_ok(e))
        clusters = clusters_por_score(evas_ok)
        cabeza = clusters[0] if clusters else (mejor.indice,)
        return DecisionSet(
            indice_optimo=mejor.indice,
            indices_optimos=cabeza,
            evaluaciones=evas,
            clusters=clusters,
        )
    clusters = clusters_por_score(evas)
    cabeza = clusters[0] if clusters else (mejor.indice,)
    # Empate continuar/volver solo con frontera real de la run.
    # Si aún no hay historial (step 1 / Cap–Cascade), no usar f_set: el set
    # puede incluir Sand y marcar Cascade base como “atras” (falso empate).
    cabeza = _ampliar_empate_dilema(evas, cabeza, celdas, frontera=f_hist)
    return DecisionSet(
        indice_optimo=mejor.indice,
        indices_optimos=cabeza,
        evaluaciones=evas,
        clusters=clusters,
    )
