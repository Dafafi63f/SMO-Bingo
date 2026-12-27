"""Exports de metadata "plana" de Combined + remapeo de iconos unicos.

Subcomandos (todos leen Combined y escriben en Catalog/):
  lineas       -> bingo_lineas.json (categorias board/line)
  icons        -> goal_icons.json (inventario iconos SMO)
  tooltips     -> goal_tooltips.json (tooltips unicos)
  all (default)-> lineas + icons + tooltips

Remap de iconos (1 goal -> 1 icono oficial cuando el nombre/tema encaja).
No toca familias sin variante por reino/tema (Moon Rocks, Talkatoos, Shop
Moons, Hint Arts, etc.). Souvenirs/Stickers y Fire Bro / Hammer Bro / Pixel Cat
Marios-Peaches mantienen rotacion multi-icono (no estan en el mapa):

  python export_combined_meta.py --remap          # dry-run
  python export_combined_meta.py --remap --apply  # escribe Combined + regenera icons

Usage:
  python export_combined_meta.py [lineas|icons|tooltips|all]
  python export_combined_meta.py --remap [--apply]
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from collections import Counter, defaultdict

from catalog_lib import (
    CATALOG_DIR,
    JSON_PATH,
    ROOT,
    load_combined_objectives_by_goal,
    objective_ref_from_combined,
    stamp_combined_filename_today,
    write_catalog_json,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def _uniq(goals: list[str]) -> list[str]:
    return list(dict.fromkeys(goals))


# ---------------------------------------------------------------------------
# lineas: inventario de categorias bingo (board) y linea (line) de Combined.
# ---------------------------------------------------------------------------

LINEAS_OUT_JSON = CATALOG_DIR / "bingo_lineas.json"
ICON_SPHYNX_QUESTIONS = "smo/sphynxquestions.webp"

# Concepto unico -> (clave_board, clave_line) cuando el nombre difiere.
# Combined unifica singular/plural (checkpoints, storymoons, subarea,
# regionalcoins) en el mismo slug en ambos lados; lista vacia.
# boss/multimoons → storymoons; outfitdoor → subarea.
BOARD_LINE_PAIRS: list[tuple[str, str, str]] = []



def _pair_lookup() -> tuple[dict[str, str], dict[str, str], dict[str, dict[str, str]]]:
    board_to: dict[str, str] = {}
    line_to: dict[str, str] = {}
    pairs: dict[str, dict[str, str]] = {}
    for concepto, board, line in BOARD_LINE_PAIRS:
        board_to[board] = concepto
        line_to[line] = concepto
        pairs[concepto] = {"board": board, "line": line}
    return board_to, line_to, pairs


def _collect_lineas_goals(
    objectives: list,
) -> tuple[
    dict[str, list[str]],
    dict[str, list[str]],
    dict[str, list[str]],
    dict[str, list[str]],
]:
    board_goals: dict[str, list[str]] = defaultdict(list)
    line_goals: dict[str, list[str]] = defaultdict(list)
    board_disabled: dict[str, list[str]] = defaultdict(list)
    line_disabled: dict[str, list[str]] = defaultdict(list)
    for obj in objectives:
        goal = str(obj.get("goal") or "")
        disabled = bool(obj.get("disabled"))
        for cat in obj.get("board_categories") or []:
            key = str(cat)
            (board_disabled if disabled else board_goals)[key].append(goal)
        for cat in obj.get("line_categories") or []:
            key = str(cat)
            (line_disabled if disabled else line_goals)[key].append(goal)
    return board_goals, line_goals, board_disabled, line_disabled


def _build_group_sides(
    all_board: set[str],
    all_line: set[str],
    board_to: dict[str, str],
    line_to: dict[str, str],
) -> dict[str, dict[str, str | None]]:
    group_sides: dict[str, dict[str, str | None]] = {}
    for key in all_board:
        gid = board_to.get(key, key)
        side = group_sides.setdefault(gid, {"board": None, "line": None})
        side["board"] = key
    for key in all_line:
        gid = line_to.get(key, key)
        side = group_sides.setdefault(gid, {"board": None, "line": None})
        side["line"] = key
    return group_sides


def _lineas_group_objectives(
    active: list[str],
    disabled: list[str],
    combined: dict,
) -> list[dict]:
    objectives = [
        objective_ref_from_combined(goal, combined.get(goal)) for goal in active
    ]
    for goal in disabled:
        ref = objective_ref_from_combined(goal, combined.get(goal))
        ref["disabled"] = True
        objectives.append(ref)
    return objectives


def _build_lineas_group(
    *,
    orden: int,
    gid: str,
    board_key: str | None,
    line_key: str | None,
    board_goals: dict[str, list[str]],
    line_goals: dict[str, list[str]],
    board_disabled: dict[str, list[str]],
    line_disabled: dict[str, list[str]],
    combined: dict,
) -> dict:
    active: list[str] = []
    disabled: list[str] = []
    if board_key:
        active.extend(board_goals.get(str(board_key), []))
        disabled.extend(board_disabled.get(str(board_key), []))
    if line_key:
        active.extend(line_goals.get(str(line_key), []))
        disabled.extend(line_disabled.get(str(line_key), []))
    active = _uniq(active)
    disabled = _uniq([g for g in disabled if g not in set(active)])

    return {
        "id": gid,
        "orden": orden,
        "n_goals": len(active),
        "objectives": _lineas_group_objectives(active, disabled, combined),
    }


def _build_lineas_groups(
    group_sides: dict[str, dict[str, str | None]],
    *,
    board_goals: dict[str, list[str]],
    line_goals: dict[str, list[str]],
    board_disabled: dict[str, list[str]],
    line_disabled: dict[str, list[str]],
    combined: dict,
) -> list[dict]:
    groups: list[dict] = []
    for orden, gid in enumerate(sorted(group_sides), start=1):
        side = group_sides[gid]
        groups.append(
            _build_lineas_group(
                orden=orden,
                gid=gid,
                board_key=side.get("board"),
                line_key=side.get("line"),
                board_goals=board_goals,
                line_goals=line_goals,
                board_disabled=board_disabled,
                line_disabled=line_disabled,
                combined=combined,
            )
        )
    return groups


def _collect_lineas_goal_hits(groups: list[dict]) -> Counter[str]:
    goal_hits: Counter[str] = Counter()
    for group in groups:
        for obj in group.get("objectives") or []:
            goal = str((obj or {}).get("goal") or "")
            if goal:
                goal_hits[goal] += 1
    return goal_hits


def _lineas_goal_cat_counts(
    goal_hits: Counter[str],
) -> tuple[int, int, int, int]:
    n_goals = len(goal_hits)
    # En Combined: 1 board+1 line → 1 cat en este archivo; 2+2 → 2 cats.
    # Totales de tags board+line impares (1/3/5) no deberían existir.
    n_goals_1_cat = sum(1 for n in goal_hits.values() if n == 1)
    n_goals_2_cats = sum(1 for n in goal_hits.values() if n == 2)
    n_goals_bad_cats = sum(1 for n in goal_hits.values() if n not in (1, 2))
    return n_goals, n_goals_1_cat, n_goals_2_cats, n_goals_bad_cats


def _find_bad_board_line_parity(objectives: list) -> list[str]:
    bad_parity: list[str] = []
    for obj in objectives:
        if obj.get("disabled"):
            continue
        goal = str(obj.get("goal") or "")
        if not goal:
            continue
        board = list(obj.get("board_categories") or [])
        line = obj.get("line_categories") or []
        if sorted(board) != sorted(line) or len(board) not in (1, 2):
            bad_parity.append(goal)
    return bad_parity


def _assemble_lineas_catalog(
    groups: list[dict],
    *,
    n_goals: int,
    n_goals_1_cat: int,
    n_goals_2_cats: int,
    n_goals_bad_cats: int,
    bad_parity: list[str],
) -> dict:
    catalog: dict = {
        "_definition": (
            "Inventario de categorias board/line de Combined: por cada "
            "categoria (id=slug), n_goals y objectives[] "
            "({goal, range, progression, …}). Limits board/line → Combined.limits. "
            "Icons/tooltip → goal_icons / goals_referencia. "
            "orden = 1..N alfa por id."
        ),
        "_note": (
            "Campos grupo: id, orden, n_goals, objectives[]. "
            "Cabecera: n_goals = distintas; n_goals_1_cat = 1 board + 1 line "
            "(misma cat aquí); n_goals_2_cats = 2 board + 2 line (2 cats). "
            "No debería haber 1/3/5 tags board+line. "
            "objectives desactivados llevan disabled=true. "
            "Regenerar: python Files/export_combined_meta.py lineas"
        ),
        "n_categories": len(groups),
        "n_goals": n_goals,
        "n_goals_1_cat": n_goals_1_cat,
        "n_goals_2_cats": n_goals_2_cats,
        "groups": groups,
    }
    if not n_goals_bad_cats and not bad_parity:
        return catalog
    catalog["n_goals_bad_cats"] = n_goals_bad_cats
    if bad_parity:
        catalog["goals_bad_board_line"] = sorted(bad_parity)
    return {
        k: catalog[k]
        for k in (
            "_definition",
            "_note",
            "n_categories",
            "n_goals",
            "n_goals_1_cat",
            "n_goals_2_cats",
            "n_goals_bad_cats",
            "goals_bad_board_line",
            "groups",
        )
        if k in catalog
    }


def export_lineas() -> None:
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    limits = data.get("limits") or {}
    board_limits: dict[str, int] = dict(limits.get("board") or {})
    line_limits: dict[str, int] = dict(limits.get("line") or {})
    combined = load_combined_objectives_by_goal(include_disabled=True)

    board_goals, line_goals, board_disabled, line_disabled = _collect_lineas_goals(
        data.get("objectives") or []
    )
    board_to, line_to, _pairs = _pair_lookup()
    all_board = set(board_limits) | set(board_goals) | set(board_disabled)
    all_line = set(line_limits) | set(line_goals) | set(line_disabled)
    group_sides = _build_group_sides(all_board, all_line, board_to, line_to)

    groups = _build_lineas_groups(
        group_sides,
        board_goals=board_goals,
        line_goals=line_goals,
        board_disabled=board_disabled,
        line_disabled=line_disabled,
        combined=combined,
    )

    goal_hits = _collect_lineas_goal_hits(groups)
    n_goals, n_goals_1_cat, n_goals_2_cats, n_goals_bad_cats = _lineas_goal_cat_counts(
        goal_hits
    )
    bad_parity = _find_bad_board_line_parity(data.get("objectives") or [])

    catalog = _assemble_lineas_catalog(
        groups,
        n_goals=n_goals,
        n_goals_1_cat=n_goals_1_cat,
        n_goals_2_cats=n_goals_2_cats,
        n_goals_bad_cats=n_goals_bad_cats,
        bad_parity=bad_parity,
    )
    write_catalog_json(LINEAS_OUT_JSON, catalog)

    print(
        f"Exportado: {LINEAS_OUT_JSON.relative_to(ROOT)} "
        f"({len(groups)} categories, {n_goals} goals, "
        f"1_cat={n_goals_1_cat} 2_cats={n_goals_2_cats}"
        + (
            f" BAD_cats={n_goals_bad_cats} BAD_parity={len(bad_parity)}"
            if n_goals_bad_cats or bad_parity
            else ""
        )
        + ")"
    )


# ---------------------------------------------------------------------------
# icons: inventario de iconos SMO (oficiales lockout + uso en Combined).
# ---------------------------------------------------------------------------

ICONS_OUT_JSON = CATALOG_DIR / "goal_icons.json"
LOCKOUT_SMO_MANIFEST = "https://lockout.live/manifests/smo.json"


def fetch_official_smo_icons() -> list[str] | None:
    """Lista oficial smo/*.webp desde lockout.live; None si falla la red."""
    req = urllib.request.Request(
        LOCKOUT_SMO_MANIFEST,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (compatible; BingoCatalog/1.0; "
                "+https://lockout.live)"
            ),
            "Referer": "https://lockout.live/",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (
        urllib.error.URLError,
        TimeoutError,
        json.JSONDecodeError,
    ) as exc:
        print(f"AVISO: no se pudo leer manifest oficial SMO ({exc})")
        return None
    images = data.get("images") if isinstance(data, dict) else None
    if not isinstance(images, list):
        print("AVISO: manifest SMO sin images[]")
        return None
    return sorted(f"smo/{name}" for name in images if isinstance(name, str) and name)


def _collect_icon_usage(
    objectives: list,
) -> tuple[
    dict[str, list[str]],
    dict[str, list[str]],
    list[str],
    list[str],
]:
    by_icon: dict[str, list[str]] = defaultdict(list)
    by_icon_disabled: dict[str, list[str]] = defaultdict(list)
    no_icon: list[str] = []
    no_icon_disabled: list[str] = []
    for obj in objectives:
        goal = str(obj.get("goal") or "")
        if not goal:
            continue
        disabled = bool(obj.get("disabled"))
        icons = [str(i) for i in (obj.get("icons") or []) if i]
        if not icons:
            (no_icon_disabled if disabled else no_icon).append(goal)
            continue
        for icon in icons:
            (by_icon_disabled if disabled else by_icon)[icon].append(goal)
    return by_icon, by_icon_disabled, no_icon, no_icon_disabled


def _resolve_all_icons(
    used_icons: set[str], official: list[str] | None
) -> list[str]:
    if official is None:
        return sorted(used_icons)
    all_icons = list(official)
    extra = sorted(used_icons - set(official))
    if extra:
        print(f"AVISO: {len(extra)} icons en Combined fuera del manifest")
        all_icons.extend(extra)
    return all_icons


def _build_icon_entries(
    all_icons: list[str],
    by_icon: dict[str, list[str]],
    by_icon_disabled: dict[str, list[str]],
) -> tuple[list[dict], set[str], int]:
    icons_out: list[dict] = []
    goals_with_icon: set[str] = set()
    n_unused = 0
    for orden, icon in enumerate(all_icons, start=1):
        active = _uniq(by_icon.get(icon, []))
        disabled = _uniq(
            [g for g in by_icon_disabled.get(icon, []) if g not in set(active)]
        )
        goals_with_icon.update(active)
        n_goals_n = len(active)
        entry: dict = {
            "icon": icon,
            "orden": orden,
            "n_goals": n_goals_n,
            "shared": n_goals_n >= 2,
            "goals": active,
        }
        if disabled:
            entry["n_disabled"] = len(disabled)
            entry["goals_disabled"] = disabled
        if not active and not disabled:
            n_unused += 1
        icons_out.append(entry)
    return icons_out, goals_with_icon, n_unused


def _goals_with_non_smo_icon(by_icon: dict[str, list[str]]) -> list[str]:
    """Goals activas con ≥1 icono cuyo path no empieza por smo/."""
    goals: set[str] = set()
    for icon, gs in by_icon.items():
        if str(icon).startswith("smo/"):
            continue
        goals.update(gs)
    return _uniq(list(goals))


def _goals_smo_only(by_icon: dict[str, list[str]]) -> list[str]:
    """Goals activas cuyos icons[] son solo smo/ (complemento de non_smo)."""
    non_smo = set(_goals_with_non_smo_icon(by_icon))
    with_icon: set[str] = set()
    for gs in by_icon.values():
        with_icon.update(gs)
    return _uniq([g for g in with_icon if g not in non_smo])


def _count_active_goals(objectives: list) -> int:
    return sum(
        1
        for obj in objectives
        if not obj.get("disabled") and str(obj.get("goal") or "")
    )


def _count_goals_by_icon_arity(
    objectives: list,
) -> tuple[int, int]:
    """(goals con exactamente 1 icon, goals con ≥2 icons); solo activas."""
    n_one = 0
    n_multi = 0
    for obj in objectives:
        if obj.get("disabled"):
            continue
        if not str(obj.get("goal") or ""):
            continue
        n = len([i for i in (obj.get("icons") or []) if i])
        if n == 1:
            n_one += 1
        elif n >= 2:
            n_multi += 1
    return n_one, n_multi


def _build_n_icons_by_n_goals(icons_out: list[dict]) -> dict[str, int]:
    """Histograma: cuántos iconos tienen exactamente n goals activas (0, 1, 2, …)."""
    counts: dict[int, int] = defaultdict(int)
    for entry in icons_out:
        counts[int(entry.get("n_goals") or 0)] += 1
    return {str(k): counts[k] for k in sorted(counts)}


def export_icons() -> None:
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    objectives = data.get("objectives") or []
    by_icon, by_icon_disabled, no_icon, no_icon_disabled = _collect_icon_usage(
        objectives
    )
    used_icons = set(by_icon) | set(by_icon_disabled)
    official = fetch_official_smo_icons()
    all_icons = _resolve_all_icons(used_icons, official)
    icons_out, goals_with_icon, n_unused = _build_icon_entries(
        all_icons, by_icon, by_icon_disabled
    )
    non_smo_goals = _goals_with_non_smo_icon(by_icon)
    smo_only_goals = _goals_smo_only(by_icon)
    n_one_icon, n_multi_icon = _count_goals_by_icon_arity(objectives)
    n_goals = _count_active_goals(objectives)
    n_goals_no_icon = len(no_icon)
    n_icons_shared = sum(1 for e in icons_out if int(e.get("n_goals") or 0) > 1)
    n_icons_by_n_goals = _build_n_icons_by_n_goals(icons_out)
    n_icons_extra = 0
    if official is not None:
        n_icons_extra = sum(1 for ic in all_icons if ic not in set(official))

    if n_goals != len(goals_with_icon) + n_goals_no_icon:
        raise ValueError(
            f"n_goals={n_goals} != with_icon ({len(goals_with_icon)}) + "
            f"no_icon ({n_goals_no_icon})"
        )
    if len(smo_only_goals) + len(non_smo_goals) != len(goals_with_icon):
        raise ValueError(
            "n_goals_smo_only + n_goals_non_smo != n_goals_with_icon"
        )
    if sum(n_icons_by_n_goals.values()) != len(icons_out):
        raise ValueError("n_icons_by_n_goals no suma n_icons")
    hist_shared = sum(
        int(n) for k, n in n_icons_by_n_goals.items() if int(k) >= 2
    )
    if hist_shared != n_icons_shared:
        raise ValueError(
            f"n_icons_shared={n_icons_shared} != Σ n_icons_by_n_goals[≥2] "
            f"({hist_shared})"
        )

    counters: dict = {
        "n_icons": len(icons_out),
        "n_used": len(used_icons),
        "n_unused": n_unused,
        "n_icons_by_n_goals": n_icons_by_n_goals,
        "n_icons_shared": n_icons_shared,
        "n_goals": n_goals,
        "n_goals_no_icon": n_goals_no_icon,
        "n_goals_with_icon": len(goals_with_icon),
        "n_goals_one_icon": n_one_icon,
        "n_goals_multi_icon": n_multi_icon,
        "n_goals_smo_only": len(smo_only_goals),
        "n_goals_non_smo": len(non_smo_goals),
    }
    if official is not None:
        counters = {
            "n_icons": counters["n_icons"],
            "n_official": len(official),
            "n_icons_extra": n_icons_extra,
            **{k: counters[k] for k in counters if k != "n_icons"},
        }

    catalog: dict = {
        "_definition": (
            "Inventario completo de iconos SMO: icons[] mezcla usados en "
            "Combined y oficiales lockout aun sin goal (n_goals=0, ideas "
            "futuras). Fuente oficial: lockout.live/manifests/smo.json. "
            "orden = 1..N alfa por path. Una goal con varias icons cuenta "
            "en todas. Por icono: n_goals = goals activas que lo usan; "
            "shared=true si n_goals≥2. Range/progression → goals_referencia."
        ),
        "_note": (
            "Por icono: icon, orden, n_goals, shared, goals[]. "
            "n_disabled/goals_disabled si hay objectives desactivados. "
            "n_icons_by_n_goals[k] = iconos con exactamente k goals activas "
            "(Σ = n_icons; k≥2 → n_icons_shared). "
            "n_goals = activas en Combined; n_goals_no_icon = sin icons[]. "
            "n_goals_with_icon = activas con ≥1 icon; "
            "n_goals_one_icon + n_goals_multi_icon = n_goals_with_icon "
            "(cuántos icons[] lleva cada goal: 1 vs ≥2). "
            "n_goals_smo_only + n_goals_non_smo = n_goals_with_icon. "
            "n_official / n_used / n_unused / n_icons_extra = conteos de icons. "
            "no_icon = goals Combined sin icons[]."
        ),
        **counters,
    }
    if no_icon:
        catalog["no_icon"] = {
            "n_goals": len(no_icon),
            "goals": no_icon,
        }
    if no_icon_disabled:
        catalog["no_icon_disabled"] = {
            "n_goals": len(no_icon_disabled),
            "goals": no_icon_disabled,
        }
    catalog["icons"] = icons_out

    write_catalog_json(ICONS_OUT_JSON, catalog)
    print(
        f"Exportado: {ICONS_OUT_JSON.relative_to(ROOT)} "
        f"({len(icons_out)} icons, {len(used_icons)} used, "
        f"{n_unused} unused, {n_icons_shared} compartidos, "
        f"by_n_goals={n_icons_by_n_goals}, "
        f"goals={n_goals} one/multi/non_smo/smo_only="
        f"{n_one_icon}/{n_multi_icon}/{len(non_smo_goals)}/{len(smo_only_goals)})"
    )


# ---------------------------------------------------------------------------
# tooltips: inventario de tooltips unicos de Combined (para revision).
# ---------------------------------------------------------------------------

TOOLTIPS_OUT_JSON = CATALOG_DIR / "goal_tooltips.json"


def export_tooltips() -> None:
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    objectives = list(data.get("objectives") or [])

    counts: Counter[str] = Counter()
    n_goals = 0
    no_tooltip: list[str] = []

    for obj in objectives:
        goal = str(obj.get("goal") or "")
        if not goal:
            continue
        n_goals += 1
        tip = obj.get("tooltip")
        tip_s = str(tip).strip() if tip is not None else ""
        if not tip_s:
            no_tooltip.append(goal)
            continue
        counts[tip_s] += 1

    tips_out: list[dict] = [
        {"tooltip": tip, "n_goals": n}
        for tip, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    ]

    catalog: dict = {
        "_definition": (
            "Tooltips unicos de Combined (mismo texto → muchas goals). "
            "Solo tooltips[]; sin lista de goals. Editar en Combined y "
            "regenerar (export_combined_meta tooltips / regenerate_all)."
        ),
        "_note": (
            "Campos tooltips[]: tooltip, n_goals (cuantas goals lo reusan). "
            "n_unique / n_goals = conteos."
        ),
        "n_unique": len(tips_out),
        "n_goals": n_goals,
        "tooltips": tips_out,
    }
    if no_tooltip:
        catalog["no_tooltip"] = sorted(no_tooltip)

    write_catalog_json(TOOLTIPS_OUT_JSON, catalog)
    print(
        f"Exportado: {TOOLTIPS_OUT_JSON.relative_to(ROOT)} "
        f"({len(tips_out)} tooltips unicos / {n_goals} goals"
        f"{f', {len(no_tooltip)} sin tooltip' if no_tooltip else ''})"
    )


# ---------------------------------------------------------------------------
# remap: reasigna icons Combined: 1 goal → 1 icono unico cuando hay icono
# oficial coherente.
# ---------------------------------------------------------------------------

# goal → icon. Combined es fuente de verdad (edicion manual).
# Remap solo sugiere defaults; --remap NO pisa icons ya puestos en Combined.
# Regionals: purple*/regional* (no icono de la goal de lunas hermana).
# Multi-icon (8-Bit Regional, Sub-Area Regional, Switch Moons, …) no van aqui.
# Icons mushroom: no en rotaciones ni remap genérico (excepción: Mushroom Warp-Painting).
ICON_PURPLE_SAND = "smo/purplesand.webp"
GOAL_ICON_REMAP: dict[str, str] = {
    # Capturas / enemigos
    "{{X}} Goomba Moon[[s]]": "smo/moongoomba.webp",
    "{{X}} Snow Goomba Moons": "smo/moongoomba.webp",
    "{{X}} Paragoomba Moons": "smo/captureparagoomba.webp",
    "{{X}} Cascade Chain Chomp Moons": "smo/capturechainchomp.webp",
    "Capture Big Chain Chomp": "smo/capturebigchainchomp.webp",
    "{{X}} Bullet Bill Moons": "smo/capturebulletbill.webp",
    "{{X}} Sand Moe-Eye Moons": "smo/capturemoe-eye.webp",
    "{{X}} Glydon Moon[[s]]": "smo/captureglydon.webp",
    "{{X}} Sherm Moons": "smo/capturesherm.webp",
    "{{X}} Seaside Uproot Moons": "smo/captureuproot.webp",
    "Capture Boulder": "smo/captureboulder.webp",
    "Capture Poison Piranha Plant": "smo/capturepoisonpiranhaplant.webp",
    "{{X}} Cheep Cheep Moons": "smo/capturecheepcheep.webp",
    "{{X}} Lake Zipper Moons": "smo/capturezipper.webp",
    "{{X}} Seaside Gushen Moons": "smo/capturegushen.webp",
    "Capture Snow Cheep Cheep": "smo/capturesnowcheepcheep.webp",
    "{{X}} Luncheon Lava Bubble Moons": "smo/capturelavabubble.webp",
    "{{X}} Luncheon Fire Piranha Plant Moons": "smo/capturefirepiranhaplant.webp",
    "{{X}} Fire Bro Moon[[s]]": "smo/capturefirebro.webp",
    "{{X}} Hammer Bro Moons": "smo/capturehammerbro.webp",
    "{{X}} Luncheon Volbonan Moons": "smo/capturevolbonan.webp",
    "{{X}} Bowser's Pokio Moons": "smo/capturepokio.webp",
    "{{X}} Bowser's Stairface Ogre Moon[[s]]": "smo/moongroundpoundbowser.webp",
    "{{X}} Pokio Hole Moons": "smo/sticker11.webp",  # Bowser sticker; moonpokio ≈ capturepokio en lockout
    "Capture Chargin' Chuck": "smo/capturecharginchuck.webp",
    "{{X}} Moon Banzai Bill Moon[[s]]": "smo/capturebanzaibill.webp",
    "Moon Parabones Moon": "smo/captureparabones.webp",
    "Bowser Statue Moon": "smo/capturebowserstatue.webp",
    "{{X}} Lost Tropical Wiggler Moons": "smo/capturetropicalwiggler.webp",
    "{{X}} T-Rex Moons": "smo/capturetrex.webp",
    "{{X}} Spark Pylon Moons": "smo/capturepylon.webp",
    "{{X}} Mini Rocket Moons": "smo/subareamoonrocket.webp",
    "{{X}} Metro Manhole Moons": "smo/capturemanhole.webp",
    "{{X}} Metro Taxi Moons": "smo/capturetaxi.webp",
    "{{X}} Swinging Pole Moon[[s]]": "smo/capturepole.webp",
    "{{X}} Metro Motor Scooter Moon[[s]]": "smo/moonscooter.webp",
    "{{X}} Snow Shiverian Racer Moon[[s]]": "smo/captureshiverianracer.webp",
    "{{X}} Snow Ty-Foo Moons": "smo/capturetyfoo.webp",
    "{{X}} Lakitu-Fishing Moon[[s]]": "smo/moonfishing.webp",
    "{{X}} Poochy Moon[[s]]": "app-game-icons/sniffing-dog.webp",
    "{{X}} Dog Moon[[s]]": "smo/moondog.webp",
    "Capture {{X}} Binoculars": "smo/capturebinoculars.webp",
    "{{X}} Cactus/Tree Moons": "smo/cactustree.webp",
    "{{X}} Cap Frog Moons": "smo/capturefrog.webp",
    "{{X}} Flora Moons": "mkwo/fire_flower.webp",
    "{{X}} Metro RC Car Moons": "smo/moonrccar.webp",
    "{{X}} Bowser's Jizo Moons": "smo/moonjizo.webp",
    "{{X}} Moon Rocks": "smo/moonrock.webp",
    "{{X}} Seaside Komboo Moons": "smo/sticker9.webp",  # Seaside; no GP ni Gushen
    "Mushroom Warp-Painting Moon": "smo/moonpaintingmushroom.webp",
    "Metro City Hall Moon": "smo/sticker7.webp",  # Metro sticker (sin asset City Hall en CDN)
    "{{X}} Unique Captures": "smo/captures.webp",
    "{{X}} Cap Moons": "smo/mooncap.webp",
    "{{X}} Cascade Moons": "smo/mooncascade.webp",
    "{{X}} Lake Moons": "smo/moonlake.webp",
    "{{X}} Sand Moons": "smo/moonsand.webp",
    "{{X}} Wooded Moons": "smo/moonwooded.webp",
    "{{X}} Lost Moons": "smo/moonlost.webp",
    "{{X}} Metro Moons": "smo/moonmetro.webp",
    "{{X}} Snow Moons": "smo/moonsnow.webp",
    "{{X}} Seaside Moons": "smo/moonseaside.webp",
    "{{X}} Luncheon Moons": "smo/moonluncheon.webp",
    "{{X}} Ruined Moons": "smo/moonruined.webp",
    "{{X}} Bowser's Moons": "smo/moonbowser.webp",
    "{{X}} Moon Moons": "smo/moonmoon.webp",
    # Sub-areas
    "{{X}} Cap Sub-Area Moons": "smo/subareamooncap.webp",
    "{{X}} Cascade Sub-Area Moons": "smo/subareamooncascade.webp",
    "{{X}} Lake Sub-Area Moons": "smo/subareamoonlake.webp",
    "{{X}} Wooded Sub-Area Moons": "smo/subareamoonwooded.webp",
    "{{X}} Metro Sub-Area Moons": "smo/subareamoonmetro.webp",
    "{{X}} Snow Sub-Area Moons": "smo/subareamoonsnow.webp",
    "{{X}} Seaside Sub-Area Moons": "smo/subareamoonseaside.webp",
    "{{X}} Luncheon Sub-Area Moons": "smo/subareamoonluncheon.webp",
    "{{X}} Sand Sub-Area Moons": "smo/subareamoonsand.webp",
    "{{X}} Bowser's Sub-Area Moons": "smo/subareamoonbowser.webp",
    # 8-bit / pixels
    "{{X}} Pixel Luigis": "smo/pixelluigi.webp",
    "Metro Festival Moon": "smo/moonpauline.webp",
    # Seeds / flora (plantedseed{reino} no: goals cruzan reinos)
    "{{X}} Bloom Flower Moon[[s]]": "smo/moonflowerbloom.webp",
    "{{X}} Wedding Moons": "smo/heartflowerbloom.webp",
    "{{X}} Wooded Flower Road Moons": "mkwo/flower_cup.webp",
    "{{X}} Nature Moons": "smo/souvenir5.webp",
    "{{X}} Seeds Planted": "smo/plantedseed.webp",
    "{{X}} Seed Moon (No Time Travel)": "smo/moonseed.webp",
    "{{X}} Special Seed Moon[[s]]": "smo/moonseed.webp",
    "{{X}} Rocket Flower Moons": "dkbananza/banana_bloomintone.webp",
    "Purchase {{X}} Costume Sets": "smo/outfits.webp",
    "Purchase {{X}} Hats": "smo/hats.webp",
    # Chests
    "{{X}} Cage Moon[[s]]": "smo/mooncage.webp",
    # GP / lurker
    "{{X}} Ground Pound Moons": "smo/moongroundpound.webp",
    "{{X}} Lurker/Rumble Moon[[s]]": "smo/moonenemydefeat.webp",
    "{{X}} Critter Moon[[s]]": "smo/lifeupgoomba.webp",
    "Activate {{X}} Ground-Pound Switches": "smgalaxy/groundpound_switch.webp",
    "Activate {{X}} P-Switches": "mkwo/p_switch.webp",
    # Cap / Cappy (hats.webp = Purchase Hats)
    "{{X}} Cappy Moons": "smo/moonhatspin.webp",
    "{{X}} Mario Moons": "smo/moonmatch2.webp",
    "Save Cappy From Klepto": "sm64/klepto_ssl.webp",
    # Bosses / story / refights
    "Defeat Bowser in Cloud Kingdom": "smo/refightbowser.webp",
    "Defeat Madame Broode in Moon Kingdom": "smo/broodals.webp",
    "Defeat Ruined Dragon": "smo/refightdragon.webp",
    "{{X}} Wooded Story Moons": "smo/storywooded.webp",
    "{{X}} Bowser's Story Moons": "smo/storybowser.webp",
    "{{X}} Roulette Tower Moons": "smo/subareamoonruined.webp",
    # Temas por reino
    "{{X}} Metro Night Moons": "smo/moondark.webp",
    "{{X}} Metro Girder Moon[[s]]": "smo/kingdommetro.webp",
    "{{X}} Metro Trash Moon[[s]]": "app-iso/trash-can.webp",
    "{{X}} Snow Shiveria Moons": "smo/moonshiveria.webp",
    "{{X}} Snow Overworld Moons": "smo/kingdomsnow.webp",
    "{{X}} Snow Bitefrost Moons": "smo/moongroundpoundsnow.webp",
    "{{X}} Deep Woods Regional Coins": "smo/purpledeepwoods.webp",
    "{{X}} Snow Shiveria Regional Coins": "smo/purpleshiveria.webp",
    "{{X}} Snow Overworld Regional Coins": "smo/purplesnow.webp",
    "{{X}} Cascade Chasm Lifts Moons": "totk/chasm.webp",
    "{{X}} Sand Ice Moon[[s]]": "smo/kingdomsnow.webp",
    "{{X}} Sand Ice Regional Coins": ICON_PURPLE_SAND,
    "{{X}} Sand Tostarena Moons": "smo/sticker3.webp",
    "{{X}} Sand Tostarena Regional Coins": ICON_PURPLE_SAND,
    "{{X}} Sand Ruins Moons": "smo/refightknucklotec.webp",
    "{{X}} Sand Ruins Regional Coins": ICON_PURPLE_SAND,
    "{{X}} Sand Oasis Moons": "smo/souvenir6.webp",
    "{{X}} Sand Pyramid Moons": "smo/kingdomsand.webp",
    "{{X}} Sand Jaxi Regional Coins": ICON_PURPLE_SAND,
    # Totales: moontotal ↔ purpletotal (como Default/Short/Long).
    "{{X}} Total Regional Coins": "smo/purpletotal.webp",
    # Sub-Area Regional: rotación multi-icono en Combined (sin mushroom).
    "{{X}} Sand Bird Moons": "smo/moonbird.webp",
    "{{X}} Fauna Moons": "app-game-icons/paw-print.webp",
    "{{X}} Ledge Grab Moons": "app-game-icons/grab.webp",
    "{{X}} Dorrie Moon[[s]]": "smo/souvenir4.webp",
    "{{X}} Lost Butterfly Moons": "smo/sticker6.webp",  # Lost sticker (sin asset Butterfly Mobile)
    "{{X}} Lost Trapeetle Moons": "smo/kingdomlost.webp",
    "{{X}} Seaside Maw-Ray Moon[[s]]": "smgalaxy/kingfin.webp",
    "{{X}} Wooded Pipe Moons": "smo/sticker17.webp",  # Pipe Sticker (Mushroom postgame)
    "{{X}} Luncheon Lantern Moon[[s]]": "smo/moonlantern.webp",
    "{{X}} Luncheon Golden Turnip Moon[[s]]": "smo/moonturnip.webp",
    "{{X}} NPC Moons": "smo/moonhinttoad.webp",
    "{{X}} Tourist Moon[[s]]": "smo/moonbonneter.webp",  # NPC; no moontourist (=taxi) ni mooncapturemeet (=meat)
    "{{X}} Koopa Trace-Walking Moon[[s]]": "smo/moonwalking.webp",
    "Look at {{X}} Hint-Arts": "smo/lookhintart.webp",
    # Checkpoints aggregate
    "{{X}} Total Checkpoints": "smo/checkpointnone.webp",
    "All Checkpoints in {{X}} Kingdoms": "smo/checkpointall.webp",
    # Familias sin variante / shop rotating (souvenir/sticker tambien en {{X}} Souvenirs/Stickers)
    "Call Jaxi from {{X}} Stand[[s]]": "smo/jaxicall.webp",
    "{{X}} Sand Jaxi Moons": "smo/souvenir3.webp",  # slot Sand Crazy Cap (Jaxi)
    "Correct Wooded Sphynx Question": ICON_SPHYNX_QUESTIONS,
    "Correct Moon Sphynx Question": ICON_SPHYNX_QUESTIONS,
    "{{X}} Sphynx Moons": ICON_SPHYNX_QUESTIONS,
    "{{X}} Timer Challenge Moons": "smo/moontimer.webp",
    "{{X}} Hidden Timer Moon[[s]]": "smo/moontimer.webp",
    "Activate {{X}} Levers": "smgalaxy/lever.webp",
    "{{X}} Key Moon[[s]]": "smo/moonkey.webp",
    "{{X}} Treasure Chest Moons": "smo/moonchest.webp",
    "{{X}} Traped Chest Moon[[s]]": "totk/chestlock.webp",
    "{{X}} Boss Fights": "smo/bosses.webp",
    "{{X}} Kingdom Boss Fight[[s]]": "smo/bosses.webp",
    # Warp-paintings por reino (hay icono moonpainting{kingdom})
    "{{X}} Warp-Painting Moons": "smo/moonpainting.webp",
    "Cascade Warp-Painting Moon": "smo/moonpaintingcascade.webp",
    "Lake Warp-Painting Moon": "smo/moonpaintinglake.webp",
    "Luncheon Warp-Painting Moon": "smo/moonpaintingluncheon.webp",
    "Metro Warp-Painting Moon": "smo/moonpaintingmetro.webp",
    "Sand Warp-Painting Moon": "smo/moonpaintingsand.webp",
    "Wooded Warp-Painting Moon": "smo/moonpaintingwooded.webp",
}


def fetch_official_icons() -> set[str]:
    req = urllib.request.Request(
        "https://lockout.live/manifests/smo.json",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    data = json.loads(urllib.request.urlopen(req, timeout=60).read())
    return {f"smo/{n}" for n in data.get("images") or []}


def simulate_icons(obj: dict) -> list[str]:
    goal = str(obj.get("goal") or "")
    if goal in GOAL_ICON_REMAP:
        return [GOAL_ICON_REMAP[goal]]
    return list(obj.get("icons") or [])


def _validate_remap(
    official: set[str], goals_in_combined: set[str]
) -> int | None:
    """None = OK; 1 = icons no oficiales."""
    bad = sorted({ic for ic in GOAL_ICON_REMAP.values() if ic not in official})
    if bad:
        print("ERROR: icons no oficiales:")
        for i in bad:
            print(" ", i)
        return 1
    unknown = sorted(g for g in GOAL_ICON_REMAP if g not in goals_in_combined)
    if unknown:
        print("WARN: goals del remap ausentes en Combined:")
        for g in unknown:
            print(" ", g)
    return None


def _collect_remap_changes(
    objectives: list, *, apply: bool
) -> list[tuple[str, list[str], list[str]]]:
    changes: list[tuple[str, list[str], list[str]]] = []
    for obj in objectives:
        goal = str(obj.get("goal") or "")
        if goal not in GOAL_ICON_REMAP:
            continue
        old = list(obj.get("icons") or [])
        if old:
            continue
        new = [GOAL_ICON_REMAP[goal]]
        if old == new:
            continue
        changes.append((goal, old, new))
        if apply:
            obj["icons"] = new
    return changes


def _icons_by_goal_after_remap(
    objectives: list, *, apply: bool
) -> dict[str, list[str]]:
    by_icon: dict[str, list[str]] = defaultdict(list)
    for obj in objectives:
        if obj.get("disabled"):
            continue
        goal = str(obj.get("goal") or "")
        icons = simulate_icons(obj) if not apply else (obj.get("icons") or [])
        for i in icons:
            by_icon[str(i)].append(goal)
    return by_icon


def _print_shared_icons(by_icon: dict[str, list[str]]) -> None:
    shared = {i: g for i, g in by_icon.items() if len(g) > 1}
    print(f"\nResultado: {len(by_icon)} icons unicos, {len(shared)} compartidos")
    print(f"Goals en iconos compartidos: {sum(len(g) for g in shared.values())}")
    print("\nCompartidos restantes:")
    for i, g in sorted(shared.items(), key=lambda x: (-len(x[1]), x[0])):
        print(f"  {i} ({len(g)})")
        for goal in g:
            print(f"    - {goal}")


def remap_icons(*, apply: bool) -> int:
    official = fetch_official_icons()
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    goals_in_combined = {
        str(o.get("goal") or "") for o in data.get("objectives") or []
    }
    err = _validate_remap(official, goals_in_combined)
    if err is not None:
        return err

    changes = _collect_remap_changes(data.get("objectives") or [], apply=apply)
    print(f"Cambios: {len(changes)}")
    for goal, old, new in changes:
        print(f"  {goal}\n    {old} → {new}")

    by_icon = _icons_by_goal_after_remap(
        data.get("objectives") or [], apply=apply
    )
    _print_shared_icons(by_icon)

    if apply:
        path = stamp_combined_filename_today()
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"\nEscrito: {path.relative_to(ROOT)}")
        export_icons()
        return 0

    print("\n(dry-run; pasa --apply para escribir)")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        default="all",
        choices=["lineas", "icons", "tooltips", "all"],
        help="Export a generar (default: all = lineas+icons+tooltips).",
    )
    parser.add_argument(
        "--remap", action="store_true", help="Reasigna icons unicos (GOAL_ICON_REMAP)."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Con --remap: escribe Combined y regenera goal_icons.json.",
    )
    args = parser.parse_args()

    if args.remap:
        return remap_icons(apply=args.apply)

    if args.command == "lineas":
        export_lineas()
    elif args.command == "icons":
        export_icons()
    elif args.command == "tooltips":
        export_tooltips()
    else:
        export_lineas()
        export_icons()
        export_tooltips()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
