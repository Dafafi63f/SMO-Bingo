"""Tests de metadatos Rush (kingdom / disponibilidad / rush numérico)."""
from __future__ import annotations

import unittest

from rush_meta import (
    BOARD_FAMILY_CODE,
    RUSH_K_BLANK,
    RUSH_K_MULTI,
    RUSH_W_BOARD,
    RUSH_W_KINGDOM,
    RUSH_W_ZONE,
    board_family_code,
    compute_rush_fields,
    compute_rush_number,
    decode_rush,
    kingdom_rush_index,
    tag_code,
    text_code,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)


class RushMetaTests(unittest.TestCase):
    def test_text_code_tables(self) -> None:
        self.assertEqual(text_code({"a": 1}, "a", default=9), 1)
        self.assertEqual(text_code({"a": 1}, "nope", default=9), 9)
        self.assertEqual(board_family_code(["sand", "moontype"]), BOARD_FAMILY_CODE["moontype"])
        self.assertEqual(tag_code("8bit"), 1)
        self.assertEqual(tag_code(None), 0)

    def test_formula_and_decode(self) -> None:
        # sand=2, e=0, base=0, board=none=14, tag=0
        n = compute_rush_number(
            zone="e",
            kingdom_index=2,
            disponibilidad="base",
            board_family=14,
            tag=None,
        )
        self.assertEqual(n, 2 * RUSH_W_KINGDOM + 14 * RUSH_W_BOARD)
        self.assertEqual(decode_rush(n), (0, 2, 0, 14, 0))
        mid = compute_rush_number(
            zone="m",
            kingdom_index=2,
            disponibilidad="mid_story",
            board_family=14,
        )
        self.assertEqual(decode_rush(mid)[0], 1)
        self.assertLess(n, mid)

    def test_kingdom_index(self) -> None:
        self.assertEqual(kingdom_rush_index(["sand"]), 2)
        self.assertEqual(kingdom_rush_index(["sand", "lake"]), RUSH_K_MULTI)
        self.assertEqual(kingdom_rush_index([]), RUSH_K_BLANK)

    def test_same_rush_when_codes_match(self) -> None:
        """Mismos códigos de texto → mismo rush (el goal las distingue)."""
        board = ["sand", "storymoons"]
        a = compute_rush_fields(
            {
                "goal": "Sand Shop Moon",
                "progression": ["e"],
                "board_categories": board,
            },
            pool_items=[{"kingdom": "sand", "disponibilidad": "base"}],
        )
        b = compute_rush_fields(
            {
                "goal": "Sand Talkatoo",
                "progression": ["e"],
                "board_categories": board,
            },
            pool_items=[{"kingdom": "sand", "disponibilidad": "base"}],
        )
        self.assertEqual(a["rush"], b["rush"])
        self.assertEqual(a["kingdom"], "sand")

    def test_board_family_changes_rush(self) -> None:
        base = {
            "progression": ["e"],
            "board_categories": ["sand", "storymoons"],
        }
        other = {
            "progression": ["e"],
            "board_categories": ["sand", "kingdommoons"],
        }
        items = [{"kingdom": "sand", "disponibilidad": "base"}]
        ra = compute_rush_fields({**base, "goal": "A"}, pool_items=items)["rush"]
        rb = compute_rush_fields({**other, "goal": "B"}, pool_items=items)["rush"]
        self.assertNotEqual(ra, rb)
        # Misma zona/reino/disp; solo cambia B.
        self.assertEqual(decode_rush(ra)[:3], decode_rush(rb)[:3])
        self.assertNotEqual(decode_rush(ra)[3], decode_rush(rb)[3])

    def test_sand_multi_min_threshold(self) -> None:
        obj = {
            "goal": "{{X}} Sand Multi-Moon[[s]]",
            "range": [1, 2],
            "progression": ["e", "m"],
            "board_categories": ["sand", "storymoons"],
        }
        moons = [
            {
                "kingdom": "sand",
                "moon": 3,
                "disponibilidad": "base",
                "odyssey_units": 3,
            },
            {
                "kingdom": "sand",
                "moon": 4,
                "disponibilidad": "mid_story",
                "odyssey_units": 3,
            },
        ]
        meta = compute_rush_fields(obj, pool_items=moons)
        self.assertEqual(meta["kingdom"], "sand")
        self.assertEqual(meta["disponibilidad"], "base")
        z, k, d, b, _t = decode_rush(meta["rush"])
        self.assertEqual((z, k, d), (0, 2, 0))
        self.assertEqual(b, BOARD_FAMILY_CODE["storymoons"])

    def test_global_moontype(self) -> None:
        obj = {
            "goal": "{{X}} 8-Bit Moons",
            "range": [3, 6, 9, 12],
            "progression": ["e", "m", "l", "n"],
            "board_categories": ["moontype"],
            "tag": "8bit",
        }
        moons = [
            {"kingdom": "cascade", "disponibilidad": "base"},
            {"kingdom": "sand", "disponibilidad": "base"},
        ]
        meta = compute_rush_fields(obj, pool_items=moons)
        self.assertEqual(meta["kingdom"], "")
        z, k, d, b, t = decode_rush(meta["rush"])
        self.assertEqual(z, 0)
        self.assertEqual(k, RUSH_K_MULTI)
        self.assertEqual(d, 0)
        self.assertEqual(b, BOARD_FAMILY_CODE["moontype"])
        self.assertEqual(t, 1)


if __name__ == "__main__":
    unittest.main()
