"""Estado de una partida Rush (sets, skip, timer, respuesta correcta)."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum, auto

from Comun.generador import SETS_FRESCOS, TOTAL_SETS, Celda, TableroRush
from Comun.preferencias import ModoTimer

from propia_cache import registrar_modulo

registrar_modulo(__file__)


class FasePartida(Enum):
    JUGANDO = auto()
    TERMINADA = auto()
    PAUSA = auto()


@dataclass
class SetActivo:
    indice: int  # 0..49
    celdas: tuple[Celda, Celda, Celda]
    es_recirculo: bool


@dataclass(frozen=True)
class PasoMapa:
    """Un set resuelto (o el actual) para el mapa de la run."""

    indice: int  # 0..49
    celdas: tuple[Celda, Celda, Celda]
    # 0..2 = goal elegida, 3 = Skip, None = set en curso sin respuesta.
    eleccion: int | None = None
    acierto: bool | None = None
    # Índices óptimos del scorer en ese set (0..2 y/o 3). Vacío si aún no se resolvió.
    correctas: tuple[int, ...] = ()
    es_recirculo: bool = False


@dataclass
class PartidaRush:
    tablero: TableroRush
    duracion_s: float = 30 * 60
    restante_s: float = 30 * 60
    transcurrido_s: float = 0.0
    modo_timer: ModoTimer = "countdown"
    completados: int = 0
    skips: int = 0
    set_actual: int = 0
    puede_skip: bool = True
    ultimo_fue_skip: bool = False
    abandonado: bool = False
    # Índice(s) óptimo(s): 0..2 goals (empates), o (3,) = Skip.
    respuesta_correcta: int = 0
    respuestas_correctas: tuple[int, ...] = (0,)
    fase: FasePartida = FasePartida.JUGANDO
    nombre_jugador: str = "Anonimo"
    pendientes_recirculo: list[int] = field(default_factory=list)
    historial: list[str] = field(default_factory=list)
    historial_celdas: list[Celda] = field(default_factory=list)
    historial_pasos: list[PasoMapa] = field(default_factory=list)
    ultima_decision_detalle: str = ""
    _cola_recirculo: list[tuple[Celda, Celda, Celda]] = field(default_factory=list)
    _set_cache: SetActivo | None = None
    _fase_antes_pausa: FasePartida = FasePartida.JUGANDO
    _rng: random.Random = field(default_factory=random.Random)
    _max_valor_por_id: dict[int, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.restante_s = max(0.0, self.duracion_s)
        self.transcurrido_s = 0.0
        # Recirculo = todo el pool de individuales (no solo las 90 del fresco).
        self.pendientes_recirculo = list(range(len(self.tablero.pool)))
        self._max_valor_por_id = self._calcular_max_valores()
        # Sets 31–50: solo umbral máximo (multi-range); menores no recirculan.
        self._solo_max_en_recirculo()
        # Misma seed → mismo orden de trios random en 31–50 (si mismas elecciones).
        self._rng = random.Random(self.tablero.seed)
        self._set_cache = self._construir_set(0)
        self._sortear_correcta()

    def _calcular_max_valores(self) -> dict[int, int]:
        out: dict[int, int] = {}
        for c in self.tablero.pool:
            if c.valor_range is None:
                continue
            prev = out.get(c.objetivo_id)
            if prev is None or c.valor_range > prev:
                out[c.objetivo_id] = c.valor_range
        return out

    def _n_umbrales(self, objetivo_id: int) -> int:
        return sum(
            1
            for c in self.tablero.pool
            if c.objetivo_id == objetivo_id and c.valor_range is not None
        )

    def _es_umbral_maximo(self, celda: Celda) -> bool:
        if celda.valor_range is None:
            return False
        mx = self._max_valor_por_id.get(celda.objetivo_id)
        return mx is not None and celda.valor_range >= mx

    def _cierra_goal_por_max(self, celda: Celda) -> bool:
        """Umbral máximo de una goal multi-range (progressive_ranges)."""
        return self._es_umbral_maximo(celda) and self._n_umbrales(celda.objetivo_id) > 1

    def _retirar_objetivo_entero(self, objetivo_id: int) -> None:
        """Saca todos los umbrales de la goal del pool de recirculo."""
        pool = self.tablero.pool
        self.pendientes_recirculo = [
            idx
            for idx in self.pendientes_recirculo
            if pool[idx].objetivo_id != objetivo_id
        ]

    def _solo_max_en_recirculo(self) -> None:
        """Recirculo (31–50): fijas OK; multi-range solo el umbral máximo."""
        pool = self.tablero.pool
        vivos: list[int] = []
        for idx in self.pendientes_recirculo:
            c = pool[idx]
            if c.valor_range is None:
                vivos.append(idx)
                continue
            mx = self._max_valor_por_id.get(c.objetivo_id)
            if mx is None or c.valor_range >= mx:
                vivos.append(idx)
        self.pendientes_recirculo = vivos

    @property
    def set_vivo(self) -> SetActivo | None:
        return self._set_cache

    @property
    def en_curso(self) -> bool:
        return self.fase is FasePartida.JUGANDO

    @property
    def n_respuestas(self) -> int:
        """Siempre 4 mientras Skip sea infinito (pruebas del algoritmo)."""
        return 4 if self.puede_skip else 3

    def letra_correcta(self) -> str:
        letras = "ABCD"[: self.n_respuestas]
        idx = max(0, min(self.respuesta_correcta, len(letras) - 1))
        return letras[idx]

    def letras_correctas(self) -> tuple[str, ...]:
        letras = "ABCD"[: self.n_respuestas]
        out: list[str] = []
        for idx in self.respuestas_correctas:
            if 0 <= idx < len(letras):
                out.append(letras[idx])
        return tuple(out) if out else (self.letra_correcta(),)

    def _sortear_correcta(self) -> None:
        """v2: scorer hub rush (Z/K/D/B/T) + historial; Skip solo si set feo (RNG)."""
        from Comun.decision import decidir_set

        if self._set_cache is None:
            self.respuesta_correcta = 0
            self.respuestas_correctas = (0,)
            self.ultima_decision_detalle = ""
            return
        decision = decidir_set(
            self._set_cache.celdas,
            set_actual=self.set_actual,
            completados=self.completados,
            historial=self.historial_celdas,
        )
        self.respuesta_correcta = decision.indice_optimo
        self.respuestas_correctas = decision.indices_optimos
        if decision.indice_optimo == 3:
            self.ultima_decision_detalle = decision.motivo_skip
        else:
            empate = ""
            if len(decision.indices_optimos) > 1:
                empate = f" empate={decision.indices_optimos}"
            ev = next(
                e for e in decision.evaluaciones if e.indice == decision.indice_optimo
            )
            self.ultima_decision_detalle = (
                f"goal{ev.indice}={ev.score:.2f} ({ev.detalle}){empate}"
            )

    def pausar(self) -> None:
        if self.fase is FasePartida.JUGANDO:
            self._fase_antes_pausa = self.fase
            self.fase = FasePartida.PAUSA

    def reanudar(self) -> None:
        if self.fase is FasePartida.PAUSA:
            self.fase = FasePartida.JUGANDO

    def tick(self, dt: float) -> None:
        if self.fase is not FasePartida.JUGANDO:
            return
        self.transcurrido_s += dt
        if self.modo_timer == "countdown":
            self.restante_s = max(0.0, self.restante_s - dt)
            if self.restante_s <= 0:
                self.fase = FasePartida.TERMINADA

    def tiempo_mostrar(self) -> float:
        if self.modo_timer == "countup":
            return self.transcurrido_s
        return self.restante_s

    def es_acierto(self, indice_respuesta: int) -> bool:
        return indice_respuesta in self.respuestas_correctas

    def aplicar_respuesta(self, indice_respuesta: int) -> bool:
        """Aplica el efecto tras el feedback. Devuelve si fue acierto."""
        if self.fase is not FasePartida.JUGANDO or self._set_cache is None:
            return False
        acierto = self.es_acierto(indice_respuesta)
        self._registrar_paso_mapa(indice_respuesta, acierto)
        if acierto:
            if indice_respuesta == 3:
                self.skip()
            else:
                self.completar(indice_respuesta)
        else:
            self.pasar_set()
        return acierto

    def _registrar_paso_mapa(self, eleccion: int, acierto: bool) -> None:
        if self._set_cache is None:
            return
        self.historial_pasos.append(
            PasoMapa(
                indice=self._set_cache.indice,
                celdas=self._set_cache.celdas,
                eleccion=eleccion,
                acierto=acierto,
                correctas=tuple(self.respuestas_correctas),
                es_recirculo=self._set_cache.es_recirculo,
            )
        )

    def pasos_mapa(self) -> list[PasoMapa]:
        """Pasos resueltos + set actual (si sigue en curso)."""
        out = list(self.historial_pasos)
        vivo = self._set_cache
        if vivo is not None and self.fase is not FasePartida.TERMINADA:
            if not out or out[-1].indice != vivo.indice:
                out.append(
                    PasoMapa(
                        indice=vivo.indice,
                        celdas=vivo.celdas,
                        eleccion=None,
                        acierto=None,
                        es_recirculo=vivo.es_recirculo,
                    )
                )
        return out

    def completar(self, indice_en_set: int) -> bool:
        if self.fase is not FasePartida.JUGANDO or self._set_cache is None:
            return False
        if not 0 <= indice_en_set < 3:
            return False
        celda = self._set_cache.celdas[indice_en_set]
        self.completados += 1
        self.historial.append(celda.texto)
        self.historial_celdas.append(celda)
        self.ultimo_fue_skip = False
        self._resolver_set(completada=celda)
        self._avanzar_set()
        return True

    def skip(self) -> bool:
        """Avanza de set. Skip ilimitado mientras se prueba el algoritmo."""
        if self.fase is not FasePartida.JUGANDO or self._set_cache is None:
            return False
        if not self.puede_skip:
            return False
        self.skips += 1
        self.ultimo_fue_skip = True
        # No retirar Skip: en pruebas del algoritmo conviene poder saltar siempre.
        # Skip no retira goals (el max debe poder volver a salir).
        self._avanzar_set()
        return True

    def pasar_set(self) -> bool:
        """Fallo: avanza de set sin completar goal ni gastar Skip."""
        if self.fase is not FasePartida.JUGANDO or self._set_cache is None:
            return False
        self.ultimo_fue_skip = False
        self._avanzar_set()
        return True

    def abandonar(self) -> None:
        """Cierra la partida y muestra el resumen (como el TFG)."""
        if self.fase is FasePartida.TERMINADA:
            return
        self.abandonado = True
        self.fase = FasePartida.TERMINADA
        self._set_cache = None

    def _resolver_set(self, *, completada: Celda) -> None:
        """Al completar una goal del set.

        - Umbral máximo multi-range: solo se retira si lo completas (goal entera).
        - Umbral bajo no elegido: se retira del recirculo (no vuelve gratis).
        - Completar N cubre umbrales ≤ N de la misma plantilla.
        """
        vivo = self._set_cache
        if vivo is None:
            return
        if self._cierra_goal_por_max(completada):
            self._retirar_objetivo_entero(completada.objetivo_id)
        else:
            self._quitar_completada(completada)
        # Range bajo del set no elegido → fuera; el max no se toca.
        for c in vivo.celdas:
            if c is completada or c.objetivo_id == completada.objetivo_id:
                continue
            if c.valor_range is not None and not self._es_umbral_maximo(c):
                self._retirar_valor_y_menores(c)

    def _retirar_valor_y_menores(self, celda: Celda) -> None:
        """Saca este umbral y los ≤ de la misma goal (no el máximo)."""
        if celda.valor_range is None:
            return
        oid = celda.objetivo_id
        v = celda.valor_range
        mx = self._max_valor_por_id.get(oid)
        pool = self.tablero.pool
        kept: list[int] = []
        for idx in self.pendientes_recirculo:
            otra = pool[idx]
            vr = otra.valor_range
            if (
                otra.objetivo_id == oid
                and vr is not None
                and vr <= v
                and (mx is None or vr < mx)
            ):
                continue
            kept.append(idx)
        self.pendientes_recirculo = kept

    def _quitar_completada(self, celda: Celda) -> None:
        """Retira la completada y umbrales menores de la misma goal (ya cubiertos)."""
        if self._es_umbral_maximo(celda) and self._n_umbrales(celda.objetivo_id) > 1:
            self._retirar_objetivo_entero(celda.objetivo_id)
            return
        pool = self.tablero.pool
        for idx in list(self.pendientes_recirculo):
            otra = pool[idx]
            if otra is celda:
                self.pendientes_recirculo.remove(idx)
                continue
            if otra.objetivo_id != celda.objetivo_id:
                continue
            if celda.valor_range is None:
                if otra.valor_range is None and otra.texto == celda.texto:
                    self.pendientes_recirculo.remove(idx)
                continue
            # Completar N cubre umbrales ≤ N de la misma plantilla.
            if otra.valor_range is not None and otra.valor_range <= celda.valor_range:
                self.pendientes_recirculo.remove(idx)

    def _avanzar_set(self) -> None:
        siguiente = self.set_actual + 1
        if siguiente >= TOTAL_SETS:
            self.set_actual = TOTAL_SETS
            self._set_cache = None
            self.fase = FasePartida.TERMINADA
            return
        self.set_actual = siguiente
        self._set_cache = self._construir_set(siguiente)
        if self._set_cache is None:
            self.fase = FasePartida.TERMINADA
            return
        self._sortear_correcta()

    def _construir_set(self, indice: int) -> SetActivo | None:
        if indice < SETS_FRESCOS:
            celdas = self.tablero.set_fresco(indice)
            return SetActivo(indice=indice, celdas=celdas, es_recirculo=False)

        rel = indice - SETS_FRESCOS
        while len(self._cola_recirculo) <= rel:
            trio = self._siguiente_trio_recirculo()
            if trio is None:
                break
            self._cola_recirculo.append(trio)
        if rel >= len(self._cola_recirculo):
            return None
        return SetActivo(
            indice=indice,
            celdas=self._cola_recirculo[rel],
            es_recirculo=True,
        )

    def _siguiente_trio_recirculo(self) -> tuple[Celda, Celda, Celda] | None:
        """Sets 31–50: 3 individuales al azar; multi-range solo umbral máximo.

        No repite la misma goal dentro del trio.
        """
        if len(self.pendientes_recirculo) < 3:
            return None
        p = self.tablero.pool
        orden = list(self.pendientes_recirculo)
        self._rng.shuffle(orden)
        elegidos: list[int] = []
        ids: set[int] = set()
        for idx in orden:
            celda = p[idx]
            # Defensa: nunca repartir umbral menor en recirculo.
            if celda.valor_range is not None:
                mx = self._max_valor_por_id.get(celda.objetivo_id)
                if mx is not None and celda.valor_range < mx:
                    continue
            oid = celda.objetivo_id
            if oid in ids:
                continue
            elegidos.append(idx)
            ids.add(oid)
            if len(elegidos) == 3:
                break
        if len(elegidos) < 3:
            return None
        trio = p[elegidos[0]], p[elegidos[1]], p[elegidos[2]]
        for c in trio:
            if self._cierra_goal_por_max(c):
                self._purgar_menores_de(c.objetivo_id)
        return trio

    def _purgar_menores_de(self, objetivo_id: int) -> None:
        mx = self._max_valor_por_id.get(objetivo_id)
        if mx is None:
            return
        pool = self.tablero.pool
        kept: list[int] = []
        for idx in self.pendientes_recirculo:
            otra = pool[idx]
            vr = otra.valor_range
            if otra.objetivo_id == objetivo_id and vr is not None and vr < mx:
                continue
            kept.append(idx)
        self.pendientes_recirculo = kept


def formatear_tiempo(segundos: float) -> str:
    s = max(0, int(segundos))
    m, sec = divmod(s, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"
