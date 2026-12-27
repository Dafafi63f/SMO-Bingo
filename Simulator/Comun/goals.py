"""Carga del Combined (objetivos Lockout) para el simulador."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def _raiz_repo() -> Path:
    return Path(__file__).resolve().parents[2]


def ruta_combined_por_defecto() -> Path:
    bingos = _raiz_repo() / "Bingos"
    candidatos = sorted(bingos.glob("Super Mario Odyssey-Combined-*.json"))
    if not candidatos:
        raise FileNotFoundError(f"No hay Combined en {bingos}")
    return candidatos[-1]


@dataclass(frozen=True)
class Objetivo:
    """Plantilla de objetivo del set (antes de instanciar range)."""

    id: int
    goal: str
    range: tuple[int, ...] = ()
    individual_limit: int = 1
    board_categories: tuple[str, ...] = ()
    progression: tuple[str, ...] = ()
    progressive_ranges: bool = False
    weighting: int = 100
    tag: str | None = None
    tooltip: str | None = None
    disabled: bool = False

    def texto_con(self, valor: int | None) -> str:
        if valor is None or "{{X}}" not in self.goal:
            return self.goal.replace("[[s]]", "s").replace("[[S]]", "S")
        plural = "s" if valor != 1 else ""
        texto = self.goal.replace("{{X}}", str(valor))
        return texto.replace("[[s]]", plural).replace("[[S]]", plural.upper())


@dataclass
class SetCombined:
    game_name: str
    set_name: str
    path: Path
    objectives: list[Objetivo] = field(default_factory=list)
    board_limits_pct: dict[str, int] = field(default_factory=dict)


def cargar_combined(path: Path | None = None) -> SetCombined:
    ruta = path or ruta_combined_por_defecto()
    data = json.loads(ruta.read_text(encoding="utf-8"))
    objetivos: list[Objetivo] = []
    for i, raw in enumerate(data.get("objectives") or []):
        if not isinstance(raw, dict):
            continue
        rango = tuple(int(x) for x in (raw.get("range") or []))
        prog = tuple(str(x) for x in (raw.get("progression") or []))
        cats = tuple(str(x) for x in (raw.get("board_categories") or []))
        lim = int(raw.get("individual_limit") or 1)
        if rango:
            lim = max(1, min(lim, len(rango)))
        else:
            lim = 1
        objetivos.append(
            Objetivo(
                id=i,
                goal=str(raw.get("goal") or ""),
                range=rango,
                individual_limit=lim,
                board_categories=cats,
                progression=prog,
                progressive_ranges=bool(raw.get("progressive_ranges")),
                weighting=int(raw.get("weighting") or 100),
                tag=(str(raw["tag"]) if raw.get("tag") else None),
                tooltip=(str(raw["tooltip"]) if raw.get("tooltip") else None),
                disabled=bool(raw.get("disabled")),
            )
        )
    limits = data.get("limits") or {}
    board = {str(k): int(v) for k, v in (limits.get("board") or {}).items()}
    return SetCombined(
        game_name=str(data.get("game_name") or "Super Mario Odyssey"),
        set_name=str(data.get("set_name") or ruta.stem),
        path=ruta,
        objectives=objetivos,
        board_limits_pct=board,
    )
