"""Metadatos Rush por goal: kingdom, disponibilidad y ``rush`` numérico.

Viven en el hub ``goals_referencia`` (no en Combined: lockout.live no admite
campos custom). ``rush`` es un entero = suma ponderada de códigos; **varias
goals pueden compartir el mismo ``rush``** (goal, range, icons, … las
distinguen). Sirve para ordenar y balancear.

Todo valor de texto que entra en ``rush`` pasa por una **traducción numérica
explícita** (tablas abajo): campo + valor_texto → código entero.

Fórmula::

    rush = Z*10000000 + K*100000 + D*10000 + B*100 + T

    Z = código de zona (e/m/l/n)              ← progression / umbral mínimo
    K = código de reino (STORY / multi / _)   ← kingdom (texto)
    D = código de disponibilidad             ← disponibilidad (texto)
    B = código de familia de tablero         ← board_categories (texto)
    T = código de tag de exclusión           ← tag (texto)

B y T usan dos dígitos (0–99) para caber NONE/OTHER y tablas ampliables.

Ej.: Sand + Early + base + storymoons + sin tag → Z=0,K=2,D=0,B=… → mismo
``rush`` para Shop Moon y Sand Moons si comparten esos códigos.
"""

from __future__ import annotations

from apply_progression_accessibility import (
    KINGDOM_BORDER_PROGRESSION,
    limiting_availability_for_threshold,
    progression_from_kingdom_availability,
    unique_progression,
)
from catalog_lib import STORY_ORDER, TAG_KINGDOM, ZONE_ORDER

from propia_cache import registrar_modulo

registrar_modulo(__file__)

DISPONIBILIDAD_LABELS = frozenset(
    {"base", "mid_story", "world_peace", "revisit"}
)

# Pesos: Z 1 dígito; K/D 2/1; B/T 2 dígitos (tablas hasta 99).
RUSH_W_ZONE = 10_000_000
RUSH_W_KINGDOM = 100_000
RUSH_W_DISP = 10_000
RUSH_W_BOARD = 100
RUSH_W_TAG = 1

RUSH_K_MULTI = len(STORY_ORDER)
RUSH_K_BLANK = len(STORY_ORDER) + 1

# --- Traducciones texto → código (campo + valor) -------------------------------

# Zona (letra de progression / umbral mínimo).
ZONE_CODE: dict[str, int] = {z: i for i, z in enumerate(ZONE_ORDER)}

# Disponibilidad.
DISPONIBILIDAD_CODE: dict[str, int] = {
    "base": 0,
    "revisit": 1,
    "mid_story": 1,
    "world_peace": 2,
}

# Familia de tablero: primera board_category que no es reino (orden estable).
# Códigos fijos; desconocidos → BOARD_FAMILY_OTHER.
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

# Tag de exclusión Lockout (snake_case). Desconocido → TAG_OTHER.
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


def text_code(table: dict[str, int], value: str, *, default: int) -> int:
    """Traducción numérica: valor de texto → código (tabla del campo)."""
    key = (value or "").strip().lower()
    if key in table:
        return int(table[key])
    return int(default)


def reinos_de_board(board_categories: list[str] | tuple[str, ...] | None) -> list[str]:
    """Slugs de reino en board_categories (orden historia)."""
    cats = {str(c) for c in (board_categories or []) if c}
    return [k for k in STORY_ORDER if k in cats] + [
        k for k in sorted(cats) if k in TAG_KINGDOM and k not in STORY_ORDER
    ]


def reinos_de_pool(items: list[dict] | None) -> list[str]:
    """Slugs únicos del pool (moons/lista), orden historia."""
    seen: set[str] = set()
    for m in items or []:
        k = str(m.get("kingdom") or "").strip()
        if k and k in TAG_KINGDOM:
            seen.add(k)
    return [k for k in STORY_ORDER if k in seen] + sorted(
        k for k in seen if k not in STORY_ORDER
    )


def kingdom_rush_index(reinos: list[str]) -> int:
    """Código K (reino como texto → índice)."""
    if len(reinos) == 1:
        k = reinos[0]
        if k in STORY_ORDER:
            return STORY_ORDER.index(k)
        return RUSH_K_BLANK
    if len(reinos) > 1:
        return RUSH_K_MULTI
    return RUSH_K_BLANK


def board_family_code(board_categories: list[str] | tuple[str, ...] | None) -> int:
    """Primera categoría de tablero no-reino → código B."""
    for raw in board_categories or []:
        cat = str(raw).strip().lower()
        if not cat or cat in TAG_KINGDOM:
            continue
        return text_code(BOARD_FAMILY_CODE, cat, default=BOARD_FAMILY_OTHER)
    return BOARD_FAMILY_NONE


def tag_code(tag: str | None) -> int:
    """Tag de exclusión → código T."""
    return text_code(TAG_CODE, str(tag or ""), default=TAG_OTHER)


def zona_umbral_minimo(
    *,
    kingdom: str,
    disponibilidad: str,
    progression: list[str] | tuple[str, ...] | None,
) -> str:
    """Zona Rush del umbral más temprano de la goal."""
    prog = unique_progression(list(progression or []))
    if kingdom and kingdom in KINGDOM_BORDER_PROGRESSION:
        letter = progression_from_kingdom_availability(kingdom, disponibilidad)
        if letter:
            return letter
    if prog:
        return prog[0]
    return "m"


def disponibilidad_umbral_minimo(
    obj: dict,
    items: list[dict],
    *,
    kingdom: str,
    multi_kingdom: bool,
) -> str:
    """Disponibilidad limitante del umbral mínimo (o base si no hay pool)."""
    ranges = obj.get("range")
    thr = min(int(x) for x in ranges) if ranges else None
    goal = str(obj.get("goal") or "")
    if not items:
        return "base"
    label = limiting_availability_for_threshold(
        items,
        thr,
        kingdom if kingdom else "",
        multi_kingdom=multi_kingdom,
        goal=goal,
    )
    av = (label or "base").strip().lower()
    return av if av in DISPONIBILIDAD_LABELS else "base"


def compute_rush_number(
    *,
    zone: str,
    kingdom_index: int,
    disponibilidad: str,
    board_family: int = BOARD_FAMILY_NONE,
    tag: str | None = None,
) -> int:
    """Entero rush = Z*1e7 + K*1e5 + D*1e4 + B*100 + T."""
    z = text_code(ZONE_CODE, zone, default=1)
    d = text_code(DISPONIBILIDAD_CODE, disponibilidad, default=0)
    k = max(0, int(kingdom_index))
    b = max(0, int(board_family))
    t = tag_code(tag)
    return (
        z * RUSH_W_ZONE
        + k * RUSH_W_KINGDOM
        + d * RUSH_W_DISP
        + b * RUSH_W_BOARD
        + t * RUSH_W_TAG
    )


def decode_rush(rush: int) -> tuple[int, int, int, int, int]:
    """(Z, K, D, B, T) a partir del entero rush."""
    n = int(rush)
    z, rest = divmod(n, RUSH_W_ZONE)
    k, rest = divmod(rest, RUSH_W_KINGDOM)
    d, rest = divmod(rest, RUSH_W_DISP)
    b, t = divmod(rest, RUSH_W_BOARD)
    return z, k, d, b, t


def compute_rush_fields(
    obj: dict,
    *,
    board_categories: list[str] | None = None,
    pool_items: list[dict] | None = None,
    kingdom_hint: str | None = None,
) -> dict:
    """Devuelve kingdom, disponibilidad y rush (int).

    ``kingdom`` es el slug mono o ``\"\"`` si global/multi.
    """
    board = list(board_categories or obj.get("board_categories") or [])
    items = list(pool_items or [])
    reinos = reinos_de_board(board) or reinos_de_pool(items)
    if kingdom_hint and not reinos:
        reinos = [kingdom_hint]
    multi = len(reinos) > 1
    anchor = reinos[0] if len(reinos) == 1 else ""
    k_index = kingdom_rush_index(reinos)
    disp = disponibilidad_umbral_minimo(
        obj, items, kingdom=anchor, multi_kingdom=multi
    )
    zone = zona_umbral_minimo(
        kingdom=anchor,
        disponibilidad=disp,
        progression=obj.get("progression"),
    )
    b_code = board_family_code(board)
    tag = obj.get("tag")
    rush = compute_rush_number(
        zone=zone,
        kingdom_index=k_index,
        disponibilidad=disp,
        board_family=b_code,
        tag=str(tag) if tag else None,
    )
    return {
        "kingdom": anchor,
        "disponibilidad": disp,
        "rush": rush,
    }
