"""Estadísticas locales agregadas del jugador (partidas Rush)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from Comun.partida import formatear_tiempo
from Comun.rutas import ruta_estadisticas

from propia_cache import registrar_modulo

registrar_modulo(__file__)

__all__ = [
    "cargar_estadisticas",
    "formatear_panel_estadisticas",
    "registrar_cierre_partida",
    "vaciar_estadisticas",
]

_MAX_SESIONES = 80


def _ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hoy_local() -> str:
    return datetime.now().date().isoformat()


def _vacio() -> dict[str, Any]:
    return {
        "totales": {
            "partidas": 0,
            "goals": 0,
            "sets": 0,
            "skips": 0,
            "segundos_jugados": 0,
            "abandonos": 0,
        },
        "records": {
            "mejor_goals": 0,
            "mejor_goals_seed": 0,
            "mas_sets": 0,
            "mejor_ritmo_por_min": 0.0,
        },
        "por_modo_timer": {},
        "sesiones": [],
        "dias_activos": [],
    }


def _cargar_raw() -> dict[str, Any]:
    path = ruta_estadisticas()
    if not path.is_file():
        return _vacio()
    try:
        datos = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _vacio()
    if not isinstance(datos, dict):
        return _vacio()
    base = _vacio()
    for clave, valor in base.items():
        if clave not in datos:
            datos[clave] = valor
    return datos


def _guardar_raw(datos: dict[str, Any]) -> None:
    path = ruta_estadisticas()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def vaciar_estadisticas() -> None:
    _guardar_raw(_vacio())


def cargar_estadisticas() -> dict[str, Any]:
    return _cargar_raw()


def _racha_dias(dias: list[str]) -> int:
    if not dias:
        return 0
    fechas = sorted({d for d in dias if d})
    if not fechas:
        return 0
    mejor = actual = 1
    for i in range(1, len(fechas)):
        try:
            a = datetime.fromisoformat(fechas[i - 1]).date()
            b = datetime.fromisoformat(fechas[i]).date()
        except ValueError:
            continue
        if (b - a).days == 1:
            actual += 1
            mejor = max(mejor, actual)
        else:
            actual = 1
    return mejor


def _semana_iso(fecha_iso: str) -> str:
    try:
        dt = datetime.fromisoformat(fecha_iso.replace("Z", "+00:00"))
    except ValueError:
        return ""
    iso = dt.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _stats_semana(sesiones: list[dict[str, Any]], semana: str) -> tuple[int, int]:
    goals = partidas = 0
    for s in sesiones:
        if _semana_iso(str(s.get("fecha_iso", ""))) != semana:
            continue
        partidas += 1
        goals += int(s.get("goals", 0))
    return partidas, goals


def registrar_cierre_partida(
    *,
    nombre: str,
    goals: int,
    sets: int,
    skips: int,
    seed: int,
    modo_timer: str,
    tiempo_s: float,
    abandonado: bool,
) -> None:
    """Agrega una sesión cerrada (independiente del informe .txt)."""
    datos = _cargar_raw()
    totales = datos.setdefault("totales", {})
    records = datos.setdefault("records", {})
    por_modo = datos.setdefault("por_modo_timer", {})
    sesiones: list[dict[str, Any]] = list(datos.get("sesiones") or [])
    dias: list[str] = list(datos.get("dias_activos") or [])

    dur = max(0, int(tiempo_s))
    totales["partidas"] = int(totales.get("partidas", 0)) + 1
    totales["goals"] = int(totales.get("goals", 0)) + max(0, goals)
    totales["sets"] = int(totales.get("sets", 0)) + max(0, sets)
    totales["skips"] = int(totales.get("skips", 0)) + max(0, skips)
    totales["segundos_jugados"] = int(totales.get("segundos_jugados", 0)) + dur
    if abandonado:
        totales["abandonos"] = int(totales.get("abandonos", 0)) + 1

    modo = modo_timer if modo_timer in ("countdown", "countup") else "countdown"
    bucket = por_modo.setdefault(
        modo, {"partidas": 0, "goals": 0, "sets": 0, "segundos_jugados": 0}
    )
    bucket["partidas"] = int(bucket.get("partidas", 0)) + 1
    bucket["goals"] = int(bucket.get("goals", 0)) + max(0, goals)
    bucket["sets"] = int(bucket.get("sets", 0)) + max(0, sets)
    bucket["segundos_jugados"] = int(bucket.get("segundos_jugados", 0)) + dur

    if goals > int(records.get("mejor_goals", 0)):
        records["mejor_goals"] = goals
        records["mejor_goals_seed"] = seed
    records["mas_sets"] = max(int(records.get("mas_sets", 0)), sets)
    if dur > 0 and goals > 0:
        ritmo = goals / (dur / 60.0)
        if ritmo > float(records.get("mejor_ritmo_por_min", 0)):
            records["mejor_ritmo_por_min"] = round(ritmo, 2)

    sesiones.append(
        {
            "fecha_iso": _ahora_iso(),
            "nombre": nombre,
            "goals": goals,
            "sets": sets,
            "skips": skips,
            "seed": seed,
            "modo_timer": modo,
            "duracion_seg": dur,
            "abandonado": abandonado,
        }
    )
    datos["sesiones"] = sesiones[-_MAX_SESIONES:]

    hoy = _hoy_local()
    if hoy not in dias:
        dias.append(hoy)
    datos["dias_activos"] = sorted(set(dias))[-120:]

    _guardar_raw(datos)


def formatear_panel_estadisticas() -> list[str]:
    """Líneas para el panel Info / Mis estadísticas (estilo TFG)."""
    datos = _cargar_raw()
    totales = datos.get("totales") or {}
    records = datos.get("records") or {}
    sesiones: list[dict[str, Any]] = list(datos.get("sesiones") or [])
    dias: list[str] = list(datos.get("dias_activos") or [])
    por_modo: dict[str, Any] = dict(datos.get("por_modo_timer") or {})

    partidas = int(totales.get("partidas", 0))
    goals = int(totales.get("goals", 0))
    sets = int(totales.get("sets", 0))
    skips = int(totales.get("skips", 0))
    segundos = int(totales.get("segundos_jugados", 0))
    abandonos = int(totales.get("abandonos", 0))
    media_goals = (goals / partidas) if partidas else 0.0

    semana_act = _semana_iso(_ahora_iso())
    semanas = sorted(
        {_semana_iso(str(s.get("fecha_iso", ""))) for s in sesiones if s.get("fecha_iso")}
    )
    semana_prev = ""
    if len(semanas) >= 2 and semanas[-1] == semana_act:
        semana_prev = semanas[-2]
    elif semanas and semanas[-1] != semana_act:
        semana_prev = semanas[-1]
    p_act, g_act = _stats_semana(sesiones, semana_act) if semana_act else (0, 0)
    p_prev, g_prev = _stats_semana(sesiones, semana_prev) if semana_prev else (0, 0)

    lineas: list[str] = [
        "Datos locales (solo en este PC). Se actualizan al cerrar cada partida.",
        "No se borran al salir del juego: usa Opciones → Restablecer estadísticas.",
        "",
        "--- RESUMEN GLOBAL ---",
        f"  Partidas jugadas: {partidas}",
        f"  Goals completadas: {goals} (media {media_goals:.1f}/partida)",
        f"  Sets vistos: {sets}",
        f"  Skips usados: {skips}",
        f"  Abandonos: {abandonos}",
        f"  Tiempo en partida: {formatear_tiempo(float(segundos))}",
        f"  Días con actividad: {len(dias)} (racha máx.: {_racha_dias(dias)} días)",
        "",
        "--- EVOLUCIÓN SEMANAL ---",
        f"  Esta semana: {g_act} goals en {p_act} partidas",
        f"  Semana anterior: {g_prev} goals en {p_prev} partidas",
        "",
        "--- POR TEMPORIZADOR ---",
    ]
    for clave, etiqueta in (("countdown", "Cuenta atrás"), ("countup", "Cuenta adelante")):
        b = por_modo.get(clave) or {}
        lineas.append(
            f"  {etiqueta}: {int(b.get('partidas', 0))} partidas · "
            f"{int(b.get('goals', 0))} goals · "
            f"{formatear_tiempo(float(b.get('segundos_jugados', 0)))}"
        )

    lineas.extend(
        [
            "",
            "--- RÉCORDS ---",
            (
                f"  Mejor run: {int(records.get('mejor_goals', 0))} goals"
                + (
                    f" (seed {int(records.get('mejor_goals_seed', 0))})"
                    if int(records.get("mejor_goals", 0)) > 0
                    else ""
                )
            ),
            f"  Más sets en una partida: {int(records.get('mas_sets', 0))}",
            f"  Mejor ritmo: {float(records.get('mejor_ritmo_por_min', 0)):.2f} goals/min",
        ]
    )
    return lineas
