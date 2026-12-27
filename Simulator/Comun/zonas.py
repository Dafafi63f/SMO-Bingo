"""Zonas de progression Lockout (Early / Mid / Late / Endgame).

Ventanas ``ZONAS``: solapes estilo wiki (para ``zona_cubre`` / ranges).

Mezcla por set (simulador): transición eee → … → nnn en 10 recetas
(≈3 sets cada una; lockout también ~3, con esta escala completa).
"""

from __future__ import annotations

from propia_cache import registrar_modulo

registrar_modulo(__file__)

# Intervalos [lo, hi) en progreso 0–1. Solapes intencionados (wiki board-gen).
ZONAS: dict[str, tuple[float, float]] = {
    "e": (0.0, 0.40),
    "m": (0.20, 0.60),
    "l": (0.40, 0.80),
    "n": (0.60, 1.00),
}

LETRAS_VALIDAS = frozenset(ZONAS)

# 10 recetas × 3 sets = 30. Step 1 = eee, step 30 = nnn.
PASO_MEZCLA_SETS = 3
SETS_FRESCOS = 30

_RECETAS_MEZCLA: tuple[tuple[str, str, str], ...] = (
    ("e", "e", "e"),  # sets 1–3
    ("e", "e", "m"),  # 4–6
    ("e", "m", "m"),  # 7–9
    ("e", "m", "l"),  # 10–12
    ("m", "m", "l"),  # 13–15
    ("m", "l", "l"),  # 16–18
    ("m", "l", "n"),  # 19–21
    ("l", "l", "n"),  # 22–24
    ("l", "n", "n"),  # 25–27
    ("n", "n", "n"),  # 28–30
)


def progreso_posicion(indice: int, total: int) -> float:
    """Progreso 0–1 de una celda Rush (secuencia inicio→fin)."""
    if total <= 1:
        return 0.0
    return indice / (total - 1)


def zona_cubre(letras: list[str] | tuple[str, ...], progreso: float) -> bool:
    """True si alguna zona del objetivo incluye el progreso de la posición."""
    if not letras:
        return True
    # El último punto del tablero (progreso == 1) debe entrar en Endgame.
    p = min(progreso, 0.999999) if progreso < 1.0 else 0.999999
    for letra in letras:
        lo, hi = ZONAS.get(letra, (0.0, 1.0))
        if lo <= p < hi:
            return True
    return False


def es_exclusiva_early(progreso: float) -> bool:
    return progreso < ZONAS["m"][0]


def es_exclusiva_endgame(progreso: float) -> bool:
    return progreso >= ZONAS["l"][1]


def receta_mezcla(indice_set: int) -> tuple[str, str, str]:
    """Letras objetivo del set fresco (sin barajar)."""
    if indice_set < 0:
        return _RECETAS_MEZCLA[0]
    bloque = indice_set // PASO_MEZCLA_SETS
    if bloque >= len(_RECETAS_MEZCLA):
        return _RECETAS_MEZCLA[-1]
    return _RECETAS_MEZCLA[bloque]


def es_bloque_solo_early(indice_set: int) -> bool:
    """Primer bloque de mezcla: 3e (sin m/l/n)."""
    return 0 <= indice_set < PASO_MEZCLA_SETS


def es_receta_monoletra(indice_set: int) -> bool:
    """True si el set es eee o nnn (las tres letras iguales)."""
    r = receta_mezcla(indice_set)
    return r[0] == r[1] == r[2]


def es_bloque_endgame_sets(
    indice_set: int, *, sets_frescos: int = SETS_FRESCOS
) -> bool:
    """Sets cuya receta es nnn (cierre del tablero fresco)."""
    del sets_frescos  # API estable; la receta ya ancla el final.
    return receta_mezcla(indice_set) == ("n", "n", "n")


def plan_letras_tablero(
    rng,
    *,
    sets_frescos: int = SETS_FRESCOS,
) -> list[str]:
    """Una letra por celda (90): receta por set, slots barajados dentro del set."""
    out: list[str] = []
    for s in range(sets_frescos):
        letras = list(receta_mezcla(s))
        rng.shuffle(letras)
        out.extend(letras)
    return out
