"""Tests de regeneración incremental."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from regenerate_lib import (
    RegenerateStep,
    build_steps,
    fingerprint_paths,
    invalidate_fingerprint_cache,
    load_state,
    record_step_success,
    snapshot_state_fingerprints,
    step_input_fingerprint,
    step_needs_run,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)


class RegenerateLibTests(unittest.TestCase):
    def test_stamp_combined_always_runs(self) -> None:
        """El stamp del Combined debe correr aunque el JSON no haya cambiado."""
        step = next(s for s in build_steps() if s.id == "stamp_combined")
        self.assertTrue(step.always)
        state: dict = {"version": 1, "steps": {}}
        record_step_success(step, state)
        needs, reason = step_needs_run(
            step, state=state, force=False, upstream_dirty=False
        )
        self.assertTrue(needs)
        self.assertEqual(reason, "always")

    def test_always_flag_forces_run(self) -> None:
        step = RegenerateStep(
            "demo",
            "demo",
            ("Files/regenerate_lib.py",),
            ("Files/regenerate_all.py",),
            lambda: 0,
            always=True,
        )
        state: dict = {"version": 1, "steps": {}}
        record_step_success(step, state)
        needs, reason = step_needs_run(
            step, state=state, force=False, upstream_dirty=False
        )
        self.assertTrue(needs)
        self.assertEqual(reason, "always")

    def test_skip_when_inputs_unchanged(self) -> None:
        step = RegenerateStep(
            "demo",
            "demo",
            ("Files/regenerate_lib.py",),
            ("Files/regenerate_all.py",),
            lambda: 0,
        )
        state: dict = {"version": 1, "steps": {}}
        record_step_success(step, state)
        needs, reason = step_needs_run(
            step, state=state, force=False, upstream_dirty=False
        )
        self.assertFalse(needs)
        self.assertEqual(reason, "up to date")

    def test_rerun_when_upstream_dirty(self) -> None:
        step = RegenerateStep(
            "demo",
            "demo",
            ("Files/regenerate_lib.py",),
            ("Files/regenerate_all.py",),
            lambda: 0,
        )
        state: dict = {"version": 1, "steps": {}}
        record_step_success(step, state)
        needs, reason = step_needs_run(
            step, state=state, force=False, upstream_dirty=True
        )
        self.assertTrue(needs)
        self.assertEqual(reason, "upstream")

    def test_output_excluded_from_input_fingerprint(self) -> None:
        step = RegenerateStep(
            "palabras",
            "palabras",
            ("Catalog/palabras_inventario.json", "Files/regenerate_lib.py"),
            ("Catalog/palabras_inventario.json",),
            lambda: 0,
        )
        fps = step_input_fingerprint(step)
        self.assertNotIn("Catalog/palabras_inventario.json", fps)
        self.assertIn("Files/regenerate_lib.py", fps)

    def test_invalidate_cache_sees_rewritten_output(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "out.json"
            target.write_text("a", encoding="utf-8")
            cache: dict[str, str] = {}
            with patch("regenerate_lib.ROOT", root):
                first = fingerprint_paths(("out.json",), cache)
                target.write_text("b", encoding="utf-8")
                stale = fingerprint_paths(("out.json",), cache)
                self.assertEqual(first, stale)
                invalidate_fingerprint_cache(("out.json",), cache)
                fresh = fingerprint_paths(("out.json",), cache)
            self.assertNotEqual(first, fresh)

    def test_snapshot_realigns_inputs_after_later_rewrite(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = root / "hub.json"
            hub.write_text("v1", encoding="utf-8")
            step = RegenerateStep(
                "individuales",
                "individuales",
                ("hub.json",),
                ("out.json",),
                lambda: 0,
            )
            (root / "out.json").write_text("ok", encoding="utf-8")
            state: dict = {"version": 1, "steps": {}}
            with patch("regenerate_lib.ROOT", root):
                record_step_success(step, state)
                hub.write_text("v2", encoding="utf-8")
                needs, reason = step_needs_run(
                    step, state=state, force=False, upstream_dirty=False
                )
                self.assertTrue(needs)
                self.assertIn("inputs changed", reason)
                snapshot_state_fingerprints([step], state)
                needs, reason = step_needs_run(
                    step, state=state, force=False, upstream_dirty=False
                )
            self.assertFalse(needs)
            self.assertEqual(reason, "up to date")

    def test_load_state_missing_file(self) -> None:
        with patch("regenerate_lib.STATE_PATH", Path("/nonexistent/state.json")):
            data = load_state()
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["steps"], {})

    def test_load_state_bad_json(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text("{not json", encoding="utf-8")
            with patch("regenerate_lib.STATE_PATH", path):
                data = load_state()
            self.assertEqual(data["steps"], {})

    def test_clear_runtime_caches_leaves_foreign_disk_caches(self) -> None:
        from catalog_lib import ROOT, clear_runtime_caches

        cache = ROOT / ".mypy_cache"
        created = not cache.exists()
        cache.mkdir(exist_ok=True)
        marker = cache / "marker_keep.txt"
        marker.write_text("tmp", encoding="utf-8")
        try:
            clear_runtime_caches()
            self.assertTrue(marker.exists())
        finally:
            if marker.exists():
                marker.unlink()
            if created and cache.exists() and not any(cache.iterdir()):
                cache.rmdir()

    def test_propia_cache_borra_solo_su_bytecode(self) -> None:
        import tempfile

        from propia_cache import borrar_bytecode_de

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cache = base / "__pycache__"
            cache.mkdir()
            propio = base / "alpha.py"
            propio.write_text("# alpha\n", encoding="utf-8")
            propio_pyc = cache / "alpha.cpython-314.pyc"
            ajeno_pyc = cache / "beta.cpython-314.pyc"
            propio_pyc.write_bytes(b"own")
            ajeno_pyc.write_bytes(b"other")
            borrar_bytecode_de(propio)
            self.assertFalse(propio_pyc.exists())
            self.assertTrue(ajeno_pyc.exists())
            self.assertTrue(cache.exists())


if __name__ == "__main__":
    unittest.main()
