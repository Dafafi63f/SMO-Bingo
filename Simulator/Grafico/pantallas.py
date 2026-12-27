"""Pantallas del simulador Rush (menú tipo config del TFG)."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from Comun.emojis_ui import (
    EMOJI_ABANDONAR,
    EMOJI_CAMBIO_VISTA,
    EMOJI_DURACION,
    EMOJI_JUGAR,
    EMOJI_MENU,
    EMOJI_NOMBRE,
    EMOJI_SALIR,
    EMOJI_SEMILLA,
    EMOJI_TIMER,
    etiqueta,
)
from Comun.generador import TOTAL_SETS, generar_tablero_valido
from Comun.goals import SetCombined
from Comun.partida import FasePartida, PartidaRush, formatear_tiempo
from Comun.preferencias import (
    DURACION_MIN_DEFECTO,
    MODO_TIMER_DEFECTO,
    ModoTimer,
    clamp_duracion_min,
    cargar_preferencias,
    emojis_habilitados,
    guardar_informes_txt_habilitados,
    nombre_efectivo,
)
from Comun.rutas import etiqueta_dir_datos_jugador
from Grafico.barra import (
    ALTURA_BARRA_PARTIDA,
    dibujar_barra_estado_partida,
    dibujar_hint_controles,
)
from Grafico.feedback_partida import (
    dibujar_mensaje_feedback,
    evento_salta_espera,
    feedback_debe_avanzar,
    marcar_botones_tras_respuesta,
    marcar_inicio_feedback,
)
from Grafico.tema import (
    ALTO,
    ALTO_ICONO_FIJO,
    ANCHO,
    COLOR_ACENTO,
    COLOR_AVISO,
    COLOR_BOTON,
    COLOR_CARTA_SUBTEXTO,
    COLOR_CARTA_TEXTO,
    COLOR_FONDO,
    COLOR_OK,
    COLOR_PANEL,
    COLOR_TEXTO,
    COLOR_TEXTO_PANEL,
    COLOR_TITULO,
    MARGEN,
    Y_ICONOS_FIJOS,
    Y_INICIO_TITULO,
)
from Grafico.texto import dibujar_texto, dibujar_texto_centro
from Grafico.ui import (
    Boton,
    BotonOpcion,
    CampoTexto,
    MARGEN_INFERIOR_BOTONES,
    capturar,
    dibujar_caja_valor_ciclo,
    dibujar_panel,
    dibujar_texto_multilinea,
    posicionar_botones_fila,
    rect_boton_etiqueta,
    tooltip_de_botones,
)

from propia_cache import registrar_modulo

registrar_modulo(__file__)

# Espaciado del menú (ConfigOpcionesLibre del TFG).
PADDING_PANEL = 14
GAP_TRAS_TITULO = 32  # subtítulo centrado en Y_INICIO_TITULO + 32
GAP_META_PANEL = 24  # subtítulo → panel (≈ +24+20 del TFG vía Y fijo)
GAP_PANEL_HINT = 16
GAP_PANEL_BTNS = 24
GAP_EMOJI_TEXTO = "  "
ALTO_FILA = 48
GAP_FILA = 6
ALTO_CTRL = 36
ANCHO_BTN_CICLO = 40
GAP_CICLO = 8
X_ETIQUETA = MARGEN + 36
X_CONTROLES = MARGEN + 36 + 300 + 16
PADDING_CTRL_DER = 28
MARGEN_PANEL_H = 16
ALTO_BTN_MENU = 48

# Layout de partida tipo TFG (pantallas.py / libre).
# ALTURA_BARRA_PARTIDA vive en barra.py (compartida con mapa).
GAP_BAJO_BARRA_PARTIDA = 20
Y_PANEL_PREGUNTA = ALTURA_BARRA_PARTIDA + GAP_BAJO_BARRA_PARTIDA
ALTO_PANEL_PREGUNTA = 150
ALTO_OPCION_PARTIDA = 64
SEP_OPCIONES_PARTIDA = 8
GAP_TRAS_PANEL_PARTIDA = 12
ALTO_BARRA_PROGRESO_PARTIDA = 8
GAP_TRAS_BARRA_PROGRESO = 10
PREGUNTA_RUSH = "¿Qué goal eliges?"


def rect_enunciado_panel_pregunta(panel: pygame.Rect, *, con_meta: bool) -> pygame.Rect:
    """Área del enunciado dentro del panel (con o sin línea de metadatos)."""
    if con_meta:
        return pygame.Rect(panel.x + 8, panel.y + 36, panel.width - 16, panel.height - 44)
    return pygame.Rect(panel.x + 8, panel.y + 10, panel.width - 16, panel.height - 18)



class Pantalla:
    def entrar(self) -> None:
        return None

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        return None

    def actualizar(self, dt: float) -> None:
        return None

    def dibujar(self, superficie: pygame.Surface) -> None:
        return None

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        """Ayuda bajo el cursor (la app la dibuja al final del frame)."""
        return None

    def en_partida(self) -> bool:
        return False

    def titulo_pausa(self) -> str:
        return "Simulador Rush"


class PantallaMenu(Pantalla):
    """Configuración de partida Rush (filas de opciones como en el TFG)."""

    def titulo_pausa(self) -> str:
        return "Opciones de partida"

    def __init__(
        self,
        fuentes: dict[str, pygame.font.Font],
        combined: SetCombined,
        al_jugar: Callable[[str, int, float, ModoTimer], None],
        al_salir: Callable[[], None],
    ) -> None:
        self.fuentes = fuentes
        self.combined = combined
        self.al_jugar = al_jugar
        self.al_salir = al_salir
        prefs = cargar_preferencias()
        self.duracion_min = DURACION_MIN_DEFECTO
        self.modo_timer: ModoTimer = MODO_TIMER_DEFECTO
        self.mensaje = ""

        self.campo_nombre = CampoTexto(
            pygame.Rect(0, 0, 200, ALTO_CTRL),
            texto_inicial=prefs.nombre_jugador,
            placeholder="Tu nombre",
            longitud_max=20,
        )
        self.campo_seed = CampoTexto(
            pygame.Rect(0, 0, 200, ALTO_CTRL),
            texto_inicial="",
            placeholder="Aleatoria",
            longitud_max=12,
            solo_digitos=True,
        )
        self.botones_ciclo: dict[str, tuple[Boton, Boton]] = {}
        self._y_fila: dict[str, int] = {}
        self.panel = pygame.Rect(0, 0, 0, 0)
        self._y_hint = 0
        self.boton_jugar = Boton(
            etiqueta("Jugar", EMOJI_JUGAR),
            pygame.Rect(0, 0, 180, 48),
            self._jugar,
            tooltip="Genera el tablero Rush e inicia la partida.",
        )
        self.boton_salir = Boton(
            etiqueta("Salir", EMOJI_SALIR),
            pygame.Rect(0, 0, 180, 48),
            al_salir,
            tooltip="Cierra el simulador.",
        )
        self._reconstruir_layout()

    def _filas(self) -> list[str]:
        return ["nombre", "seed", "timer", "duracion"]

    def _y_cabecera(self) -> tuple[int, int, int]:
        """(y_centro_titulo, y_centro_sub, y_panel). Título centrado; subtítulo debajo."""
        y_titulo = Y_INICIO_TITULO
        h_tit = self.fuentes["titulo"].get_height()
        # Aire bajo el título real (no offset fijo +32: con Cambria rozaba el subtítulo).
        y_sub = y_titulo + h_tit // 2 + 10
        h_sub = self.fuentes["peque"].get_height()
        y_panel = y_sub + h_sub // 2 + 24 + 20
        return y_titulo, y_sub, y_panel

    def _reconstruir_layout(self) -> None:
        _yt, _ys, y_panel = self._y_cabecera()
        n_filas = len(self._filas())
        alto_filas = n_filas * ALTO_FILA + max(0, n_filas - 1) * GAP_FILA
        alto_panel = PADDING_PANEL + alto_filas + PADDING_PANEL
        self.panel = pygame.Rect(
            MARGEN + MARGEN_PANEL_H,
            y_panel,
            ANCHO - 2 * (MARGEN + MARGEN_PANEL_H),
            alto_panel,
        )

        y = self.panel.y + PADDING_PANEL
        self._y_fila.clear()
        self.botones_ciclo.clear()
        for fid in self._filas():
            self._y_fila[fid] = y
            if fid in ("timer", "duracion"):
                izq, _, der = self._rects_ciclo(y)

                def _ciclo_menos(f: str = fid) -> None:
                    self._ciclar(f, -1)

                def _ciclo_mas(f: str = fid) -> None:
                    self._ciclar(f, 1)

                self.botones_ciclo[fid] = (
                    Boton(
                        "◀",
                        izq,
                        _ciclo_menos,
                        tooltip="Valor anterior",
                    ),
                    Boton(
                        "▶",
                        der,
                        _ciclo_mas,
                        tooltip="Valor siguiente",
                    ),
                )
            y += ALTO_FILA + GAP_FILA

        for fid, campo in (("nombre", self.campo_nombre), ("seed", self.campo_seed)):
            y = self._y_fila[fid] + (ALTO_FILA - ALTO_CTRL) // 2
            campo.rect = pygame.Rect(
                X_CONTROLES,
                y,
                self._ancho_zona_ctrl(),
                ALTO_CTRL,
            )

        self._y_hint = self.panel.bottom + GAP_PANEL_HINT

        etq_jugar = etiqueta("Jugar", EMOJI_JUGAR)
        etq_salir = etiqueta("Salir", EMOJI_SALIR)
        self.boton_jugar.etiqueta = etq_jugar
        self.boton_salir.etiqueta = etq_salir
        h_hint = self.fuentes["peque"].get_height()
        y_botones = self._y_hint + h_hint + GAP_PANEL_BTNS
        y_pie_max = ALTO - MARGEN_INFERIOR_BOTONES
        self.boton_jugar.rect = rect_boton_etiqueta(
            etq_jugar,
            self.fuentes["boton"],
            y=y_botones,
            x_centro=ANCHO // 2 - 130,
            ancho_min=180,
            alto_min=ALTO_BTN_MENU,
        )
        self.boton_salir.rect = rect_boton_etiqueta(
            etq_salir,
            self.fuentes["boton"],
            y=y_botones,
            x_centro=ANCHO // 2 + 130,
            ancho_min=180,
            alto_min=ALTO_BTN_MENU,
        )
        if self.boton_jugar.rect.bottom > y_pie_max:
            self.boton_jugar.rect.midbottom = (ANCHO // 2 - 130, y_pie_max)
            self.boton_salir.rect.midbottom = (ANCHO // 2 + 130, y_pie_max)

    def _ancho_zona_ctrl(self) -> int:
        return max(ANCHO_BTN_CICLO * 2 + GAP_CICLO * 2 + 80, self.panel.right - PADDING_CTRL_DER - X_CONTROLES)

    def _rects_ciclo(self, fila_y: int) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        ancho = self._ancho_zona_ctrl()
        y = fila_y + (ALTO_FILA - ALTO_CTRL) // 2
        izq = pygame.Rect(X_CONTROLES, y, ANCHO_BTN_CICLO, ALTO_CTRL)
        der = pygame.Rect(X_CONTROLES + ancho - ANCHO_BTN_CICLO, y, ANCHO_BTN_CICLO, ALTO_CTRL)
        val = pygame.Rect(
            izq.right + GAP_CICLO,
            y,
            der.x - izq.right - 2 * GAP_CICLO,
            ALTO_CTRL,
        )
        return izq, val, der

    def _ciclar(self, fid: str, sentido: int) -> None:
        if fid == "timer":
            self.modo_timer = "countup" if self.modo_timer == "countdown" else "countdown"
            return
        if fid == "duracion":
            if self.modo_timer == "countup":
                return
            self.duracion_min = clamp_duracion_min(self.duracion_min + 5 * sentido)

    def _etiqueta_fila(self, fid: str) -> str:
        mapa = {
            "nombre": ("Nombre:", EMOJI_NOMBRE),
            "seed": ("Semilla:", EMOJI_SEMILLA),
            "timer": ("Temporizador:", EMOJI_TIMER),
            "duracion": ("Duración:", EMOJI_DURACION),
        }
        texto, emo = mapa[fid]
        from Comun.preferencias import emojis_habilitados

        if not emojis_habilitados():
            return texto
        simbolo = emo.elegir() if hasattr(emo, "elegir") else str(emo)
        return f"{simbolo}{GAP_EMOJI_TEXTO}{texto}"

    def _valor_ciclo(self, fid: str) -> str:
        if fid == "timer":
            return "Cuenta atrás" if self.modo_timer == "countdown" else "Cuenta adelante"
        if fid == "duracion":
            if self.modo_timer == "countup":
                return "Sin límite"
            return f"{self.duracion_min} min"
        return ""

    def _jugar(self) -> None:
        seed_txt = self.campo_seed.texto.strip()
        if seed_txt:
            try:
                seed = int(seed_txt)
            except ValueError:
                self.mensaje = "Semilla inválida."
                return
        else:
            seed = -1
        nombre = nombre_efectivo(self.campo_nombre.texto)
        dur = clamp_duracion_min(self.duracion_min)
        # Timer/duración son de esta run; el nombre se guarda solo en Opciones (TFG).
        self.mensaje = ""
        dur_s = float(dur * 60) if self.modo_timer == "countdown" else 0.0
        self.al_jugar(nombre, seed, dur_s, self.modo_timer)

    def _botones_todos(self) -> list[Boton]:
        out = [self.boton_jugar, self.boton_salir]
        for par in self.botones_ciclo.values():
            out.extend(par)
        return out

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if evento.type == pygame.MOUSEMOTION:
            for b in self._botones_todos():
                # Duración inactiva en count-up.
                if self.modo_timer == "countup":
                    izq, der = self.botones_ciclo.get("duracion", (None, None))
                    if b is izq or b is der:
                        b.activo = False
                    else:
                        b.activo = True
                else:
                    b.activo = True
                b.actualizar_hover(evento.pos)
            return

        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for campo in (self.campo_nombre, self.campo_seed):
                if campo.rect.collidepoint(evento.pos):
                    self.campo_nombre.activo = campo is self.campo_nombre
                    self.campo_seed.activo = campo is self.campo_seed
                    return
            self.campo_nombre.desactivar()
            self.campo_seed.desactivar()
            for b in self._botones_todos():
                if b.manejar_click(evento.pos):
                    return
            return

        if evento.type != pygame.KEYDOWN:
            return
        if evento.key == pygame.K_TAB:
            if self.campo_nombre.activo:
                self.campo_nombre.desactivar()
                self.campo_seed.activo = True
            elif self.campo_seed.activo:
                self.campo_seed.desactivar()
                self.campo_nombre.activo = True
            else:
                self.campo_nombre.activo = True
            return
        if evento.key == pygame.K_RETURN:
            # Con foco: solo quitar foco (como TFG). Sin foco: jugar.
            if self.campo_nombre.activo or self.campo_seed.activo:
                self.campo_nombre.desactivar()
                self.campo_seed.desactivar()
                return
            self._jugar()
            return
        if self.campo_nombre.activo:
            self.campo_nombre.manejar_evento(evento)
        elif self.campo_seed.activo:
            self.campo_seed.manejar_evento(evento)

    def dibujar(self, superficie: pygame.Surface) -> None:
        superficie.fill(COLOR_FONDO)
        y_titulo, y_sub, _ = self._y_cabecera()
        dibujar_texto_centro(
            superficie,
            "Simulador Rush",
            (ANCHO // 2, y_titulo),
            self.fuentes["titulo"],
            COLOR_TITULO,
            bold=True,
        )
        dibujar_texto_centro(
            superficie,
            "Opciones de partida",
            (ANCHO // 2, y_sub),
            self.fuentes["peque"],
            COLOR_TEXTO,
        )

        dibujar_panel(superficie, self.panel, color=COLOR_BOTON)

        for fid in self._filas():
            y = self._y_fila[fid]
            fuente_lbl = self.fuentes["menu"]
            dibujar_texto(
                superficie,
                self._etiqueta_fila(fid),
                fuente_lbl,
                COLOR_CARTA_TEXTO,
                topleft=(
                    X_ETIQUETA,
                    y + (ALTO_FILA - fuente_lbl.get_height()) // 2,
                ),
            )
            if fid in ("nombre", "seed"):
                campo = self.campo_nombre if fid == "nombre" else self.campo_seed
                campo.dibujar(superficie, self.fuentes["menu"])
            else:
                izq, val, der = self._rects_ciclo(y)
                par = self.botones_ciclo[fid]
                if fid == "duracion" and self.modo_timer == "countup":
                    par[0].activo = False
                    par[1].activo = False
                else:
                    par[0].activo = True
                    par[1].activo = True
                par[0].rect = izq
                par[1].rect = der
                par[0].dibujar(superficie, self.fuentes["menu"])
                par[1].dibujar(superficie, self.fuentes["menu"])
                dibujar_caja_valor_ciclo(
                    superficie, val, self._valor_ciclo(fid), self.fuentes["cuerpo"]
                )

        if self.mensaje:
            dibujar_texto(
                superficie,
                self.mensaje,
                self.fuentes["peque"],
                COLOR_AVISO,
                midtop=(ANCHO // 2, self._y_hint),
            )
        else:
            dibujar_texto(
                superficie,
                (
                    f"{self.combined.set_name} · {len(self.combined.objectives)} objetivos.  "
                    "Cuenta atrás: acaba en 0.   Cuenta adelante: sin límite."
                ),
                self.fuentes["peque"],
                COLOR_TEXTO_PANEL,
                midtop=(ANCHO // 2, self._y_hint),
            )
        self.boton_jugar.etiqueta = etiqueta("Jugar", EMOJI_JUGAR)
        self.boton_salir.etiqueta = etiqueta("Salir", EMOJI_SALIR)
        self.boton_jugar.dibujar(superficie, self.fuentes["menu"])
        self.boton_salir.dibujar(superficie, self.fuentes["menu"])

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        return tooltip_de_botones(self._botones_todos())


class PantallaPartida(Pantalla):
    """Partida Rush en formato pregunta TFG: barra + panel enunciado + A–D."""

    def __init__(
        self,
        fuentes: dict[str, pygame.font.Font],
        partida: PartidaRush,
        al_menu: Callable[[], None],
        *,
        al_repetir: Callable[[], None] | None = None,
        al_nueva: Callable[[], None] | None = None,
        al_mapa: Callable[[], None] | None = None,
    ) -> None:
        self.fuentes = fuentes
        self.partida = partida
        self.al_menu = al_menu
        self.al_repetir = al_repetir or al_menu
        self.al_nueva = al_nueva or al_menu
        self.al_mapa = al_mapa
        self.botones_opcion: list[BotonOpcion] = []
        self._botones_fin: list[Boton] = []
        self._set_dibujado = -1
        self._historial_guardado = False
        self._mensaje_fin = ""
        self._en_feedback = False
        self._feedback_acierto = False
        self._pendiente_indice: int | None = None
        self._inicio_feedback = 0.0
        etq_abd = etiqueta("Abandonar", EMOJI_ABANDONAR)
        self.boton_abandonar = Boton(
            etq_abd,
            rect_boton_etiqueta(
                etq_abd,
                self.fuentes["peque"],
                y=Y_ICONOS_FIJOS,
                x_centro=ANCHO - MARGEN - 70,
                ancho_min=120,
                alto_min=ALTO_ICONO_FIJO,
            ),
            self._abandonar,
            tooltip="Termina la partida y muestra el resumen.",
        )
        self.boton_abandonar.rect.topright = (ANCHO - MARGEN, Y_ICONOS_FIJOS)
        # Nombre = vista actual; clic / M cambia a la otra.
        etq_vista = etiqueta("Cartas", EMOJI_CAMBIO_VISTA)
        self.boton_vista = Boton(
            etq_vista,
            rect_boton_etiqueta(
                etq_vista,
                self.fuentes["peque"],
                y=Y_ICONOS_FIJOS,
                x_centro=0,
                ancho_min=110,
                alto_min=ALTO_ICONO_FIJO,
            ),
            self._cambiar_vista,
            tooltip="Vista actual: cartas. Clic o M → mapa.",
        )
        self.boton_vista.rect.topright = (
            self.boton_abandonar.rect.left - 12,
            Y_ICONOS_FIJOS,
        )
        self._crear_botones_fin()
        self._reconstruir_opciones()

    def _crear_botones_fin(self) -> None:
        """Repetir (misma seed) · Nuevo (otra seed) · Guardar informe · Volver."""
        fuente = self.fuentes["menu"]
        filas: list[list[tuple[str, Callable[[], None], str]]] = [
            [
                (
                    etiqueta("Repetir", "🔁"),
                    self.al_repetir,
                    "Misma semilla, duración y temporizador.",
                ),
                (
                    etiqueta("Nuevo", EMOJI_SEMILLA),
                    self.al_nueva,
                    "Otra semilla aleatoria; mismas opciones de timer.",
                ),
            ],
            [
                (
                    etiqueta("Guardar informe", "💾"),
                    self._guardar_informe_manual,
                    f"Escribe un .txt en {etiqueta_dir_datos_jugador()}/.",
                ),
                (
                    etiqueta("Volver al menú", EMOJI_MENU),
                    self.al_menu,
                    "Vuelve al menú principal.",
                ),
            ],
        ]
        self._botones_fin = []
        # Dos filas de botones ancladas al margen inferior.
        y = ALTO - MARGEN - 44 - 52
        for fila in filas:
            botones_fila: list[Boton] = []
            for texto, accion, tip in fila:
                botones_fila.append(
                    Boton(
                        texto,
                        rect_boton_etiqueta(
                            texto, fuente, x_centro=0, y=0, alto_min=44
                        ),
                        accion,
                        tooltip=tip,
                    )
                )
            posicionar_botones_fila(botones_fila, y, x_centro=ANCHO // 2, gap=12)
            self._botones_fin.extend(botones_fila)
            y += 52
    def _abandonar(self) -> None:
        self.partida.abandonar()
        self._guardar_historial_si_procede()

    def _cambiar_vista(self) -> None:
        if self.al_mapa is not None:
            self.al_mapa()

    def _botones_barra_derecha(self) -> list[Boton]:
        return [self.boton_vista, self.boton_abandonar]

    def en_partida(self) -> bool:
        return self.partida.fase in (FasePartida.JUGANDO, FasePartida.PAUSA)

    def titulo_pausa(self) -> str:
        if self.partida.fase is FasePartida.TERMINADA:
            return "Fin de partida Rush"
        return "Partida Rush"

    def _registro_actual(self):
        from Comun.historial import RegistroPartida

        p = self.partida
        sets = (
            TOTAL_SETS
            if p.set_actual >= TOTAL_SETS
            else min(p.set_actual + 1, TOTAL_SETS)
        )
        return RegistroPartida(
            nombre=p.nombre_jugador,
            completados=p.completados,
            sets=sets,
            seed=p.tablero.seed,
            modo_timer=p.modo_timer,
            tiempo_s=p.transcurrido_s,
            duracion_s=p.duracion_s,
            skips=p.skips,
            abandonado=p.abandonado,
        )

    def _guardar_historial_si_procede(self) -> None:
        if self._historial_guardado or self.partida.fase is not FasePartida.TERMINADA:
            return
        from Comun.historial import guardar_registro

        # Historial + stats siempre; .txt automático solo si la opción está activa.
        guardar_registro(self._registro_actual(), auto_informe=True)
        self._historial_guardado = True

    def _guardar_informe_manual(self) -> None:
        from Comun.historial import guardar_informe_txt
        from Comun.rutas import ruta_feedback_para_usuario

        self._guardar_historial_si_procede()
        ruta = guardar_informe_txt(self._registro_actual())
        if ruta is None:
            self._mensaje_fin = "No se pudo guardar el informe."
            return
        self._mensaje_fin = f"Informe guardado: {ruta_feedback_para_usuario(ruta)}"

    def _lineas_resumen_fin(self) -> list[str]:
        """Pocas líneas tipo lineas_resumen_breve del TFG."""
        p = self.partida
        lineas: list[str] = []
        if p.abandonado:
            lineas.append("Partida abandonada (se guarda lo jugado).")
        modo = "cuenta atrás" if p.modo_timer == "countdown" else "cuenta adelante"
        lineas.append(f"Goals completadas: {p.completados}")
        sets_vistos = (
            TOTAL_SETS
            if p.set_actual >= TOTAL_SETS
            else min(p.set_actual + 1, TOTAL_SETS)
        )
        lineas.append(f"Sets: {sets_vistos}/{TOTAL_SETS}  ·  Skips: {p.skips}")
        lineas.append(f"Tiempo: {formatear_tiempo(p.transcurrido_s)} · {modo}")
        lineas.append(f"Semilla: {p.tablero.seed}")
        if guardar_informes_txt_habilitados():
            lineas.append(
                f"También puedes generar un .txt con «Guardar informe» "
                f"({etiqueta_dir_datos_jugador()}/)."
            )
        else:
            lineas.append(
                "Informes auto desactivados en Opciones; "
                "usa «Guardar informe» para uno manual."
            )
        return lineas

    def _y_inicio_opciones(self) -> int:
        y = Y_PANEL_PREGUNTA + ALTO_PANEL_PREGUNTA + GAP_TRAS_PANEL_PARTIDA
        y += ALTO_BARRA_PROGRESO_PARTIDA + GAP_TRAS_BARRA_PROGRESO
        return y

    def _textos_opciones(self) -> list[tuple[str, str]]:
        """(letra, texto). Enunciado completo (= TFG). Sin Skip si está retirado."""
        s = self.partida.set_vivo
        if s is None:
            return []
        out: list[tuple[str, str]] = []
        for i, celda in enumerate(s.celdas):
            out.append(("ABC"[i], celda.texto))
        if self.partida.puede_skip:
            out.append(("D", "Skip"))
        return out

    def _reconstruir_opciones(self) -> None:
        self.botones_opcion = []
        self._set_dibujado = self.partida.set_actual
        filas = self._textos_opciones()
        if not filas:
            return
        y = self._y_inicio_opciones()
        ancho = ANCHO - 2 * MARGEN
        for letra, texto in filas:
            rect = pygame.Rect(MARGEN, y, ancho, ALTO_OPCION_PARTIDA)
            if letra == "D":
                al_pulsar: Callable[[], None] = self._elegir_skip
            else:
                idx = "ABC".index(letra)
                al_pulsar = capturar(self._elegir_goal, idx)
            self.botones_opcion.append(BotonOpcion(letra, texto, rect, al_pulsar))
            y += ALTO_OPCION_PARTIDA + SEP_OPCIONES_PARTIDA
        self._actualizar_estado_opciones()

    def _actualizar_estado_opciones(self) -> None:
        jugando = self.partida.fase is FasePartida.JUGANDO and not self._en_feedback
        for b in self.botones_opcion:
            if self._en_feedback:
                continue
            b.activo = jugando

    def indice_feedback(self) -> int | None:
        """Índice A–D pendiente de confirmar (compartido cartas/mapa)."""
        return self._pendiente_indice if self._en_feedback else None

    def responder(self, indice: int) -> None:
        """Colorea feedback; avanza tras espera TFG (o Enter/Espacio/clic)."""
        if self.partida.fase is not FasePartida.JUGANDO:
            return
        if self._en_feedback:
            self._cerrar_feedback_y_aplicar()
            return
        self._iniciar_feedback(indice)

    def _iniciar_feedback(self, indice: int) -> None:
        if self._en_feedback or self.partida.fase is not FasePartida.JUGANDO:
            return
        if not 0 <= indice < len(self.botones_opcion):
            return
        letra_elegida = self.botones_opcion[indice].letra
        acierto = self.partida.es_acierto(indice)
        marcar_botones_tras_respuesta(
            self.botones_opcion,
            letras_correctas=self.partida.letras_correctas(),
            letra_elegida=letra_elegida,
            acierto=acierto,
        )
        self._en_feedback = True
        self._feedback_acierto = acierto
        self._pendiente_indice = indice
        self._inicio_feedback = marcar_inicio_feedback()

    def _cerrar_feedback_y_aplicar(self) -> None:
        if not self._en_feedback or self._pendiente_indice is None:
            return
        indice = self._pendiente_indice
        self._en_feedback = False
        self._pendiente_indice = None
        self._inicio_feedback = 0.0
        if self.partida.fase is FasePartida.TERMINADA:
            return
        self.partida.aplicar_respuesta(indice)
        self._reconstruir_opciones()

    def _elegir_goal(self, indice: int) -> None:
        self.responder(indice)

    def _elegir_skip(self) -> None:
        self.responder(3)

    def manejar_evento(self, evento: pygame.event.Event) -> None:
        if self.partida.fase is FasePartida.TERMINADA:
            if evento.type == pygame.MOUSEMOTION:
                for b in self._botones_fin:
                    b.actualizar_hover(evento.pos)
                return
            if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                for b in self._botones_fin:
                    if b.manejar_click(evento.pos):
                        return
                return
            if evento.type == pygame.KEYDOWN and evento.key == pygame.K_ESCAPE:
                self.al_menu()
            return

        if self.partida.fase is FasePartida.PAUSA:
            return

        if self._en_feedback:
            if evento_salta_espera(evento):
                self._cerrar_feedback_y_aplicar()
            return

        if self._set_dibujado != self.partida.set_actual:
            self._reconstruir_opciones()

        if evento.type == pygame.MOUSEMOTION:
            for b in self._botones_barra_derecha():
                b.actualizar_hover(evento.pos)
            for b in self.botones_opcion:
                b.actualizar_hover(evento.pos)
            return

        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for b in self._botones_barra_derecha():
                if b.manejar_click(evento.pos):
                    return
            for b in self.botones_opcion:
                if b.manejar_click(evento.pos):
                    return
            return

        if evento.type != pygame.KEYDOWN:
            return
        teclas_opcion = {
            pygame.K_1: 0,
            pygame.K_KP1: 0,
            pygame.K_a: 0,
            pygame.K_2: 1,
            pygame.K_KP2: 1,
            pygame.K_b: 1,
            pygame.K_3: 2,
            pygame.K_KP3: 2,
            pygame.K_c: 2,
            pygame.K_4: 3,
            pygame.K_KP4: 3,
            pygame.K_d: 3,
        }
        idx = teclas_opcion.get(evento.key)
        if idx is None or idx >= len(self.botones_opcion):
            return
        boton = self.botones_opcion[idx]
        if boton.activo and boton.on_click is not None:
            boton.on_click()

    def actualizar(self, dt: float) -> None:
        if self._en_feedback:
            if self.partida.fase is FasePartida.TERMINADA:
                self._en_feedback = False
                self._pendiente_indice = None
                self._inicio_feedback = 0.0
            else:
                self.partida.tick(dt)
                if feedback_debe_avanzar(
                    self._inicio_feedback, acierto=self._feedback_acierto
                ):
                    self._cerrar_feedback_y_aplicar()
            self._guardar_historial_si_procede()
            return
        self.partida.tick(dt)
        self._guardar_historial_si_procede()
        if self._set_dibujado != self.partida.set_actual:
            self._reconstruir_opciones()
        else:
            self._actualizar_estado_opciones()

    def _dibujar_barra_partida(self, superficie: pygame.Surface) -> None:
        dibujar_barra_estado_partida(
            superficie,
            self.fuentes,
            self.partida,
            self._botones_barra_derecha(),
        )

    def tooltip_hover(self) -> tuple[pygame.Rect, str] | None:
        if self.partida.fase is FasePartida.TERMINADA or self.partida.set_vivo is None:
            return tooltip_de_botones(self._botones_fin)
        return tooltip_de_botones(self._botones_barra_derecha())

    def dibujar(self, superficie: pygame.Surface) -> None:
        superficie.fill(COLOR_FONDO)
        p = self.partida

        if p.fase is FasePartida.TERMINADA or p.set_vivo is None:
            self._dibujar_fin(superficie)
            return

        self._dibujar_barra_partida(superficie)

        if self._set_dibujado != p.set_actual and not self._en_feedback:
            self._reconstruir_opciones()

        panel = pygame.Rect(
            MARGEN, Y_PANEL_PREGUNTA, ANCHO - 2 * MARGEN, ALTO_PANEL_PREGUNTA
        )
        dibujar_panel(superficie, panel, color=COLOR_PANEL)
        # Solo el enunciado (sin meta seed / fresco / recirculación: eso es interno).
        area = rect_enunciado_panel_pregunta(panel, con_meta=False)
        fuente_c = self.fuentes["cuerpo"]
        h_txt = fuente_c.get_height()
        y_txt = area.y + max(0, (area.height - h_txt) // 2 - 4)
        dibujar_texto(
            superficie,
            PREGUNTA_RUSH,
            fuente_c,
            COLOR_TITULO,
            topleft=(area.x + 8, y_txt),
        )

        barra_y = Y_PANEL_PREGUNTA + panel.height + GAP_TRAS_PANEL_PARTIDA
        barra_fondo = pygame.Rect(
            MARGEN, barra_y, ANCHO - 2 * MARGEN, ALTO_BARRA_PROGRESO_PARTIDA
        )
        pygame.draw.rect(superficie, (40, 56, 80), barra_fondo, border_radius=4)
        frac = min(1.0, (p.set_actual + 1) / TOTAL_SETS)
        progreso_w = int(barra_fondo.width * frac)
        if progreso_w:
            pygame.draw.rect(
                superficie,
                COLOR_ACENTO,
                pygame.Rect(
                    barra_fondo.x,
                    barra_fondo.y,
                    progreso_w,
                    ALTO_BARRA_PROGRESO_PARTIDA,
                ),
                border_radius=4,
            )

        fuente_op = self.fuentes.get("opcion", self.fuentes["boton"])
        for b in self.botones_opcion:
            b.dibujar(superficie, fuente_op)
        if self._en_feedback and self.botones_opcion:
            dibujar_mensaje_feedback(
                superficie,
                self.fuentes["menu"],
                acierto=self._feedback_acierto,
                y=self.botones_opcion[-1].rect.bottom + 14,
                fuente_pista=self.fuentes.get("peque", self.fuentes["menu"]),
            )
        dibujar_hint_controles(
            superficie,
            self.fuentes["peque"],
            en_feedback=self._en_feedback,
        )

    def _dibujar_fin(self, superficie: pygame.Surface) -> None:
        titulo = "ABANDONO" if self.partida.abandonado else "FIN DE PARTIDA"
        rect_titulo = dibujar_texto_centro(
            superficie,
            titulo,
            (ANCHO // 2, 80),
            self.fuentes["titulo"],
            COLOR_TITULO,
            bold=True,
        )
        y = rect_titulo.bottom + 28
        paso = 42
        dibujar_texto(
            superficie,
            f"Jugador: {self.partida.nombre_jugador}",
            self.fuentes["menu"],
            COLOR_TEXTO,
            midtop=(ANCHO // 2, y),
        )
        y += paso
        for linea in self._lineas_resumen_fin():
            peq = linea.startswith(("También", "Informes auto"))
            fuente = self.fuentes["peque"] if peq else self.fuentes["cuerpo"]
            color = COLOR_AVISO if linea.startswith("Partida abandonada") else COLOR_TEXTO
            if "Goals completadas" in linea:
                color = COLOR_OK
            dibujar_texto(
                superficie,
                linea,
                fuente,
                color,
                midtop=(ANCHO // 2, y),
            )
            y += 34 if peq else paso
        if self._mensaje_fin:
            dibujar_texto(
                superficie,
                self._mensaje_fin,
                self.fuentes["peque"],
                COLOR_OK,
                midtop=(ANCHO // 2, self._botones_fin[0].rect.y - 36),
            )
        for boton in self._botones_fin:
            boton.dibujar(superficie, self.fuentes["menu"])


def crear_fuentes() -> dict[str, pygame.font.Font]:
    from Grafico.fuentes import crear_fuente

    return {
        "titulo": crear_fuente(40, familia="texto", bold=True),
        "opcion": crear_fuente(20, familia="texto"),
        "menu": crear_fuente(24, familia="texto"),
        "cuerpo": crear_fuente(22, familia="texto"),
        "goal": crear_fuente(22, familia="texto", bold=True),
        "normal": crear_fuente(20, familia="texto"),
        "boton": crear_fuente(18, familia="texto", bold=True),
        "peque": crear_fuente(16, familia="texto"),
    }


def crear_partida(
    combined: SetCombined,
    seed: int,
    duracion_s: float,
    *,
    nombre_jugador: str = "Anonimo",
    modo_timer: ModoTimer = "countdown",
) -> PartidaRush:
    from Comun.generador import generar_tablero_valido

    seed_eff = None if seed < 0 else seed
    # Verifica la seed pedida; si no cierra, prueba otras random.
    tablero = generar_tablero_valido(combined, seed=seed_eff)
    return PartidaRush(
        tablero=tablero,
        duracion_s=duracion_s,
        modo_timer=modo_timer,
        nombre_jugador=nombre_jugador,
    )
