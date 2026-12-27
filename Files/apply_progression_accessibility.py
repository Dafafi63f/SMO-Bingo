"""Ajusta progression/range del Combined para Rush/Ascend/Summit.

Lockout schema: progression = zonas unicas e/m/l/n (sin repetidos).
No se alinea a len(range). ``progressive_ranges`` solo con
``individual_limit`` 2 (range ≥3): fuerza umbrales ascendentes si
salen 2 copias (anti-gratis alto→bajo). Con 1 sola copia el flag no
aplica (el umbral se elige al azar del range). Con 2+ progression y
sin PR, el simulador reparte umbral↔zona por índice.

Con lunas (grupo bingo mas especifico):
  Cada luna aporta la zona de su reino. Un solo reino → progression de frontera
    (solo e | e+m | m+l | l+n | n; sin m/l sueltos → puente continuo).
  Multireino → zonas naturales cubiertas (sin forzar mas).

len(range) NO determina cuantas progression hay: cuenta las zonas e/m/l/n
con ≥1 reino en el pool de la goal. Ej.: Broodal Fights range [x,y,z] pero
las 4 zonas → progression e,m,l,n. Activate Levers solo e+m → [e,m]
aunque range tenga 4 umbrales (progressive_ranges reparte umbrales en esas zonas).

Regla de producto (totales / moontype multi-reino):
  Totales y agregados (Total Moons, All … Kingdoms, Large/Small Regional, …)
  → siempre e,m,l,n.
  Moontype (u otros pools) con reinos en las 4 zonas naturales → e,m,l,n,
  independiente de len(range), salvo si el min(range) no cabe en Early
  (Blocks / Hint-Arts / contador Warp-Painting → m,l,n). Si solo cubren
  2–3 zonas, progression = esas.
  Prefijo de reino / puente frontera → 1–2 zonas (no forzar emln).
  Puente 2 zonas: base→1ª; mid_story/world_peace/revisit→2ª (kingdom+disponibilidad
  del pool). Multi-Moon[[s]] cuenta 1/objetivo (no odyssey_units) al repartir umbrales.
  Overrides puntuales (Tourist, Minigame, Seeds, Warp-Painting, Lake Hint Art, …) ganan.
  Tras el pase principal: {{X}} Foo Regional Coins hereda progression de
  {{X}} Foo Moons / Moon[[s]] (salvo override; p. ej. Sand Jaxi/Ruins Regional=e).

Goals fijas (range de 1 valor) + puente 2+ zonas son validas e intencionales;
no colapsar progression. Restricciones lockout + patron puente:
  Bingos/README.md («Restricciones al crear una goal» / «Range vs progression»).

Goals con lunas, 2 zonas naturales y 2+ reinos: range = acumulado por reino
(orden historia), un umbral por reino.
  Dorrie (lake×1 + seaside×2): [1, 2, 3]
  Tres reinos (1+1+1) en 2 zonas: [1, 2, 3]

Sin lunas: reinos por lista curada / nombre / board / captura → misma logica.

Usage:
  python apply_progression_accessibility.py
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

from catalog_lib import (
    GLOBAL_AGGREGATE_GOALS,
    JSON_PATH,
    KINGDOM_COLUMNS,
    KINGDOM_GOAL_PREFIXES,
    ZONE_ORDER,
    _CLOUD_KINGDOM,
    clear_runtime_caches,
    load_combined_objectives_by_goal,
    load_meta,
    normalize_bingo_groups_file,
    parse_kingdom_prefixed_goal,
    stamp_combined_filename_today,
)
from export_capturas_lunas import CAPTURE_LIST

from propia_cache import registrar_modulo

registrar_modulo(__file__)

FULL_ZONE_PROGRESSION = list(ZONE_ORDER)  # e, m, l, n

GOAL_CAPPY_MOONS = "{{X}} Cappy Moons"
GOAL_MARIO_MOONS = "{{X}} Mario Moons"
GOAL_TOURIST_MOONS = "{{X}} Tourist Moon[[s]]"
GOAL_MINIGAME_MOONS = "{{X}} Minigame Moons"
GOAL_FIRE_BRO_MOONS = "{{X}} Fire Bro Moon[[s]]"
REGIONAL_COINS_SUFFIX = " Regional Coins"

GLOBAL_FROM_MID: frozenset[str] = frozenset(
    {
        "{{X}} Total Moons",
        "{{X}} Boss Fights",
        "{{X}} Kingdom Boss Fight[[s]]",
    }
)

GLOBAL_FROM_CAP: frozenset[str] = frozenset(
    {
        "{{X}} Sub-Area Moons",
        "{{X}} Ground Pound Moons",
        "{{X}} Treasure Chest Moons",
        "{{X}} Timer Challenge Moons",
        "{{X}} Music Note Moons",
        "{{X}} Moon Shard Moons",
        GOAL_CAPPY_MOONS,
        GOAL_MARIO_MOONS,
        "{{X}} Capture Moons",
        "{{X}} Captain Toad Moons",
        "{{X}} Shop Moons",
        "{{X}} Talkatoos",
        "{{X}} Moon Rocks",
        "{{X}} Total Regional Coins",
        "{{X}} Total Checkpoints",
        "{{X}} Total Story Moons",
        "{{X}} Total Multi-Moons",
        "{{X}} Unique Life Up Hearts",
        "{{X}} Souvenirs",
        "{{X}} Stickers",
        "{{X}} NPC Moons",
        GOAL_TOURIST_MOONS,
        GOAL_MINIGAME_MOONS,
        "{{X}} Warp-Painting Moons",
        "{{X}} Outfit Door Moons",
        "{{X}} Seed Moon (No Time Travel)",
        "{{X}} Seeds Planted",
        "{{X}} Broodal Fights",
        "{{X}} Unique Captures",
        "Capture {{X}} Binoculars",
        "Look at {{X}} Hint-Arts",
        "Purchase {{X}} Costume Sets",
        "Purchase {{X}} Hats",
        "All Checkpoints in {{X}} Kingdoms",
        "All Multi-Moons in {{X}} Kingdoms",
        "All Regional Coins in {{X}} Large Kingdom",
        "All Regional Coins in {{X}} Small Kingdom[[s]]",
    }
)

# Ranges curados: no recalcular con acumulado por reino (pools grandes).
RANGE_PRESERVE: dict[str, list[int]] = {
    GOAL_TOURIST_MOONS: [1, 2, 3, 4],
    "{{X}} Total Multi-Moons": [3, 6, 9, 12],
    "{{X}} Bullet Bill Moons": [2, 4],
    "{{X}} Cheep Cheep Moons": [2, 4, 6],
    "{{X}} Critter Moon[[s]]": [1, 2],
    "{{X}} Dorrie Moon[[s]]": [1, 2, 3],
    "{{X}} Rabbit Chase Moon[[s]]": [1, 3, 5],
    "{{X}} Rocket Flower Moons": [2, 4, 6],
    "{{X}} Sand Bird Moons": [2, 3],
    "{{X}} Sand Jaxi Moons": [2, 4, 6],
    "{{X}} Sand Oasis Moons": [3, 6],
    "{{X}} Sand Ruins Moons": [4, 6, 8, 10],
    GOAL_MINIGAME_MOONS: [2, 4, 6, 8],
    "{{X}} Seaside Gushen Moons": [2, 4, 6],
    "{{X}} Seaside Komboo Moons": [2, 4],
    GOAL_FIRE_BRO_MOONS: [1, 2],
    "{{X}} Hammer Bro Moons": [2, 3],
    "{{X}} Luncheon Fire Piranha Plant Moons": [2, 3],
    "{{X}} Luncheon Lantern Moon[[s]]": [1, 2, 3],
    "{{X}} Luncheon Lava Bubble Moons": [2, 3],
    GOAL_MARIO_MOONS: [3, 6, 9, 12],
    GOAL_CAPPY_MOONS: [3, 6, 9, 12],
    "{{X}} Bowser's Pokio Moons": [2, 4],
    "{{X}} Shiny Rock Moon[[s]]": [1, 2, 3, 4],
    "{{X}} Spark Pylon Moons": [2, 4],
    "{{X}} Moon Banzai Bill Moon[[s]]": [1, 2],
    "{{X}} Bowser's Stairface Ogre Moon[[s]]": [1, 2, 3],
    "{{X}} Lurker/Rumble Moon[[s]]": [1, 2, 3, 4],
    "{{X}} Sand Ground Pound Moons": [2, 4, 6],
    "{{X}} Sherm Moons": [2, 4, 6],
    "{{X}} Snow Shiveria Moons": [4, 8, 12],
    "{{X}} Snow Overworld Moons": [4, 8, 12],
    "{{X}} Metro Night Moons": [2, 4, 6],  # 5 noche base + #51 pintura
    # Talkatoos: 1/reino; early máx. Cap+Cascade+Sand → 3.
    "{{X}} Talkatoos": [3, 5, 7, 9],
    # Lista curada (Lake≈gratis en 2); no acumulado [1,2,3] por reinos.
    "Activate {{X}} P-Switches": [2, 3, 4],
    "Activate {{X}} Levers": [2, 3, 4],
    "Activate {{X}} Ground-Pound Switches": [2, 3, 4],
}

PROGRESSION_OVERRIDES: dict[str, list[str]] = {
    # Estaciones: cap0+cascade0 (postgame) sand3 lake1 wooded2 lost1 metro1 snow0
    # seaside≥3 luncheon1 bowser1 moon1 → techos 4/8/12/14 → rango [3,6,9,12]
    "Capture {{X}} Binoculars": ["e", "m", "l", "n"],
    # Warp paintings: progression = reino de ENTRADA (outbound), no destino.
    # Cadena fija: Sand→Metro, Lake/Wooded→Sand|Luncheon, Snow/Seaside→Cascade,
    # Metro|Snow/Seaside→Lake|Wooded, Luncheon→Mushroom.
    # Sin m/l sueltos: puente adyacente (e,m / m,l / l,n).
    # Metro WP: cuenta en Night → individuales lost/m (entrada Sand = Mid).
    "Metro Warp-Painting Moon": ["m"],
    # Entrada desde Lake/Wooded → Mid (no Early: al principio solo Cap/Cascade/Sand).
    "Sand Warp-Painting Moon": ["m"],
    "Luncheon Warp-Painting Moon": ["m"],
    "Cascade Warp-Painting Moon": ["l", "n"],  # entra desde Snow/Seaside
    # Lake/Wooded: pintura en Metro día (l) o Snow/Seaside (l,n) — no Mid.
    # (Metro borde es solo Late; Pest/noche no es la entrada a estas pinturas.)
    "Lake Warp-Painting Moon": ["l", "n"],
    "Wooded Warp-Painting Moon": ["l", "n"],
    "Mushroom Warp-Painting Moon": ["l"],  # entra desde Luncheon; luna base → l
    # Techos: e=1 (solo Lake base) m=3 l=6 n=7 → rango [2,3,4] desde Mid.
    "{{X}} Warp-Painting Moons": ["m", "l", "n"],
    # Multireino a pie: todas las zonas aunque falten lunas en alguna (puente Rush).
    GOAL_MARIO_MOONS: ["e", "m", "l", "n"],
    GOAL_CAPPY_MOONS: ["e", "m", "l", "n"],
    # Turista: solo Late/Night (l,n), sin e/m del reino (cascade≠e).
    GOAL_TOURIST_MOONS: ["l", "n"],
    # key: sand WP (m) + lake base (m) + lost (m) + metro WP (l) + luncheon/bowser/moon (n).
    # Primera llave nunca Early (Sand TC2 = world_peace; Lake Unzip = base Mid).
    "{{X}} Key Moon[[s]]": ["m", "l", "n"],
    # Mirar Hint-Arts: primeras en Lake/Wooded → sin Early (min 2).
    "Look at {{X}} Hint-Arts": ["m", "l", "n"],
    # Hint Art de Lake: world_peace → Mid.
    "Lake Hint Art Moon": ["m"],
    # Seaside/Snow Hint Art: luna base → Late (no Night del puente l,n).
    "Seaside Hint Art Moon": ["l"],
    "Snow Hint Art Moon": ["l"],
    # Seeds: NTT = plaza Sand (fijo 1); solo Early.
    # Seeds Planted: sand/e + metro/l + seaside (prefijo) → e,l.
    "{{X}} Seed Moon (No Time Travel)": ["e"],
    "{{X}} Seeds Planted": ["e", "l"],
    # Pixels 8-bit (no Power Moons). Cat Mario/Peach: 2/reino excl. Cloud/Ruined
    # → techos e/m/l/n = 6/12/18/24 → rango [3,6,9,12].
    # Pixel Luigis: coin Hint Art; sin Cloud/Snow/Ruined Toad/Mushroom → 15 total.
    "{{X}} Pixel Cat Marios/Peaches": ["e", "m", "l", "n"],
    "{{X}} Pixel Luigis": ["e", "m", "l", "n"],
    # Story events (no Moon Get de story_moon group).
    # Metro noche: tramo post-Wooded con Lost / Cloud (no Metro día l,n).
    # Pool solo base → Mid (no partir a Late).
    "{{X}} Metro Night Moons": ["m"],
    "{{X}} Metro Girder Moon[[s]]": ["m"],  # range [1,2,3] ⊆ noche (#8–#10)
    "Metro Shop Moon": ["m"],  # #27 noche
    "Metro City Hall Moon": ["m"],  # #34 City Hall Lost & Found (noche)
    "Metro Moon Rock": ["m"],  # base al llegar; bucket lost (noche)
    # 1 = Pest (noche); 2 = +Festival (día). Puente Mid↔Late.
    "{{X}} Metro Multi-Moon[[s]]": ["m", "l"],
    # Checkpoints Metro: 3/5 night lost/m; 7/9 día metro/l.
    "{{X}} Metro Checkpoints": ["m", "l"],
    "Correct Wooded Sphynx Question": ["m"],
    "Correct Moon Sphynx Question": ["n"],
    "Defeat Bowser in Cloud Kingdom": ["m"],
    "Defeat Madame Broode in Moon Kingdom": ["n"],
    "Defeat Ruined Dragon": ["n"],
    # Lost: boss Cappy; no abrir Early.
    "Save Cappy From Klepto": ["m"],
    # Totales / pools multi-reino que tocan las 4 zonas → siempre emln
    # (da igual len(range)); weighting ~40. No restringir a e,m.
    "All Regional Coins in {{X}} Small Kingdom[[s]]": ["e", "m", "l", "n"],
    # --- Multi-reino / curados: compacto desde individuales (avail→borde) ---
    "{{X}} Beanstalk Moons": ["m", "n"],
    "{{X}} Cactus/Tree Moons": ["e"],
    "{{X}} Cage Moon[[s]]": ["m"],
    "{{X}} Cheep Cheep Moons": ["m", "l"],
    # Critter: sand#49 wp + lost#5 base → Mid (cascade Burrbo → T-Rex; lost#6 fuera).
    "{{X}} Critter Moon[[s]]": ["m"],
    "{{X}} Destructible Block Moon[[s]]": ["e", "m"],
    "{{X}} Dog Moon[[s]]": ["m", "n"],
    "{{X}} Dorrie Moon[[s]]": ["m", "l", "n"],
    GOAL_FIRE_BRO_MOONS: ["m", "l"],
    # Glydon: wooded/m + lost→l (puente) + seaside/n; range [1,2,3].
    "{{X}} Glydon Moon[[s]]": ["m", "l", "n"],
    # Goomba: Cap/Cascade sin captura; Sand #48 mid_story + #35 world_peace → sin Early.
    "{{X}} Goomba Moon[[s]]": ["m", "l", "n"],
    "{{X}} Ground Pound Moons": ["m", "l"],
    "{{X}} Hidden Timer Moon[[s]]": ["e", "l"],
    # Checkpoints Wooded: Mid (no Early; al principio solo Cap/Cascade/Sand).
    "{{X}} Wooded Checkpoints": ["m"],
    # Checkpoints Luncheon: 2–4 base→l; 6–8 Peak Climb mid→n.
    "{{X}} Luncheon Checkpoints": ["l", "n"],
    "{{X}} Koopa Trace-Walking Moon[[s]]": ["e", "n"],
    "{{X}} Lurker/Rumble Moon[[s]]": ["e", "m", "l"],
    "{{X}} Mini Rocket Moons": ["m", "l"],
    "{{X}} NPC Moons": ["m", "l", "n"],
    "{{X}} Puzzle Moon[[s]]": ["m", "n"],
    # Ice Cave 4 purple (base/e) + templo 7 (mid/m); umbrales 4/8/11 → e,m.
    "{{X}} Sand Ice Regional Coins": ["e", "m"],
    # Jaxi / Ruins purple: accesibles en base (no dependen de wp).
    "{{X}} Sand Jaxi Regional Coins": ["e"],
    "{{X}} Sand Ruins Regional Coins": ["e"],
    # Totales Sand: mismo Early que Sand Moons (también vía sync sibling;
    # override por si el sync no aplica).
    "{{X}} Sand Regional Coins": ["e"],
    "{{X}} Shiny Rock Moon[[s]]": ["e", "n"],
    "{{X}} Slots Moon[[s]]": ["e", "l"],
    # Snow Sub-Area: 2 base→l; 4+ (wp)→n. Mitad l/l/n/n deja thr4 en l;
    # individuales iguala lockout→prog si queda invertido.
    "{{X}} Snow Sub-Area Moons": ["l", "n"],
    "{{X}} Spark Pylon Moons": ["e", "l"],
    # Pole: metro mid→l luego wooded wp→m; Combined ordena m,l (no l,m).
    "{{X}} Swinging Pole Moon[[s]]": ["m", "l"],
    "{{X}} Switch Moon[[s]]": ["m", "l"],
    "{{X}} T-Rex Moons": ["e", "l"],
    # Traped: seaside→l luego wooded→e; Combined ordena e,l. Solo l evita
    # thr1 invertido (thr2 queda prog e < lock l = normal).
    "{{X}} Traped Chest Moon[[s]]": ["l"],
    # Poochy: bowser n, metro l, snow l, luncheon n — orden de pool no caben
    # en unique e/m/l/n; individuales iguala lockout si invertido.
    "{{X}} Poochy Moon[[s]]": ["l", "n"],
    "{{X}} Wooden Crate Moon[[s]]": ["e", "l"],
    "Activate {{X}} Ground-Pound Switches": ["l", "n"],
    "Activate {{X}} Levers": ["e", "m", "l"],
    # Lake base≈2; Sand mid≈3; Metro≈4. Sin umbral 1.
    "Activate {{X}} P-Switches": ["m", "l"],
    "Call Jaxi from {{X}} Stand[[s]]": ["e"],
    # Minigame: trofeos + carrera Snow (Bound Bowl / Class S).
    GOAL_MINIGAME_MOONS: ["e", "m", "l", "n"],
    # Outfit total: Sand/Lake/Wooded base → Early; 4 umbrales → e,m,l,n 1:1.
    "{{X}} Outfit Door Moons": ["e", "m", "l", "n"],
    # Lake Ledge Grab (#24+#25) = base → Early; +snow#12 → Late.
    "{{X}} Ledge Grab Moons": ["e", "l"],
}

SPECIAL_KINGDOM_FRAGMENTS: list[tuple[str, str]] = [
    ("coin coffer", "wooded"),
    ("deep woods", "wooded"),
    ("ty-foo", "snow"),
    ("ty foo", "snow"),
    ("ruined dragon", "ruined"),
    ("cloud kingdom", "lost"),
    ("metro night", "lost"),
    ("jaxi", "sand"),
    ("bird moon", "sand"),
]


def unique_ascending(values: list[int]) -> list[int]:
    return sorted({int(v) for v in values})


def unique_progression(values: list[str]) -> list[str]:
    """Lockout: progression = zonas unicas e/m/l/n (orden ZONE_ORDER)."""
    present = {z for z in values if z in ZONE_ORDER}
    out = [z for z in ZONE_ORDER if z in present]
    return out if out else ["m"]


def kingdom_to_zone(kingdom: str, story_order: list[str], ceilings: dict[str, str]) -> str:
    # Boss entre Wooded y Lost (goal "…Cloud Kingdom"): Mid narrativo.
    # Slug interno _CLOUD_KINGDOM; en catálogo es "lost".
    if kingdom == _CLOUD_KINGDOM:
        return "m"
    if kingdom not in story_order:
        return "n"
    ki = story_order.index(kingdom)
    for zone in ZONE_ORDER:
        if ki <= story_order.index(ceilings[zone]):
            return zone
    return "n"


def zones_hit_by_kingdoms(
    kingdoms: set[str] | list[str],
    story_order: list[str],
    ceilings: dict[str, str],
) -> set[str]:
    """Zonas e/m/l/n con ≥1 reino de la goal (no el span continuo rellenado)."""
    return {
        kingdom_to_zone(k, story_order, ceilings)
        for k in kingdoms
        if k in story_order
    }


def covers_all_progression_zones(zones_hit: set[str]) -> bool:
    return set(ZONE_ORDER) <= zones_hit


# Puentes mono-reino (un reino ancla por combo de progression):
# Puente continuo (sin m ni l sueltos en mono-reino):
#   e: Cap+Cascade                         (2) — apertura Rush Early
#   e,m: Sand                              (3er reino; puente Early↔Mid)
#   m: Lake+Wooded+Lost (+Cloud / Metro noche)
#      Lake/Wooded ya no llevan e: al principio solo Cap/Cascade/Sand.
#   l: Metro día (sin Endgame; n queda para Snow/Seaside/Luncheon/…)
#   l,n: Snow+Seaside+Luncheon(+Mushroom)
#   n: Ruined+Bowser+Moon
# Sin puente m,l mono-reino: Lost=m y Metro=l quedan zonas sueltas.
KINGDOM_BORDER_PROGRESSION: dict[str, list[str]] = {
    "cap": ["e"],
    "cascade": ["e"],
    "sand": ["e", "m"],
    "lake": ["m"],
    "wooded": ["m"],
    "lost": ["m"],
    "metro": ["l"],
    "snow": ["l", "n"],
    "seaside": ["l", "n"],
    "luncheon": ["l", "n"],
    "mushroom": ["l", "n"],
    "ruined": ["n"],
    "bowser": ["n"],
    "moon": ["n"],
}

# Peso Lockout = base(zonas) − pace(reino) − avail − extras.
# Lockout solo tiene e/m/l/n + weighting: dentro de la misma zona, reinos
# narrativos más tardíos pesan menos para que al abrir Mid/Late el pool
# se llene antes con Lake/Wooded o Snow/Seaside que con Lost/Cloud/Luncheon.
PACE_PENALTY_BY_KINGDOM: dict[str, int] = {
    "sand": 0,
    "lake": 5,
    "wooded": 12,
    "lost": 30,  # Cloud / Metro noche / Lost
    "metro": 8,  # Metro día (empieza Late)
    "snow": 5,
    "seaside": 10,
    "luncheon": 22,
    "mushroom": 25,
    "ruined": 5,
    "bowser": 12,
    "moon": 20,
}
# Castigos extra por goal (encima del pace del reino).
WEIGHT_GOAL_EXTRA_PENALTY: dict[str, int] = {
    # Boss entre Wooded y Lost: Mid válido, pero no debe salir al abrir Mid.
    "Defeat Bowser in Cloud Kingdom": 15,
    "Save Cappy From Klepto": 8,
}
# Overrides absolutos (raro; preferir pace + extra).
WEIGHT_OVERRIDES: dict[str, int] = {}

# Compat tests / docs: reinos Mid/Late “fork” (ya no bajan el base; usa pace).
FORK_MID_KINGDOMS = frozenset({"lake", "wooded"})
FORK_LATE_KINGDOMS = frozenset({"luncheon", "mushroom"})

# revisit = base del siguiente reino (peso / momento de run).
REVISIT_NEXT_KINGDOM: dict[str, str] = {
    "cap": "sand",
    "cascade": "sand",
    "lost": "metro",
}
# Cap/Cascade pesan siempre con Sand (su revisit ≡ Sand base).
WEIGHT_KINGDOM_ALIAS: dict[str, str] = {
    "cap": "sand",
    "cascade": "sand",
}

# Disponibilidad → momento de run (menor = antes).
# En puentes de 2 zonas: base → 1ª; mid_story / world_peace / revisit → 2ª.
AVAILABILITY_RANK: dict[str, int] = {
    "base": 0,
    "revisit": 1,
    "mid_story": 1,
    "world_peace": 2,
}
# Ventanas que usan la 2ª zona del puente mono-reino (si existe).
SECOND_ZONE_AVAILABILITIES = frozenset({"mid_story", "world_peace", "revisit"})
# Resta al peso del puente: base > mid_story > world_peace dentro del mismo progression.
AVAILABILITY_WEIGHT_PENALTY: dict[int, int] = {
    0: 0,
    1: 10,
    2: 20,
    3: 30,
}

# Pesos base Lockout (= simulador). Totales emln bajos para no ahogar
# Early/Endgame; n puro un poco más alto; puentes con hueco (e,l / e,n / m,n)
# por debajo de los adyacentes (e,m / m,l / l,n).
_EXACT_ZONE_BASE_WEIGHT: dict[frozenset[str], int] = {
    frozenset({"e"}): 100,
    frozenset({"m"}): 100,
    frozenset({"l"}): 100,
    frozenset({"e", "m"}): 100,
    frozenset({"m", "l"}): 100,
    frozenset({"l", "n"}): 95,
    frozenset({"e", "m", "l"}): 85,
    frozenset({"m", "l", "n"}): 85,
    frozenset({"e", "m", "l", "n"}): 40,
    frozenset({"n"}): 70,
    frozenset({"e", "l"}): 65,
    frozenset({"e", "n"}): 55,
    frozenset({"m", "n"}): 70,
}


def expand_zones_forward(
    zones_hit: set[str],
    *,
    kingdoms: set[str] | None = None,
) -> list[str]:
    """Mono-reino → progression frontera; multi → zonas naturales."""
    if kingdoms and len(kingdoms) == 1:
        k = next(iter(kingdoms))
        if k in KINGDOM_BORDER_PROGRESSION:
            return unique_progression(KINGDOM_BORDER_PROGRESSION[k])
    if not zones_hit:
        return ["m"]
    return unique_progression(list(zones_hit))


def narrow_moons_for_fixed_goal(goal: str, moons: list[dict]) -> list[dict]:
    """Red de seguridad si el pool aún es un dump de reino (p. ej. Shop/Toad).

    La fuente principal es pick_moons_for_goal (goals_referencia); esto solo
    estrecha si llega un pool grande a una fija.
    """
    if not moons or len(moons) <= 1:
        return moons
    gl = goal.lower()
    def name(m: dict) -> str:
        return str(m.get("name") or "").lower()
    needles: tuple[str, ...] = ()
    if "warp-painting" in gl or "warp painting" in gl:
        needles = ("secret path",)
    elif "hint art" in gl or "hint-art" in gl:
        needles = ("art",)
    elif "captain toad" in gl:
        needles = ("captain toad",)
    elif "shop" in gl and "seed" not in gl:
        needles = ("shopping",)
    elif "festival" in gl:
        needles = ("celebrating",)
    elif "sheep" in gl:
        needles = ("sheep",)
    elif "outfit door" in gl:
        needles = ("outfit", "costume", "rewiring", "beaten wire")
    if not needles:
        return moons
    hit = [m for m in moons if any(n in name(m) for n in needles)]
    return hit or moons


def item_availability_label(m: dict, registry: dict | None = None) -> str:
    """base / mid_story / world_peace / revisit."""
    return moon_availability(m, registry)


def _availability_rank_label(availability: str) -> int:
    av = (availability or "base").strip().lower()
    return AVAILABILITY_RANK.get(av, 2)


def _counts_multi_moon_objectives(goal: str | None) -> bool:
    """True si {{X}} cuenta Multi-Moons (objetivos), no unidades Odyssey ×3."""
    return bool(goal) and "Multi-Moon" in goal


def _item_threshold_weight(m: dict, *, goal: str | None = None) -> int:
    """Unidades que aporta el ítem al umbral.

    - Clusters regional: ``total`` monedas.
    - Goals ``Multi-Moon[[s]]``: 1 por multiluna (no odyssey_units).
    - Resto: ``odyssey_units`` si existe, si no 1.
    """
    if m.get("total") is not None:
        try:
            return max(1, int(m["total"]))
        except (TypeError, ValueError):
            return 1
    if _counts_multi_moon_objectives(goal):
        return 1
    if m.get("odyssey_units") is not None:
        try:
            return max(1, int(m["odyssey_units"]))
        except (TypeError, ValueError):
            return 1
    return 1


def _limiting_rank(m: dict, registry: dict | None) -> int:
    return _availability_rank_label(item_availability_label(m, registry))


def _limiting_availability_from_pool(
    pool: list[dict], registry: dict | None
) -> str:
    if not pool:
        return "base"
    return item_availability_label(
        max(pool, key=lambda m: _limiting_rank(m, registry)), registry
    )


def _limiting_multi_kingdom(
    items: list[dict],
    need: int,
    kingdom: str,
    registry: dict | None,
    *,
    goal: str | None = None,
) -> str:
    taken: list[dict] = []
    acc = 0
    for m in items:
        taken.append(m)
        acc += _item_threshold_weight(m, goal=goal)
        if acc >= need:
            break
    matched = [m for m in taken if str(m.get("kingdom") or "") == kingdom]
    pool = matched if matched else taken
    return _limiting_availability_from_pool(pool, registry)


def _limiting_mono_kingdom(
    items: list[dict],
    need: int,
    kingdom: str,
    registry: dict | None,
    *,
    goal: str | None = None,
) -> str:
    k_moons = [
        m for m in items if kingdom and str(m.get("kingdom") or "") == kingdom
    ]
    pool = k_moons if k_moons else list(items)
    ranked = sorted(pool, key=lambda m: _limiting_rank(m, registry))
    taken: list[dict] = []
    acc = 0
    for m in ranked:
        taken.append(m)
        acc += _item_threshold_weight(m, goal=goal)
        if acc >= need:
            break
    return _limiting_availability_from_pool(taken, registry)


def limiting_availability_for_threshold(
    items: list[dict],
    threshold: int | None,
    kingdom: str,
    *,
    registry: dict | None = None,
    multi_kingdom: bool = False,
    goal: str | None = None,
) -> str:
    """Disponibilidad limitante para el umbral.

    - Mono-reino: las unidades más fáciles del reino hasta cubrir el umbral
      (base cuenta aunque el JSON liste mid/wp antes). Clusters regionales
      aportan ``total`` monedas. Multi-Moon[[s]] cuenta 1 por objetivo.
    - Multi-reino: prefijo acumulativo del pool hasta el umbral; la más
      tardía del reino (o del prefijo) manda.
    """
    if not items:
        return "base"
    if threshold is None:
        return item_availability_label(items[0], registry)
    need = int(threshold)
    if need < 1:
        return "base"
    if multi_kingdom and kingdom:
        return _limiting_multi_kingdom(
            items, need, kingdom, registry, goal=goal
        )
    return _limiting_mono_kingdom(items, need, kingdom, registry, goal=goal)


# Tourist: siempre Late/Night; no hereda e/m del reino (p.ej. cascade).
TOURIST_PROGRESSION_BORDER = ["l", "n"]


def progression_from_kingdom_availability(
    kingdom: str,
    availability: str,
    *,
    border: list[str] | None = None,
) -> str:
    """Puente mono-reino: base → 1ª zona; mid_story/world_peace/revisit → 2ª."""
    zones = list(border) if border is not None else list(
        KINGDOM_BORDER_PROGRESSION.get(kingdom) or []
    )
    zone_iter = iter(zones)
    first = next(zone_iter, None)
    if first is None:
        return ""
    second = next(zone_iter, None)
    av = (availability or "base").strip().lower()
    if av in SECOND_ZONE_AVAILABILITIES and second is not None:
        return second
    return first


def progression_letter_for_threshold(
    kingdom: str,
    items: list[dict],
    threshold: int | None,
    *,
    registry: dict | None = None,
    multi_kingdom: bool = False,
    border: list[str] | None = None,
    goal: str | None = None,
) -> str:
    """Letra e/m/l/n del umbral: reino + disponibilidad limitante."""
    if not kingdom:
        return ""
    avail = limiting_availability_for_threshold(
        items,
        threshold,
        kingdom,
        registry=registry,
        multi_kingdom=multi_kingdom,
        goal=goal,
    )
    return progression_from_kingdom_availability(
        kingdom, avail, border=border
    )


def mono_kingdom_progression(
    kingdom: str,
    *,
    goal: str,
    ranges: list[int] | None,
    moons: list[dict],
    obj: dict | None = None,
    registry: dict | None = None,
) -> list[str] | None:
    """Progression mono-reino según disponibilidad / nº de rangos.

    - 1 zona de borde → esa zona.
    - Warp-Painting → None (overrides / reino de entrada; no destino).
    - Varios rangos → letras por umbral (base→1ª; mid/wp/revisit→2ª) compactadas.
    - Fija / 1 rango: base → 1ª zona; mid_story / world_peace / revisit → 2ª.
    """
    if "Warp-Painting" in goal:
        return None
    border = KINGDOM_BORDER_PROGRESSION.get(kingdom)
    if not border:
        return None
    if len(border) == 1:
        return list(border)
    n_range = len(ranges) if ranges else 1
    pool = narrow_moons_for_fixed_goal(goal, moons) if moons else []
    if n_range >= 2 and pool and ranges:
        letters = [
            progression_letter_for_threshold(
                kingdom,
                pool,
                int(thr),
                registry=registry,
                goal=goal,
            )
            for thr in ranges
        ]
        return unique_progression([z for z in letters if z])
    probe = obj if obj is not None else {"goal": goal, "range": ranges}
    rank = goal_availability_rank(probe, pool, registry=registry)
    if rank >= AVAILABILITY_RANK["mid_story"]:
        return [border[1]]
    return [border[0]]


def kingdoms_from_goal_lista(goal: str, obj: dict) -> set[str]:
    """Reinos de la lista contable (Activate Levers/P/GP, souvenirs, etc.)."""
    try:
        from goal_list_lib import build_goal_lista
    except ImportError:
        return set()
    slug, _ = parse_kingdom_prefixed_goal(goal)
    mentioned = kingdom_mentioned_in_goal(goal)
    kingdom = slug or mentioned
    items = build_goal_lista(goal, obj, kingdom=kingdom)
    return {str(x["kingdom"]) for x in items if x.get("kingdom")}


def capture_entry(goal: str) -> dict | None:
    gl = goal.lower()
    caps = sorted(
        (
            c
            for c in CAPTURE_LIST
            if c.get("reinos") and not c.get("postgame") and not c.get("transport")
        ),
        key=lambda c: len(c["name"]),
        reverse=True,
    )
    for cap in caps:
        name = cap["name"].lower()
        if name in gl or name.replace("-", " ") in gl:
            return cap
    return None


def kingdom_mentioned_in_goal(goal: str) -> str | None:
    for display, slug in KINGDOM_GOAL_PREFIXES:
        if slug == "moon":
            if re.search(
                r"(?<![A-Za-z])Moon(?![A-Za-z])\s+(Moons|Regional Coins|Kingdom)",
                goal,
            ):
                return "moon"
            continue
        if re.search(rf"(?<![A-Za-z]){re.escape(display)}(?![A-Za-z])", goal):
            return slug
    return None


def filter_moons_for_goal(goal: str, moons: list[dict], story_order: list[str]) -> list[dict]:
    """Si la goal nombra un reino, quedarse solo con lunas de ese reino."""
    slug, _ = parse_kingdom_prefixed_goal(goal)
    mentioned = kingdom_mentioned_in_goal(goal)
    filt = slug or mentioned
    if filt and filt in story_order:
        narrowed = [m for m in moons if m.get("kingdom") == filt]
        if narrowed:
            return narrowed
    return list(moons)


def _normalize_goal_moon(raw: dict) -> dict | None:
    if raw.get("kingdom") is None or raw.get("moon") is None:
        return None
    row = {
        "kingdom": str(raw["kingdom"]),
        "moon": int(raw["moon"]),
        "name": str(raw.get("name") or ""),
    }
    if raw.get("disponibilidad"):
        row["disponibilidad"] = str(raw["disponibilidad"])
    return row


def _goal_moons_from_entries(
    goal: str,
    obj: dict,
    entries: list,
    registry: dict,
    pick_moons_for_goal,
) -> list[dict] | None:
    board = list(obj.get("board_categories") or [])
    _used, moons, _note = pick_moons_for_goal(
        str(goal), entries, board, registry
    )
    if not moons:
        return None
    normalized = [
        row
        for raw in moons
        if (row := _normalize_goal_moon(raw)) is not None
    ]
    return normalized or None


def build_goal_moons() -> dict[str, list[dict]]:
    """goal → lunas (mismo criterio que goals_referencia.pick_moons_for_goal)."""
    from export_goals_referencia import collect_membership, pick_moons_for_goal
    from catalog_lib import build_matrix_moon_registry

    membership = collect_membership()
    registry = build_matrix_moon_registry()
    combined = load_combined_objectives_by_goal(include_disabled=True)
    out: dict[str, list[dict]] = {}
    for goal, obj in combined.items():
        entries = membership.get(str(goal)) or []
        if not entries:
            continue
        normalized = _goal_moons_from_entries(
            str(goal), obj, entries, registry, pick_moons_for_goal
        )
        if normalized:
            out[str(goal)] = normalized
    return out


def progression_from_moons(
    moons: list[dict],
    n: int,
    story_order: list[str],
    ceilings: dict[str, str],
) -> list[str]:
    """Zonas de las lunas; mono-zona → span a la siguiente (puente Rush)."""
    del n  # range y progression son independientes
    kingdoms = {m["kingdom"] for m in moons if m.get("kingdom") in story_order}
    if not kingdoms:
        return ["m"]
    return expand_zones_forward(
        zones_hit_by_kingdoms(kingdoms, story_order, ceilings),
        kingdoms=kingdoms,
    )


def range_from_kingdom_counts(
    moons: list[dict],
    story_order: list[str],
) -> list[int]:
    """Umbrales = acumulado de lunas por reino (orden historia).

    2 reinos (Dorrie lake×1 + seaside×2): [1, 2, 3] (curado; acumulado sería [1, 3]).
    3 reinos (1+1+1) aunque solo 2 zonas: [1, 2, 3].
    """
    counts: Counter[str] = Counter()
    for m in moons:
        k = m.get("kingdom")
        if k in story_order:
            counts[k] += 1
    if not counts:
        return [1]
    cumul: list[int] = []
    running = 0
    for k in story_order:
        if k not in counts:
            continue
        running += int(counts[k])
        cumul.append(running)
    return unique_ascending(cumul)


def _kingdoms_from_goal_name(goal: str, story_order: list[str]) -> set[str] | None:
    """Reinos del nombre; set vacío = no match; None = agregado global (saltar)."""
    if goal in GLOBAL_AGGREGATE_GOALS:
        return None
    # Antes del prefijo "Metro …": noche → bucket lost (Rush post-Wooded).
    if "Metro Night" in goal and "lost" in story_order:
        return {"lost"}
    slug, _ = parse_kingdom_prefixed_goal(goal)
    if slug and slug in story_order:
        return {slug}
    mentioned = kingdom_mentioned_in_goal(goal)
    if mentioned and mentioned in story_order:
        return {mentioned}
    return set()


def _kingdoms_from_board_categories(obj: dict, story_order: list[str]) -> set[str]:
    cats = list(obj.get("board_categories") or []) + list(
        obj.get("line_categories") or []
    )
    return {c for c in cats if c in story_order}


def _kingdoms_from_special_fragments(gl: str, story_order: list[str]) -> set[str]:
    for frag, kingdom in SPECIAL_KINGDOM_FRAGMENTS:
        if frag in gl and kingdom in story_order:
            return {kingdom}
    return set()


def fallback_kingdoms(
    goal: str,
    obj: dict,
    story_order: list[str],
) -> set[str]:
    # Agregados globales: no parsear {{X}} Moon Rocks como reino Moon.
    named = _kingdoms_from_goal_name(goal, story_order)
    if named:  # non-empty set → match; None/empty → seguir
        return named

    lista_k = kingdoms_from_goal_lista(goal, obj)
    if lista_k:
        return {k for k in lista_k if k in story_order}

    gl = goal.lower()
    if re.search(r"(?<![a-z])ruined(?![a-z])", gl):
        return {"ruined"}

    # Goal "Defeat Bowser in Cloud Kingdom" → slug de catálogo lost.
    if "cloud kingdom" in gl:
        return {"lost"}

    bk = _kingdoms_from_board_categories(obj, story_order)
    if bk:
        return bk

    cap = capture_entry(goal)
    if cap:
        return {k for k in cap["reinos"] if k in story_order}

    special = _kingdoms_from_special_fragments(gl, story_order)
    if special:
        return special

    if goal in GLOBAL_FROM_CAP or goal in GLOBAL_FROM_MID or "binocular" in gl:
        return {k for k in KINGDOM_COLUMNS if k in story_order}

    return set()


def _objective_range(obj: dict) -> list[int] | None:
    ranges = obj.get("range")
    new_range = unique_ascending(list(ranges)) if ranges else None
    if new_range == []:
        new_range = [1]
    return new_range


def _kingdoms_from_goal_moons(moons: list[dict], story_order: list[str]) -> set[str]:
    return {
        str(m["kingdom"]) for m in moons if m.get("kingdom") in story_order
    }


def _progression_for_kingdom_set(
    kingdoms: set[str],
    *,
    goal: str,
    ranges: list[int] | None,
    moons: list[dict],
    obj: dict,
    registry: dict | None,
    story_order: list[str],
    ceilings: dict[str, str],
) -> list[str]:
    if len(kingdoms) == 1:
        mono = mono_kingdom_progression(
            next(iter(kingdoms)),
            goal=goal,
            ranges=ranges,
            moons=moons,
            obj=obj,
            registry=registry,
        )
        if mono is not None:
            return mono
    zones_hit = zones_hit_by_kingdoms(kingdoms, story_order, ceilings)
    return expand_zones_forward(zones_hit, kingdoms=kingdoms)


def _adjust_range_for_moons(
    goal: str,
    new_range: list[int] | None,
    kingdoms: set[str],
    moons: list[dict],
    story_order: list[str],
    ceilings: dict[str, str],
) -> list[int] | None:
    if new_range is None:
        return None
    if goal in RANGE_PRESERVE:
        return list(RANGE_PRESERVE[goal])
    if len(kingdoms) >= 2:
        zones_hit = zones_hit_by_kingdoms(kingdoms, story_order, ceilings)
        if len(zones_hit) == 2:
            return range_from_kingdom_counts(moons, story_order)
    return new_range


def apply_objective(
    goal: str,
    obj: dict,
    *,
    goal_moons: dict[str, list[dict]],
    story_order: list[str],
    ceilings: dict[str, str],
    registry: dict | None = None,
) -> tuple[list[str], list[int] | None]:
    new_range = _objective_range(obj)

    override = PROGRESSION_OVERRIDES.get(goal)
    if override is not None:
        if goal in RANGE_PRESERVE:
            new_range = list(RANGE_PRESERVE[goal])
        return unique_progression(list(override)), new_range

    moons = goal_moons.get(goal) or []
    prog_kwargs = {
        "goal": goal,
        "ranges": new_range,
        "moons": moons,
        "obj": obj,
        "registry": registry,
        "story_order": story_order,
        "ceilings": ceilings,
    }

    if moons:
        kingdoms = _kingdoms_from_goal_moons(moons, story_order)
        prog = _progression_for_kingdom_set(kingdoms, **prog_kwargs)
        new_range = _adjust_range_for_moons(
            goal, new_range, kingdoms, moons, story_order, ceilings
        )
        return prog, new_range

    kingdoms = fallback_kingdoms(goal, obj, story_order)
    prog = _progression_for_kingdom_set(kingdoms, **prog_kwargs)
    return prog, new_range


def primary_icon(objective: dict) -> str:
    icons = objective.get("icons", [])
    return icons[0] if icons else ""


def _coerce_disponibilidad_labels(raw) -> list[str]:
    """Una o varias ventanas (missable: p.ej. base+world_peace, no revisit)."""
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        return [str(x).strip().lower() for x in raw if str(x).strip()]
    s = str(raw).strip().lower()
    return [s] if s else []


def earliest_disponibilidad(raw, default: str = "base") -> str:
    """Para progression/umbrales: la ventana más temprana."""
    labels = _coerce_disponibilidad_labels(raw)
    if not labels:
        return default

    def _availability_rank(av: str) -> int:
        return AVAILABILITY_RANK.get(av, 3)

    return min(labels, key=_availability_rank)


def moon_availability(
    moon: dict, registry: dict | None = None
) -> str:
    """availability wiki/matriz (base / revisit / mid_story / world_peace / …).

    Si disponibilidad es lista (varias ventanas missable), usa la más temprana.
    """
    avail = moon.get("availability") or moon.get("disponibilidad")
    if avail is None and registry is not None and moon.get("moon") is not None:
        k = str(moon.get("kingdom") or "")
        entry = registry.get((k, int(moon["moon"])))
        if entry:
            avail = entry.get("availability")
    if isinstance(avail, (list, tuple)):
        return earliest_disponibilidad(avail)
    return str(avail or "base")


def kingdom_for_weighting(moon: dict, registry: dict | None = None) -> str:
    """Reino para weighting: revisit→siguiente; Cap/Cascade→Sand."""
    k = str(moon.get("kingdom") or "")
    if not k:
        return ""
    if moon_availability(moon, registry) == "revisit":
        k = REVISIT_NEXT_KINGDOM.get(k, k)
    return WEIGHT_KINGDOM_ALIAS.get(k, k)


def alias_weight_kingdom(kingdom: str) -> str:
    """Alias de reino sin luna (goals fijas Cap/Cascade→Sand)."""
    return WEIGHT_KINGDOM_ALIAS.get(kingdom, kingdom)


def moon_availability_rank(moon: dict, registry: dict | None = None) -> int:
    """Rank 0..3 según disponibilidad (revisit ≈ mid_story para zona del puente)."""
    avail = moon_availability(moon, registry)
    return AVAILABILITY_RANK.get(avail, 2)


def goal_moons_needed(obj: dict, moons: list[dict]) -> int:
    """Cuántas unidades del pool hacen falta para el umbral más bajo (o 1 si fija)."""
    ranges = obj.get("range")
    if ranges:
        return max(1, min(int(x) for x in ranges))
    return 1 if moons else 0


def _limiting_moons(
    obj: dict, moons: list[dict], registry: dict | None = None
) -> list[dict]:
    """Ítems del umbral mínimo, los más tempranos primero (peso según goal)."""
    if not moons:
        return []
    need = goal_moons_needed(obj, moons)
    goal = str(obj.get("goal") or "")
    ordered = sorted(moons, key=lambda m: moon_availability_rank(m, registry))
    taken: list[dict] = []
    acc = 0
    for m in ordered:
        taken.append(m)
        acc += _item_threshold_weight(m, goal=goal)
        if acc >= need:
            break
    return taken


def goal_availability_rank(
    obj: dict,
    moons: list[dict],
    *,
    registry: dict | None = None,
) -> int:
    """Momento de run de la goal: rank del umbral mínimo (lunas más fáciles primero)."""
    gl = str(obj.get("goal") or "")
    # Ubicacion: Moon Rock al llegar. Talkatoo: avail real de la lista.
    if "Moon Rock" in gl:
        return AVAILABILITY_RANK["base"]
    # Warp-Painting contador: e max=1 (Lake base), rango desde 2 → Mid.
    # Singles: avail real de la luna (Sand/Luncheon base; Metro mid; …).
    if gl.startswith("{{X}}") and "Warp-Painting" in gl:
        return AVAILABILITY_RANK["mid_story"]
    limiting = _limiting_moons(obj, moons, registry)
    if not limiting:
        return AVAILABILITY_RANK["base"]
    return max(moon_availability_rank(m, registry) for m in limiting)


def weighting_kingdoms(
    obj: dict,
    moons: list[dict],
    fallback: set[str],
    *,
    registry: dict | None = None,
) -> set[str]:
    """Reinos para weighting (revisit→siguiente; Cap/Cascade→Sand)."""
    limiting = _limiting_moons(obj, moons, registry)
    if limiting:
        return {kingdom_for_weighting(m, registry) for m in limiting if m.get("kingdom")}
    return {alias_weight_kingdom(k) for k in fallback if k}


def weighting_progression(
    obj_progression: list[str],
    obj: dict,
    moons: list[dict],
    weight_kingdoms: set[str],
    *,
    registry: dict | None = None,
) -> list[str]:
    """Si el umbral es solo revisit, usar el puente del reino siguiente (peso)."""
    limiting = _limiting_moons(obj, moons, registry)
    if (
        limiting
        and all(moon_availability(m, registry) == "revisit" for m in limiting)
        and len(weight_kingdoms) == 1
    ):
        k = next(iter(weight_kingdoms))
        border = KINGDOM_BORDER_PROGRESSION.get(k)
        if border:
            return list(border)
    return list(obj_progression)


def _base_weight_for_zones(zones: set[str], ks: set[str]) -> int:
    del ks  # el sesgo por reino va en pace; aquí solo el combo de zonas
    if not zones:
        return 100
    exact = _EXACT_ZONE_BASE_WEIGHT.get(frozenset(zones))
    if exact is not None:
        return exact
    if "m" in zones:
        return 80
    if "l" in zones:
        return 75
    return 70


def _pace_penalty(kingdoms: set[str]) -> int:
    """Castigo por reino narrativo tardío (max si multi-reino)."""
    if not kingdoms:
        return 0
    return max(
        int(PACE_PENALTY_BY_KINGDOM.get(k, 15)) for k in kingdoms
    )


def _goal_extra_penalty(goal: str | None) -> int:
    if not goal:
        return 0
    return int(WEIGHT_GOAL_EXTRA_PENALTY.get(goal, 0))


def weighting_for_progression(
    progression: list[str],
    *,
    kingdoms: set[str] | None = None,
    availability_rank: int = 0,
    goal: str | None = None,
) -> int:
    """Peso Lockout (1–100) para compensar que solo hay e/m/l/n.

    Fórmula:
      base(zonas) − pace(reino) − avail − extra(goal)  ∈ [1, 100]

    - ``progression``: cuándo PUEDE salir (borde de reino / override).
    - ``weighting``: sesgo del pool cuando esa zona abre (Lake antes que
      Lost/Cloud; Snow antes que Luncheon). Totales emln sin pace.
    """
    if goal and goal in WEIGHT_OVERRIDES:
        return max(1, min(100, int(WEIGHT_OVERRIDES[goal])))

    zones = set(progression or [])
    ks = {str(k) for k in (kingdoms or set())}
    base = _base_weight_for_zones(zones, ks)

    if zones == {"e", "m", "l", "n"}:
        return base

    penalty = AVAILABILITY_WEIGHT_PENALTY.get(int(availability_rank), 20)
    pace = _pace_penalty(ks)
    extra = _goal_extra_penalty(goal)
    return max(1, min(100, base - pace - penalty - extra))


def sort_key(objective: dict) -> tuple:
    from catalog_lib import objective_goal_sort_key

    return objective_goal_sort_key(objective.get("goal", ""))


def _is_regional_goal(goal: str) -> bool:
    return goal.endswith(REGIONAL_COINS_SUFFIX) or goal.startswith(
        "All Regional Coins in "
    )


def strip_moontype_from_regional_categories(obj: dict) -> bool:
    """Regional coins no llevan categoría moontype (solo regionalcoins + reino/zona)."""
    goal = str(obj.get("goal") or "")
    if not _is_regional_goal(goal):
        return False
    changed = False
    for key in ("board_categories", "line_categories"):
        cats = obj.get(key)
        if not isinstance(cats, list) or "moontype" not in cats:
            continue
        obj[key] = [c for c in cats if c != "moontype"]
        changed = True
    return changed


def sort_objectives(data: dict) -> None:
    data["objectives"].sort(key=sort_key)
    for i, obj in enumerate(data["objectives"], 1):
        obj["orden"] = i


def sort_combined_json() -> dict:
    """Ordena Combined ({{X}}+alfa) y reescribe orden 1..N. Devuelve el dict."""
    path = stamp_combined_filename_today()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    sort_objectives(data)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return data


def _set_objective_range_fields(
    obj: dict, new_p: list[str], new_r: list[int] | None
) -> None:
    obj["progression"] = new_p
    if new_r is None:
        obj.pop("range", None)
        obj.pop("progressive_ranges", None)
        obj.pop("individual_limit", None)
        return
    obj["range"] = new_r
    # progressive_ranges solo con individual_limit 2 (pueden coexistir 2 copias).
    # Con 1 copia el flag no aporta: umbral al azar del range.
    if len(new_r) >= 3:
        obj["progressive_ranges"] = True
        obj["individual_limit"] = 2
    else:
        obj.pop("progressive_ranges", None)
        obj.pop("individual_limit", None)


def _kingdoms_for_weighting(
    goal: str,
    obj: dict,
    moons: list[dict],
    story_order: list[str],
) -> set[str]:
    """Reinos para pace: si el goal ancla un reino (Cloud→lost), ese manda."""
    fb = fallback_kingdoms(goal, obj, story_order)
    if len(fb) == 1:
        return fb
    if moons:
        return {
            str(m["kingdom"]) for m in moons if m.get("kingdom") in story_order
        }
    return fb


def _reweight_objective(
    obj: dict,
    new_p: list[str],
    goal: str,
    moons: list[dict],
    story_order: list[str],
    registry: dict | None,
) -> tuple[int, int]:
    fallback_ks = _kingdoms_for_weighting(goal, obj, moons, story_order)
    # Un solo reino ancla: no dejar que un pool sucio (p. ej. bosses) pise el pace.
    if len(fallback_ks) == 1:
        kingdoms = {alias_weight_kingdom(next(iter(fallback_ks)))}
    else:
        kingdoms = weighting_kingdoms(
            obj, moons, fallback_ks, registry=registry
        )
    avail_rank = goal_availability_rank(obj, moons, registry=registry)
    weight_prog = weighting_progression(
        new_p, obj, moons, kingdoms, registry=registry
    )
    new_w = weighting_for_progression(
        weight_prog,
        kingdoms=kingdoms,
        availability_rank=avail_rank,
        goal=goal,
    )
    old_w = _apply_weighting(obj, new_w)
    return old_w, new_w


def _sync_one_regional_objective(
    obj: dict,
    by_goal: dict[str, dict],
    goal_moons: dict[str, list[dict]],
    story_order: list[str],
    registry: dict | None,
) -> tuple | None:
    goal = str(obj.get("goal") or "")
    if not goal.endswith(REGIONAL_COINS_SUFFIX):
        return None
    if goal in PROGRESSION_OVERRIDES:
        return None
    base = goal[: -len(REGIONAL_COINS_SUFFIX)]
    sib = by_goal.get(f"{base} Moons") or by_goal.get(f"{base} Moon[[s]]")
    if not sib:
        return None
    new_p = unique_progression(list(sib.get("progression") or []))
    old_p = list(obj.get("progression") or [])
    if old_p == new_p:
        return None
    old_r = list(obj["range"]) if obj.get("range") else None
    old_w = obj.get("weighting", 100)
    _set_objective_range_fields(obj, new_p, old_r)
    moons = goal_moons.get(goal) or []
    _, new_w = _reweight_objective(
        obj, new_p, goal, moons, story_order, registry
    )
    if old_p != new_p or old_w != new_w:
        return (goal, old_p, new_p, old_r, old_r)
    return None


def sync_regional_progression_from_sibling_moons(
    objectives: list[dict],
    *,
    goal_moons: dict[str, list[dict]],
    story_order: list[str],
    registry: dict | None = None,
) -> list[tuple]:
    """{{X}} Foo Regional Coins hereda progression de {{X}} Foo Moons / Moon[[s]].

    Misma lógica que Sand Moons=e → Sand Regional=e. Overrides explícitos
    (p. ej. Sand Jaxi/Ruins Regional solo e) ganan y no se tocan.
    """
    by_goal = {str(o.get("goal") or ""): o for o in objectives}
    changed: list[tuple] = []
    for obj in objectives:
        change = _sync_one_regional_objective(
            obj, by_goal, goal_moons, story_order, registry
        )
        if change is not None:
            changed.append(change)
    return changed


def _apply_weighting(obj: dict, new_w: int) -> int:
    """Escribe weighting (omite default 100). Devuelve el valor previo efectivo."""
    old_w = obj.get("weighting", 100)
    if new_w == 100:
        obj.pop("weighting", None)
    else:
        obj["weighting"] = new_w
    return old_w


def _update_combined_objective(
    obj: dict,
    *,
    goal_moons: dict[str, list[dict]],
    story_order: list[str],
    ceilings: dict[str, str],
    registry: dict | None = None,
) -> tuple | None:
    if obj.get("disabled"):
        return None
    goal = obj["goal"]
    old_p = list(obj.get("progression") or [])
    old_r = list(obj["range"]) if obj.get("range") else None
    new_p, new_r = apply_objective(
        goal,
        obj,
        goal_moons=goal_moons,
        story_order=story_order,
        ceilings=ceilings,
        registry=registry,
    )
    _set_objective_range_fields(obj, new_p, new_r)
    moons = goal_moons.get(goal) or []
    old_w, new_w = _reweight_objective(
        obj, new_p, goal, moons, story_order, registry
    )
    if old_p != new_p or old_r != new_r or old_w != new_w:
        return (goal, old_p, new_p, old_r, new_r)
    return None


def _update_all_objectives(
    objectives: list[dict],
    *,
    goal_moons: dict[str, list[dict]],
    story_order: list[str],
    ceilings: dict[str, str],
    registry: dict | None,
) -> list[tuple]:
    changed: list[tuple] = []
    for obj in objectives:
        if strip_moontype_from_regional_categories(obj):
            changed.append(
                (str(obj.get("goal") or ""), "moontype", "removed from categories")
            )
        change = _update_combined_objective(
            obj,
            goal_moons=goal_moons,
            story_order=story_order,
            ceilings=ceilings,
            registry=registry,
        )
        if change is not None:
            changed.append(change)
    return changed


def _print_sorted_summary(sorted_data: dict) -> None:
    objectives_sorted = sorted_data["objectives"]
    by_icon: dict[str, list[str]] = defaultdict(list)
    for obj in objectives_sorted:
        icon = primary_icon(obj)
        g = obj.get("goal", "")
        if icon and g:
            by_icon[icon].append(g)
    dupes = sum(1 for goals in by_icon.values() if len(goals) > 1)
    con_rangos = sum(1 for obj in objectives_sorted if obj.get("range"))
    print(f"\nJSON ordenado: {JSON_PATH.name}")
    print(f"Objetivos: {len(objectives_sorted)} (con rangos: {con_rangos})")
    print(f"orden: 1..{len(objectives_sorted)}")
    print(f"Iconos duplicados: {dupes} ({len(by_icon)} iconos distintos)")


def _print_progression_distribution(by: dict[str, dict]) -> None:
    prog_c = Counter(
        tuple(o.get("progression") or []) for o in by.values() if not o.get("disabled")
    )
    print("\nDistribucion progression:")
    for k, v in sorted(prog_c.items(), key=lambda x: (-x[1], x[0])):
        print(f"  {v:3d}  {list(k)}")


def _print_weighting_distribution(by: dict[str, dict]) -> None:
    weight_c = Counter(
        int(o.get("weighting") or 100)
        for o in by.values()
        if not o.get("disabled")
    )
    print("\nDistribucion weighting:")
    for k, v in sorted(weight_c.items()):
        print(f"  {v:3d}  weight={k}")


def _print_sample_progressions(
    by: dict[str, dict],
    goal_moons: dict[str, list[dict]],
    story_order: list[str],
) -> None:
    print("\nEjemplos (conteo lunas -> prog):")
    samples = [
        "{{X}} Cactus/Tree Moons",
        "{{X}} Bullet Bill Moons",
        "{{X}} Bloom Flower Moon[[s]]",
        "{{X}} Cage Moon[[s]]",
        "{{X}} Sphynx Moons",
        "{{X}} Sand Moons",
        "{{X}} Goomba Moon[[s]]",
        "{{X}} 8-Bit Moons",
        "{{X}} Glydon Moon[[s]]",
        GOAL_FIRE_BRO_MOONS,
        "{{X}} Hammer Bro Moons",
        "{{X}} Total Moons",
    ]
    for g in samples:
        o = by.get(g)
        if not o:
            print(f"  MISSING {g}")
            continue
        moons = goal_moons.get(g) or []
        kc = Counter(m["kingdom"] for m in moons if m.get("kingdom"))
        detail = ",".join(f"{k}×{kc[k]}" for k in story_order if k in kc)
        print(
            f"  {g}: [{detail}] prog={o.get('progression')} range={o.get('range')}"
        )


def main() -> None:
    clear_runtime_caches()
    meta = load_meta()
    story_order = list(meta["story_order"])
    ceilings = dict(meta["run_tier_ceiling"])
    goal_moons = build_goal_moons()
    from catalog_lib import build_matrix_moon_registry

    registry = build_matrix_moon_registry()

    path = stamp_combined_filename_today()
    data = json.loads(path.read_text(encoding="utf-8"))
    changed = _update_all_objectives(
        data["objectives"],
        goal_moons=goal_moons,
        story_order=story_order,
        ceilings=ceilings,
        registry=registry,
    )

    synced = sync_regional_progression_from_sibling_moons(
        data["objectives"],
        goal_moons=goal_moons,
        story_order=story_order,
        registry=registry,
    )
    changed.extend(synced)

    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    sorted_data = sort_combined_json()
    _print_sorted_summary(sorted_data)

    clear_runtime_caches()
    counts = normalize_bingo_groups_file()
    print(f"bingo_groups sync: {counts}")
    print(f"Actualizados: {len(changed)} objetivos")

    clear_runtime_caches()
    by = load_combined_objectives_by_goal()
    _print_progression_distribution(by)
    _print_weighting_distribution(by)
    _print_sample_progressions(by, goal_moons, story_order)


if __name__ == "__main__":
    main()
