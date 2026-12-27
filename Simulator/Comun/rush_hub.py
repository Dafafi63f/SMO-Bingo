"""Índice hub Rush (goals_referencia) + decodificación local de ``rush``.

Espejo ligero de ``Files/rush_meta.py`` (pesos/tablas) para no acoplar el
simulador a ``catalog_lib``. Fuente de verdad de valores: el JSON del hub.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from propia_cache import registrar_modulo

registrar_modulo(__file__)

# Pesos (misma fórmula que Files/rush_meta.py).
RUSH_W_ZONE = 10_000_000
RUSH_W_KINGDOM = 100_000
RUSH_W_DISP = 10_000
RUSH_W_BOARD = 100
RUSH_W_TAG = 1

ZONE_ORDER = ("e", "m", "l", "n")
ZONE_CODE = {z: i for i, z in enumerate(ZONE_ORDER)}

STORY_ORDER = (
    "cap",
    "cascade",
    "sand",
    "lake",
    "wooded",
    "lost",
    "metro",
    "snow",
    "seaside",
    "luncheon",
    "ruined",
    "bowser",
    "moon",
)
# Continuidad de run (incluye opcionales tipo Cloud/Mushroom).
ORDEN_REINOS = STORY_ORDER + ("cloud", "mushroom", "darker", "darker2")
REINOS = frozenset(ORDEN_REINOS)
_INDICE_REINO = {r: i for i, r in enumerate(ORDEN_REINOS)}

RUSH_K_MULTI = len(STORY_ORDER)
RUSH_K_BLANK = len(STORY_ORDER) + 1

DISPONIBILIDAD_CODE: dict[str, int] = {
    "base": 0,
    "revisit": 1,
    "mid_story": 1,
    "world_peace": 2,
}
_DISP_RANK = DISPONIBILIDAD_CODE

BOARD_FAMILY_CODE: dict[str, int] = {
    "storymoons": 0,
    "kingdommoons": 1,
    "moontype": 2,
    "regionalcoins": 3,
    "captures": 4,
    "captaintoad": 5,
    "moonrock": 6,
    "subarea": 7,
    "checkpoints": 8,
    "shops": 9,
    "shopping": 9,  # board_categories Combined usa "shopping"
    "talkatoo": 10,
}
BOARD_FAMILY_OTHER = 15
BOARD_FAMILY_NONE = 14

TAG_CODE: dict[str, int] = {
    "": 0,
    "8bit": 1,
    "story": 2,
    "capture": 3,
    "tourist": 4,
    "seed": 5,
    "hint_art": 6,
    "warp": 7,
    "multi": 8,
    "rock": 9,
}
TAG_OTHER = 15


@dataclass(frozen=True)
class MetaRush:
    kingdom: str
    disponibilidad: str
    rush: int


def decode_rush(rush: int) -> tuple[int, int, int, int, int]:
    """(Z, K, D, B, T)."""
    n = int(rush)
    z, rest = divmod(n, RUSH_W_ZONE)
    k, rest = divmod(rest, RUSH_W_KINGDOM)
    d, rest = divmod(rest, RUSH_W_DISP)
    b, t = divmod(rest, RUSH_W_BOARD)
    return z, k, d, b, t


def _text_code(table: dict[str, int], value: str, *, default: int) -> int:
    key = (value or "").strip().lower()
    return int(table[key]) if key in table else int(default)


def board_family_code(board_categories: tuple[str, ...] | list[str]) -> int:
    for raw in board_categories or ():
        cat = str(raw).strip().lower()
        if not cat or cat in REINOS or cat in STORY_ORDER:
            continue
        if cat in {"cloud", "mushroom", "darker", "darker2"}:
            continue
        return _text_code(BOARD_FAMILY_CODE, cat, default=BOARD_FAMILY_OTHER)
    return BOARD_FAMILY_NONE


def kingdom_index_from_board(board_categories: tuple[str, ...] | list[str]) -> int:
    reinos = [c for c in board_categories if c in STORY_ORDER]
    extras = [
        c
        for c in board_categories
        if c in REINOS and c not in STORY_ORDER and c not in reinos
    ]
    if len(reinos) == 1 and not extras:
        return STORY_ORDER.index(reinos[0])
    if len(reinos) + len(extras) > 1:
        return RUSH_K_MULTI
    if len(reinos) == 1:
        return STORY_ORDER.index(reinos[0])
    return RUSH_K_BLANK


def zona_min_code(progression: tuple[str, ...] | list[str]) -> int:
    if not progression:
        return 1  # mid por defecto
    return min(ZONE_CODE.get(str(z), 1) for z in progression)


def sintetizar_rush(
    *,
    progression: tuple[str, ...] | list[str],
    board_categories: tuple[str, ...] | list[str],
    disponibilidad: str = "base",
    tag: str | None = None,
    kingdom: str = "",
) -> int:
    """Rush aproximado si falta el hub (tests / celdas manuales)."""
    z = zona_min_code(progression)
    if kingdom and kingdom in STORY_ORDER:
        k = STORY_ORDER.index(kingdom)
    else:
        k = kingdom_index_from_board(board_categories)
    d = _text_code(DISPONIBILIDAD_CODE, disponibilidad, default=0)
    b = board_family_code(board_categories)
    t = _text_code(TAG_CODE, str(tag or ""), default=TAG_OTHER)
    return (
        z * RUSH_W_ZONE
        + k * RUSH_W_KINGDOM
        + d * RUSH_W_DISP
        + b * RUSH_W_BOARD
        + t * RUSH_W_TAG
    )


def _raiz_repo() -> Path:
    return Path(__file__).resolve().parents[2]


def ruta_goals_referencia() -> Path:
    return _raiz_repo() / "Catalog" / "goals_referencia.json"


@lru_cache(maxsize=1)
def _hub_goals_raw(path: str | None = None) -> tuple[dict, ...]:
    ruta = Path(path) if path else ruta_goals_referencia()
    if not ruta.is_file():
        return ()
    data = json.loads(ruta.read_text(encoding="utf-8"))
    goals = data.get("goals") or []
    return tuple(g for g in goals if isinstance(g, dict) and g.get("goal"))


@lru_cache(maxsize=1)
def indice_rush_por_goal(path: str | None = None) -> dict[str, MetaRush]:
    """Mapa ``goal`` template → meta hub."""
    out: dict[str, MetaRush] = {}
    for g in _hub_goals_raw(path):
        goal = str(g.get("goal") or "")
        raw_rush = g.get("rush")
        if raw_rush is None:
            continue
        try:
            rush = int(raw_rush)
        except (TypeError, ValueError):
            continue
        out[goal] = MetaRush(
            kingdom=str(g.get("kingdom") or ""),
            disponibilidad=str(g.get("disponibilidad") or "base"),
            rush=rush,
        )
    return out


def ruta_goals_individuales() -> Path:
    return _raiz_repo() / "Catalog" / "goals_individuales.json"


@lru_cache(maxsize=1)
def indice_individuales(
    path: str | None = None,
) -> dict[str, dict[str, object]]:
    """Texto individual → kingdom + zonas e/m/l/n del umbral.

    Fuente: ``Catalog/goals_individuales.json`` (y ``individuales[]`` del hub
    si el enrich los incrustó). ``zonas`` = progression (real del set); si
    vacía, lockout (solape progressive_ranges).
    """
    out: dict[str, dict[str, object]] = {}

    def _fusionar(texto: str, kingdom: str, zonas: tuple[str, ...]) -> None:
        prev = out.get(texto)
        if prev is None:
            out[texto] = {"kingdom": kingdom, "zonas": zonas}
            return
        # No pisar reino/zonas anclados con filas posteriores vacías
        # (p. ej. 1 Slots Moon: sand en un set, sin kingdom en blank_reino).
        if kingdom and not str(prev.get("kingdom") or "").strip():
            prev["kingdom"] = kingdom
        if zonas and not prev.get("zonas"):
            prev["zonas"] = zonas

    for g in _hub_goals_raw(path):
        for row in g.get("individuales") or []:
            if not isinstance(row, dict):
                continue
            texto = str(row.get("goal") or "").strip()
            if not texto:
                continue
            _fusionar(
                texto,
                str(row.get("kingdom") or "").strip(),
                _zonas_de_individual(row),
            )

    ruta_ind = Path(path) if path else ruta_goals_individuales()
    # Si path apunta al hub, los individuales siguen en el catálogo fijo.
    if path and Path(path).name == "goals_referencia.json":
        ruta_ind = ruta_goals_individuales()
    if ruta_ind.is_file():
        try:
            data = json.loads(ruta_ind.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        for grupo in data.get("groups") or []:
            if not isinstance(grupo, dict):
                continue
            gid = str(grupo.get("id") or "").strip().lower()
            reino_grupo = gid if gid in REINOS else ""
            for row in grupo.get("goals") or []:
                if not isinstance(row, dict):
                    continue
                texto = str(row.get("goal") or "").strip()
                if not texto:
                    continue
                kingdom = str(row.get("kingdom") or "").strip() or reino_grupo
                _fusionar(texto, kingdom, _zonas_de_individual(row))
    return out


def _zonas_de_individual(row: dict) -> tuple[str, ...]:
    """Preferir progression (letra real del set); si vacía, lockout (solape).

    Así un umbral e/lockout m (p. ej. 8 Sand Ruins Moons) no rellena un
    hueco m solo para cumplir la receta eem/emm.
    """
    for key in ("progression", "lockout"):
        raw = row.get(key)
        if isinstance(raw, list):
            zs = tuple(str(x).strip() for x in raw if str(x).strip())
            if zs:
                return zs
        else:
            s = str(raw or "").strip()
            if s:
                return (s,)
    return ()


@lru_cache(maxsize=1)
def _moons_por_goal(path: str | None = None) -> dict[str, tuple[dict, ...]]:
    """Template → moons[] del hub (para disponibilidad por umbral)."""
    out: dict[str, tuple[dict, ...]] = {}
    for g in _hub_goals_raw(path):
        goal = str(g.get("goal") or "")
        moons = g.get("moons") or []
        if goal and isinstance(moons, list):
            out[goal] = tuple(m for m in moons if isinstance(m, dict))
    return out


@lru_cache(maxsize=1)
def _lista_por_goal(path: str | None = None) -> dict[str, tuple[dict, ...]]:
    """Template → lista[] del hub (talkatoos, souvenirs, …)."""
    out: dict[str, tuple[dict, ...]] = {}
    for g in _hub_goals_raw(path):
        goal = str(g.get("goal") or "")
        lista = g.get("lista") or []
        if goal and isinstance(lista, list):
            out[goal] = tuple(m for m in lista if isinstance(m, dict))
    return out


def reinos_para_umbral(
    goal: str,
    valor: int | None,
    *,
    path: str | None = None,
) -> tuple[str, ...]:
    """Reinos (orden historia) de las N primeras piezas del umbral.

    Usa ``moons[]`` o, si no hay, ``lista[]``. P. ej. 2 T-Rex → (cascade,);
    3 8-Bit → (cascade, sand); 3 Moon Shard → (cap, sand).
    """
    if valor is None or int(valor) < 1:
        return ()
    items = _moons_por_goal(path).get(goal) or ()
    if not items:
        items = _lista_por_goal(path).get(goal) or ()
    if not items:
        return ()

    def _ord(m: dict) -> int:
        k = str(m.get("kingdom") or "").strip().lower()
        return STORY_ORDER.index(k) if k in STORY_ORDER else 999

    orden = sorted(items, key=_ord)
    tomadas = orden[: int(valor)]
    reinos: list[str] = []
    for m in tomadas:
        k = str(m.get("kingdom") or "").strip().lower()
        if k and k not in reinos:
            reinos.append(k)
    return tuple(reinos)


def n_reinos_para_umbral(
    goal: str,
    valor: int | None,
    *,
    path: str | None = None,
) -> int:
    """Cuántos reinos distintos exigen las N primeras piezas (orden historia).

    Usa ``moons[]`` o, si no hay, ``lista[]``. P. ej. 2 T-Rex → Cascade (1);
    4 T-Rex → Cascade+Wooded (2); 3 Moon Shard → Cap+Sand (2).
    """
    return len(reinos_para_umbral(goal, valor, path=path))


def disponibilidad_para_umbral(
    goal: str,
    valor: int | None,
    *,
    path: str | None = None,
    kingdom: str | None = None,
) -> str | None:
    """Disponibilidad limitante del umbral (p. ej. 3 Moe-Eye → world_peace).

    Si ``kingdom`` viene de individuales (p. ej. 1 Shiny Rock → Cascade),
    solo cuenta lunas de ese reino: Cascade Shiny es ``revisit``, no el
    wooded ``base`` más fácil del pool.
    """
    if valor is None or int(valor) < 1:
        return None
    moons = _moons_por_goal(path).get(goal) or ()
    if not moons:
        return None
    contables = [m for m in moons if m.get("goal") or m.get("tag")]
    if len(contables) < int(valor):
        contables = list(moons)
    if not contables:
        return None
    k = (kingdom or "").strip().lower()
    if k:
        en_reino = [
            m
            for m in contables
            if str(m.get("kingdom") or "").strip().lower() == k
        ]
        if en_reino:
            contables = en_reino
    orden = sorted(
        contables,
        key=lambda m: _DISP_RANK.get(
            str(m.get("disponibilidad") or "base").strip().lower(), 0
        ),
    )
    # Tras filtrar por reino (si hay), las N más fáciles; la peor de esas limita.
    tomadas = orden[: int(valor)]
    if not tomadas:
        return None
    peor = max(
        tomadas,
        key=lambda m: _DISP_RANK.get(
            str(m.get("disponibilidad") or "base").strip().lower(), 0
        ),
    )
    av = str(peor.get("disponibilidad") or "base").strip().lower()
    return av if av in _DISP_RANK else "base"


def _expand_template_goal(goal: str, valor: int) -> str:
    """Aproxima ``Objetivo.texto_con`` para lookup de individuales."""
    plural = "s" if valor != 1 else ""
    texto = goal.replace("{{X}}", str(valor))
    return texto.replace("[[s]]", plural).replace("[[S]]", plural.upper())


def meta_para_objetivo(
    goal: str,
    *,
    progression: tuple[str, ...] = (),
    board_categories: tuple[str, ...] = (),
    tag: str | None = None,
    texto: str = "",
    valor_range: int | None = None,
) -> MetaRush:
    """Hub si existe; individuales pueden anclar reino/zona/disp del umbral."""
    idx = indice_rush_por_goal()
    base = idx.get(goal)
    inds = indice_individuales()
    ind = inds.get((texto or "").strip())
    if ind is None and valor_range is not None and "{{X}}" in goal:
        ind = inds.get(_expand_template_goal(goal, valor_range))

    kingdom = base.kingdom if base else ""
    disp = base.disponibilidad if base else "base"
    prog: tuple[str, ...] = progression
    if ind:
        if ind.get("kingdom"):
            kingdom = str(ind["kingdom"])
        # Zonas de individuales → elegibilidad (_letras_umbral). No pisan la
        # progression del slot/caller al sintetizar rush.
        if not prog:
            zonas = ind.get("zonas") or ()
            if isinstance(zonas, (list, tuple)) and zonas:
                prog = tuple(str(z) for z in zonas)

    thr = valor_range
    if thr is None and texto:
        # "3 Sand Moe-Eye Moons" → 3
        head = (texto or "").strip().split(" ", 1)[0]
        if head.isdigit():
            thr = int(head)
    disp_umbral = disponibilidad_para_umbral(goal, thr, kingdom=kingdom or None)
    if disp_umbral:
        disp = disp_umbral

    if ind is not None or disp_umbral or (kingdom and not base):
        rush = sintetizar_rush(
            progression=prog or progression,
            board_categories=board_categories,
            disponibilidad=disp,
            tag=tag,
            kingdom=kingdom,
        )
        return MetaRush(kingdom=kingdom, disponibilidad=disp, rush=rush)

    if base:
        # Reino umbrella vacío pero individual ancló kingdom → ya cubierto arriba.
        if kingdom and kingdom != base.kingdom:
            rush = sintetizar_rush(
                progression=prog or progression,
                board_categories=board_categories,
                disponibilidad=disp,
                tag=tag,
                kingdom=kingdom,
            )
            return MetaRush(kingdom=kingdom, disponibilidad=disp, rush=rush)
        return base

    rush = sintetizar_rush(
        progression=progression,
        board_categories=board_categories,
        tag=tag,
        kingdom=kingdom,
    )
    reinos = [c for c in board_categories if c in STORY_ORDER]
    kingdom = reinos[0] if len(reinos) == 1 else kingdom
    return MetaRush(kingdom=kingdom, disponibilidad="base", rush=rush)


def componentes_celda(
    *,
    rush: int | None,
    kingdom: str,
    disponibilidad: str,
    progression: tuple[str, ...],
    board_categories: tuple[str, ...],
    tag: str | None,
) -> tuple[int, int, int, int, int]:
    """(Z, K, D, B, T). ``B`` siempre desde board_categories (hub puede estar stale)."""
    if rush is not None:
        z, k, d, _b, t = decode_rush(rush)
    else:
        z, k, d, _b, t = decode_rush(
            sintetizar_rush(
                progression=progression,
                board_categories=board_categories,
                disponibilidad=disponibilidad or "base",
                tag=tag,
                kingdom=kingdom,
            )
        )
    b = board_family_code(board_categories)
    return z, k, d, b, t


# Nombres de UI (mapa / paneles). Slugs = claves internas del hub.
NOMBRES_REINO: dict[str, str] = {
    "cap": "Cap Kingdom",
    "cascade": "Cascade Kingdom",
    "sand": "Sand Kingdom",
    "lake": "Lake Kingdom",
    "wooded": "Wooded Kingdom",
    "lost": "Lost Kingdom",
    "metro": "Metro Kingdom",
    "snow": "Snow Kingdom",
    "seaside": "Seaside Kingdom",
    "luncheon": "Luncheon Kingdom",
    "ruined": "Ruined Kingdom",
    "bowser": "Bowser's Kingdom",
    "moon": "Moon Kingdom",
    "cloud": "Cloud Kingdom",
    "mushroom": "Mushroom Kingdom",
    "darker": "Darker Side",
    "darker2": "Darker Side (2)",
}

NOMBRES_ZONA: dict[str, str] = {
    "e": "Early",
    "m": "Mid",
    "l": "Late",
    "n": "Endgame",
}


def indice_reino_slug(slug: str) -> int | None:
    return _INDICE_REINO.get(slug)


def nombre_reino(slug: str) -> str:
    clave = (slug or "").strip().lower()
    return NOMBRES_REINO.get(clave, slug or "—")


def reinos_de_cats(board_categories: tuple[str, ...] | list[str]) -> frozenset[str]:
    return frozenset(c for c in board_categories if c in REINOS)
