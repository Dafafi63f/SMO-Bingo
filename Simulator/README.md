# Simulador Rush (prototipo)

Simulador local del [modo Rush](https://wiki.lockout.live/lockout/game-modes/rush/) de lockout.live, usando el Combined de este repo.

Arquitectura inspirada en el juego pygame del TFG (`Escape Room`): dominio en `Comun/`, UI en `Grafico/`.

## Arranque

```bash
pip install -r Simulator/requirements.txt
python Simulator/main.py
```

## Qué hay en el prototipo

- Generación: **90 goals** (45 fijas = sin range/1 umbral + 45 variables =
  2+ umbrales, como el hub) → pool de **individuales** (~120) → **90 celdas
  fijas** (sets 1–30). Sin relajaciones: seed inválida → otra.
  ``progressive_ranges`` en orden.

- 50 sets: 1–30 fijos (step 1 eee → step 30 nnn; Lost/Cloud no antes del
  step 10); 31–50 full random del pool − completados (sin restricciones de
  letra). Misma seed + mismas decisiones → idénticos
- Completar 1 de 3 → siguiente set
- Decisión v2: mejor de A/B/C con hub `rush` (Z/K/D/B/T), kingdom,
  disponibilidad e historial; Skip = set feo (RNG raro, no fallo del algoritmo)
- Temporizador countdown / count-up y preferencias locales
- Semilla reproducible + **Rush del día** (📅 / `D`, semilla UTC `DDMMYYYY`)
- Partida en formato pregunta: «¿Qué goal eliges?» + A/B/C[/Skip]
- **Dos vistas de la misma partida** (cartas ↔ mapa): ver sección siguiente
- Barra fija: pausa, diarios, info, **feedback** (📣 / `F`), opciones (ayuda/historial por teclado A/H)
- Margen global `MARGEN=40` px en los cuatro lados (`Grafico/tema.py`)
- Datos locales planos en `Simulator/Data/` (`preferencias.json`, `historial.json`, `feedback_*.txt`, SMTP)
- Feedback al creador (copia local + SMTP opcional vía `Simulator/Data/creador_privado.json`)

## Vistas cartas ↔ mapa (transferible a TFG)

Misma `PartidaRush` en memoria; **M** o el botón de vista (etiqueta = vista actual: «Cartas» / «Mapa») alterna pantallas. Se puede jugar solo en cartas, solo en mapa, o intercalando.

- **Cartas** (= TFG): enunciado y respuestas A–D con texto **completo** (sin abreviar);
  la franja de opción es ancha (casi todo el ancho de ventana).
- **Mapa**: celdas estrechas (grid 4 cols) + subtítulo (reino/categoría); el texto se
  recorta (`texto_goal_ui`: GP, Regionals, Marios/Peaches, NTT, Block; quita reino si ya sale arriba).

| Pieza | Archivo / API | Notas para portar al TFG |
|---|---|---|
| Dominio (sets, skip, timer, pasos) | `Comun/partida.py` (`pasos_mapa`, `aplicar_respuesta`) | Independiente de la UI |
| Vista cartas (pregunta A–D) | `Grafico/pantallas.py` → `PantallaPartida` | `responder(i)` / `indice_feedback()` |
| Vista mapa (grid 4 cols) | `Grafico/mapa.py` → `PantallaMapa` | Cols A/B/C + **D = Skip**; scroll con rueda |
| Orquestación | `Grafico/app.py` → `_toggle_mapa`, `_tras_respuesta_mapa` | Al `TERMINADA` (timer o set 50) vuelve a cartas |
| Barra compartida | `Grafico/barra.py` → `dibujar_barra_estado_partida`, `dibujar_hint_controles` | Timer · OK · set · skips + línea `seed` |
| Márgenes | `Grafico/tema.py` → `MARGEN`, `zona_segura_panel_modal` | Nada pegado a los bordes |

Comportamiento a preservar al migrar:

1. Feedback con espera automática (1.6 s acierto / 2.2 s fallo; Enter/Espacio/clic salta), compartido cartas/mapa.
2. Scroll del mapa **no** se resetea cada frame; solo ancla al final al avanzar de set.
3. Abandonar / fin por tiempo desde el mapa muestran el resumen en cartas.
4. Pista inferior: `Clic A/B/C/D · teclado 1–4 · M cambia de vista`.
5. Mapa: si el umbral tenía solape (p. ej. `m/l`), subtítulo `Sand (M/l)` — MAYÚS = letra del set; minúscula = descartada.

Tests de anclaje (regresión al portar): `Tests/test_simulator_grafico.py` → `TestMapaPartida`.

Utilidades del repo (raíz):

```bash
python utilidades.py                 # default: limpiar-local (Data/ + caches)
python utilidades.py plantilla-smtp  # via Simulator/Comun/utilidades.py
python utilidades.py limpiar-simulador
python utilidades.py limpiar-local
```

Datos del juego: `Simulator/Comun/utilidades.py` (misma API que usa Opciones en el simulador).

## Tests

```bash
pip install -r Simulator/requirements.txt
python -m unittest discover -s Tests -t . -v
```

Cubre dominio (`test_simulator_comun`) y UI básica (`test_simulator_grafico`). Ver `Tests/README.md`.

## Lockout.live vs local

El Combined de `Bingos/` es lo que importa la **página**. El simulador es un
Rush **local** para calibrar datos y practicar decisión; no sustituye ni
certifica el generador oficial.

### En común (sí llega a la página)

| Pieza | Dónde se decide | Qué hace lockout |
|---|---|---|
| Texto, `range`, icons, tags, tooltips | Combined | Tablero / pool |
| `progression` e/m/l/n | `apply_progression_accessibility` (bordes de reino + overrides) | Cuándo **puede** salir en Rush/Ascend/Summit |
| `weighting` 1–100 | misma fórmula: `base(zonas) − pace(reino) − avail − extra` | Sesgo del pool al abrir una zona |
| `progressive_ranges` / `individual_limit` | Combined | Umbrales y repeticiones |
| `board_categories` / `line_categories` + limits | Combined | **Solo Bingo** (cupos tablero/línea) |

Detalle de schema y fórmula de peso: `Bingos/README.md`.

### Solo local (no existe en la página)

| Pieza | Por qué es local |
|---|---|
| Mezcla eee→nnn en 30 sets + recirculo 31–50 | Lockout usa su propio mixer Rush |
| Mazo 45 fijas / 45 variables → pool → 90 celdas | Heurística nuestra; la web no expone esto |
| Techo de reino por set (Lost/Cloud ≥ step 10) | Lockout no tiene “set index”; allí se aproxima con **pace/weighting** |
| Scorer A/B/C/Skip (hub `rush` Z/K/D/B/T) | Entrenamiento / feedback; la web no elige por ti |
| UI pygame, diarios, historial, SMTP, **vista mapa** | Prototipo de juego (mapa = hub TFG a portar) |

### Diferencias a propósito (diseño / límites técnicos)

| Tema | Página | Local | Motivo |
|---|---|---|---|
| Timing fino Mid (Cloud temprano) | Solo `weighting` bajo | + bloqueo por set | Schema lockout = 4 letras; no hay “late Mid” |
| Umbral con solape (`lockout` multi-zona) | Puede salir en cualquiera de esas fases | **Range** ordenado (`progressive_ranges`: umbral bajo antes que alto). **Progression** del solape: elegible en varias letras; al colocar se ancla a la letra del **slot del set** en ese momento (eee→e; eml→cada dual coge la del hueco) | No random: decide la receta del set + orden de ranges |
| Bingo limits | Sí | El generador Rush **ignora** board/line | No aplican a Rush |
| Misma seed → mismo board | En la web, su generador | En el sim, nuestro generador | Algoritmos distintos; no comparar celda a celda |
| Paridad 1:1 con lockout Rush | — | No es objetivo | El Combined debe jugar bien **allí**; el sim valida pacing/decisión |

### Qué falta (y no se va a clonar)

- Backtracking / heurísticas internas del generador oficial.
- Export “tablero sim ↔ partida web” para diff automático.

Si un cambio solo toca `Simulator/`, **no** cambiará partidas reales. Si toca
`Files/apply_progression_accessibility.py` + Combined (+ `regenerate_all`),
sí se nota al reimportar en lockout.live.
