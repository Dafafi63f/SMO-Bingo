"""Ejecuta mypy . y borra .mypy_cache al terminar (éxito o error)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".mypy_cache"
_files_str = str(ROOT / "Files")
if _files_str not in sys.path:
    sys.path.insert(0, _files_str)

from propia_cache import registrar_modulo

registrar_modulo(__file__)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = ["mypy", *(args or ["."])]
    try:
        completed = subprocess.run(cmd, cwd=ROOT)
        return int(completed.returncode)
    except FileNotFoundError:
        print("No se encontró mypy en PATH. pip install -r requirements-dev.txt")
        return 1
    finally:
        if CACHE.is_dir():
            shutil.rmtree(CACHE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
