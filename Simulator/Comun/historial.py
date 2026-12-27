"""Historial local de partidas Rush e informes .txt opcionales."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from Comun.preferencias import guardar_informes_txt_habilitados
from Comun.rutas import dir_datos, etiqueta_dir_datos_jugador, ruta_historial

from propia_cache import registrar_modulo

registrar_modulo(__file__)

_MAX = 20


def _ruta() -> Path:
    return ruta_historial()


@dataclass
class RegistroPartida:
    nombre: str
    completados: int
    sets: int
    seed: int
    modo_timer: str
    tiempo_s: float
    duracion_s: float
    skips: int = 0
    abandonado: bool = False


def cargar_historial() -> list[RegistroPartida]:
    ruta = _ruta()
    if not ruta.is_file():
        return []
    try:
        data = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    out: list[RegistroPartida] = []
    for raw in data:
        if not isinstance(raw, dict):
            continue
        try:
            out.append(
                RegistroPartida(
                    nombre=str(raw.get("nombre") or "Anonimo"),
                    completados=int(raw.get("completados") or 0),
                    sets=int(raw.get("sets") or 0),
                    seed=int(raw.get("seed") or 0),
                    modo_timer=str(raw.get("modo_timer") or "countdown"),
                    tiempo_s=float(raw.get("tiempo_s") or 0),
                    duracion_s=float(raw.get("duracion_s") or 0),
                    skips=int(raw.get("skips") or 0),
                    abandonado=bool(raw.get("abandonado") or False),
                )
            )
        except (TypeError, ValueError):
            continue
    return out


def guardar_registro(reg: RegistroPartida, *, auto_informe: bool = True) -> None:
    hist = cargar_historial()
    hist.insert(0, reg)
    hist = hist[:_MAX]
    _ruta().write_text(
        json.dumps([asdict(r) for r in hist], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        from Comun.estadisticas import registrar_cierre_partida

        registrar_cierre_partida(
            nombre=reg.nombre,
            goals=reg.completados,
            sets=reg.sets,
            skips=reg.skips,
            seed=reg.seed,
            modo_timer=reg.modo_timer,
            tiempo_s=reg.tiempo_s,
            abandonado=reg.abandonado,
        )
    except OSError:
        pass
    if auto_informe:
        guardar_informe_txt_si_procede(reg)


def guardar_informe_txt_si_procede(reg: RegistroPartida) -> Path | None:
    """Escribe un .txt de cierre si la opción está activa (como el TFG)."""
    if not guardar_informes_txt_habilitados():
        return None
    return guardar_informe_txt(reg)


def guardar_informe_txt(reg: RegistroPartida) -> Path | None:
    """Escribe siempre un informe .txt (botón manual o auto con preferencia)."""
    ahora = datetime.now()
    slug = "".join(c if c.isalnum() else "_" for c in (reg.nombre or "Anonimo"))[:24]
    nombre = f"informe_rush_{slug}_{ahora:%Y%m%d_%H%M%S}_s{reg.seed}.txt"
    destino = dir_datos() / nombre
    modo = "cuenta atrás" if reg.modo_timer == "countdown" else "cuenta adelante"
    estado = "Abandonada" if reg.abandonado else "Completada / tiempo agotado"
    cuerpo = "\n".join(
        [
            "=== INFORME SMO BINGO RUSH ===",
            f"Fecha: {ahora:%Y-%m-%d %H:%M:%S}",
            f"Jugador: {reg.nombre}",
            f"Estado: {estado}",
            f"Semilla: {reg.seed}",
            f"Temporizador: {modo}",
            f"Sets: {reg.sets}",
            f"Completados: {reg.completados}",
            f"Skips: {reg.skips}",
            f"Tiempo (s): {reg.tiempo_s:.1f}",
            f"Duración límite (s): {reg.duracion_s:.1f}",
            f"Carpeta: {etiqueta_dir_datos_jugador()}/",
            "",
        ]
    )
    destino.write_text(cuerpo, encoding="utf-8")
    return destino


def vaciar_historial() -> None:
    ruta = _ruta()
    if ruta.is_file():
        ruta.unlink()
