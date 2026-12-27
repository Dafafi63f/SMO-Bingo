#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI de utilidades del repo SMO Bingo (raíz).

La lógica del simulador vive en ``Simulator/Comun/utilidades.py`` (como
``persistencia`` del TFG). Este archivo solo orquesta:

LIMPIAR (default)
  • Data/ regenerable (informes, historial, prefs, stats)
  • Nunca toca creador_privado.json (SMTP)
  • Nunca toca colas de revisión (zonas_revision, review_findings)
  • caches (__pycache__, .mypy_cache, .pytest_cache, .ruff_cache, .regenerate_state.json)

REGENERAR
  • stamp Combined (colas de revisión: solo a mano vía Files/*.py)

GENERAR
  • plantilla-smtp → crea creador_privado.json solo si no existe
"""

from __future__ import annotations

import argparse
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIR_FILES = ROOT / "Files"
DIR_SIM = ROOT / "Simulator"
_files_str = str(DIR_FILES)
if _files_str not in sys.path:
    sys.path.insert(0, _files_str)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

FICHERO_REGENERATE_STATE = ".regenerate_state.json"


def _ensure_sim_path() -> None:
    sim = str(DIR_SIM)
    if sim not in sys.path:
        sys.path.insert(0, sim)


def _sim_utilidades():
    _ensure_sim_path()
    import Comun.utilidades as u  # noqa: WPS433

    return u


@dataclass
class ResumenBorrado:
    """Copia local para caches (el simulador usa Comun.utilidades.ResumenBorrado)."""

    borrados: int = 0
    errores: int = 0
    detalle: list[str] = field(default_factory=list)


def _borrar_path(path: Path, resumen: ResumenBorrado) -> None:
    try:
        if path.is_file():
            path.unlink()
            resumen.borrados += 1
            resumen.detalle.append(f"- {path.relative_to(ROOT)}")
        elif path.is_dir():
            shutil.rmtree(path)
            resumen.borrados += 1
            resumen.detalle.append(f"- {path.relative_to(ROOT)}/")
    except OSError as exc:
        resumen.errores += 1
        resumen.detalle.append(f"! {path}: {exc}")


def _stamp_combined() -> int:
    files = str(DIR_FILES)
    if files not in sys.path:
        sys.path.insert(0, files)
    try:
        from catalog_lib import stamp_combined_filename_today

        print(f"OK  Combined -> {stamp_combined_filename_today().name}")
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"ERR Combined: {exc}")
        return 1
    return 0


def regenerar() -> int:
    """Solo stamp del Combined. Colas de revisión: scripts Files/ a mano."""
    return _stamp_combined()


def limpiar_estado_regenerate() -> ResumenBorrado:
    resumen = ResumenBorrado()
    _borrar_path(DIR_FILES / FICHERO_REGENERATE_STATE, resumen)
    return resumen


def limpiar_caches_python() -> ResumenBorrado:
    resumen = ResumenBorrado()
    skip = {".venv", "venv", ".git"}
    for path in ROOT.rglob("__pycache__"):
        if any(part in skip for part in path.parts):
            continue
        _borrar_path(path, resumen)
    for path in ROOT.rglob("*.pyc"):
        if any(part in skip for part in path.parts):
            continue
        if path.is_file():
            _borrar_path(path, resumen)
    for nombre in (".mypy_cache", ".pytest_cache", ".ruff_cache"):
        for path in ROOT.rglob(nombre):
            if any(part in skip for part in path.parts):
                continue
            if path.is_dir():
                _borrar_path(path, resumen)
    return resumen


def limpia_caches() -> ResumenBorrado:
    resumen = limpiar_estado_regenerate()
    extra = limpiar_caches_python()
    resumen.borrados += extra.borrados
    resumen.errores += extra.errores
    resumen.detalle.extend(extra.detalle)
    return resumen


def _imprimir_resumen(titulo: str, resumen) -> int:
    print(titulo)
    for linea in resumen.detalle or []:
        print(f"  {linea}")
    if resumen.borrados == 0 and resumen.errores == 0:
        print("  (nada que borrar)")
    else:
        cola = f"  -> {resumen.borrados} borrados"
        if resumen.errores:
            cola += f", {resumen.errores} errores"
        print(cola)
    return 1 if resumen.errores else 0


def main(argv: list[str] | None = None) -> int:
    u = _sim_utilidades()

    parser = argparse.ArgumentParser(
        description=(
            "Utilidades SMO Bingo. Simulador -> Simulator/Comun/utilidades.py; "
            "catalogo versionado -> Files/regenerate_all.py"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Default: limpiar-local (Data/ regenerable + caches; SMTP y "
            "colas de revision intactas)\n"
            "Regenerar: regenerar (solo stamp Combined)\n"
            "SMTP: plantilla-smtp solo crea el fichero si falta\n"
            "Colas revision: solo a mano "
            "(Files/export_zona_revision.py / review_findings.py)"
        ),
    )
    sub = parser.add_subparsers(dest="cmd", required=False)

    sub.add_parser(
        "regenerar",
        help="stamp Combined (no toca colas de revision)",
    )
    sub.add_parser(
        "limpiar-regenerate-state",
        help="Borra Files/.regenerate_state.json",
    )
    sub.add_parser(
        "limpiar-caches",
        help="Borra .regenerate_state.json + __pycache__ / *.pyc / .mypy_cache / .pytest_cache / .ruff_cache",
    )
    sub.add_parser(
        "limpiar-simulador",
        help="Borra Data/ regenerable (nunca SMTP)",
    )
    sub.add_parser(
        "limpiar-local",
        help="Data/ regenerable + caches (default; SMTP y revision intactos)",
    )
    sub.add_parser(
        "plantilla-smtp",
        help="Crea creador_privado.json solo si no existe",
    )
    sub.add_parser(
        "vaciar-preferencias-simulador",
        help="Borra preferencias.json via Comun.utilidades",
    )
    sub.add_parser(
        "vaciar-historial-simulador",
        help="Borra historial.json via Comun.utilidades",
    )
    sub.add_parser(
        "borrar-feedback-simulador",
        help="Borra feedback_*.txt via Comun.utilidades",
    )

    args = parser.parse_args(argv)
    if not args.cmd:
        args.cmd = "limpiar-local"

    if args.cmd == "regenerar":
        return regenerar()
    if args.cmd == "limpiar-regenerate-state":
        return _imprimir_resumen("Estado regenerate", limpiar_estado_regenerate())
    if args.cmd == "limpiar-caches":
        return _imprimir_resumen("Caches", limpia_caches())
    if args.cmd == "limpiar-simulador":
        return _imprimir_resumen("Simulador", u.limpiar_datos_jugador())
    if args.cmd == "limpiar-local":
        for titulo, res in (
            ("Simulador Data/", u.limpiar_datos_jugador()),
            ("Caches", limpia_caches()),
        ):
            _imprimir_resumen(titulo, res)
        return 0
    if args.cmd == "plantilla-smtp":
        try:
            ruta = u.generar_plantilla_smtp()
        except FileExistsError as exc:
            print(str(exc))
            return 1
        print(f"Plantilla escrita en: {ruta}")
        print("Rellena smtp_password y correos reales.")
        return 0
    if args.cmd == "vaciar-preferencias-simulador":
        return _imprimir_resumen("Preferencias", u.vaciar_preferencias_locales())
    if args.cmd == "vaciar-historial-simulador":
        return _imprimir_resumen("Historial", u.vaciar_historial_local())
    if args.cmd == "borrar-feedback-simulador":
        return _imprimir_resumen("Feedback txt", u.borrar_txt_feedback())
    parser.error(f"Comando desconocido: {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
