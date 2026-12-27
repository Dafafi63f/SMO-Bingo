# AGENTS.md — SMO Bingo

Instrucciones para un agente que abre **esta carpeta** como workspace.
Leer este archivo entero **antes** de editar, regenerar o commitear.

Respuestas al usuario: **español**.
No abrir `Documents`, `Videojuegos` ni `C:\` como workspace: solo esta raíz.

---

## Encargo actual (27/12/2026)

**Objetivo:** el cierre local ya está hecho (pipeline, CI y docs). Falta **commit y push solo si el usuario lo pide**. Luego, en commits siguientes, curación y pulido. No empezar features nuevas en el commit de cierre.

Último commit en `origin/main`: `3e374db` (2026-09-14).  
Working tree: **sucio**, listo para un commit seguro cuando lo pidan.

### Hechos comprobados ese día

| Pieza | Estado |
|-------|--------|
| Combined en disco | `Bingos/Super Mario Odyssey-Combined-2026-12-27.json` (295 objectives). **Untracked.** Stamp del pipeline (fecha de hoy); el set venía de `2026-10-05`. |
| Combined en git | `Bingos/Super Mario Odyssey-Combined-2026-09-13.json` aparece como **deleted** en el working tree |
| Catálogo | JSON de `Catalog/` regenerados. Audit: 0 CRITICAL, 0 WARN |
| Pipeline | Dry-run: solo stamp (always); resto al día. Huellas del incremental corregidas en `regenerate_lib.py` |
| Simulador | Carpeta `Simulator/` **untracked** (prototipo Rush pygame, cartas↔mapa) |
| CLI raíz | `utilidades.py` **untracked** |
| Rush hub | `Files/rush_meta.py` + `Tests/test_rush_meta.py` **untracked** |
| Tests sim | `Tests/test_simulator_*.py`, `Tests/simulator_support.py` **untracked** |
| CI local | unittest 297 OK, mypy limpio, pre-commit OK (Python **3.14** en este PC) |
| `.gitignore` | Incluye `Simulator/Data/` (sin commit) |
| Docs | README / Catalog / Files alineados: Combined `2026-12-27`, simulador ya no figura como “por crear” |
| Cola zonas | `Catalog/zonas_revision.json` local: **1016** `pendiente`, **0** `ok`. No curar en el commit de cierre |
| Hallazgos | `Catalog/review_findings.json` local: **16** (10 `review`, 6 `info`). No auto-arreglar |
| Secretos | `Simulator/Data/creador_privado.json` existe (SMTP). Está gitignored. **No leer en voz alta, no versionar, no copiar** |
| Python | Repo/CI: **3.12** (`.python-version`, `mypy.ini`). En este PC el usuario quiere el `python` más nuevo (**3.14**). No subir la versión del repo salvo que lo pida |
| Remoto | `https://github.com/Dafafi63f/SMO-Bingo.git` · rama `main` |

### Qué queda

1. **No descartar** el working tree.
2. Si el usuario pide commit/push: comprobar otra vez que **no** entran `Simulator/Data/**`, colas locales, `.regenerate_state.json`, caches. Un commit (o dos: código+datos / docs). No force-push. Tras push a `main`, Release Combined debe publicar el JSON `2026-12-27`.
3. Después: curar `zonas_revision.json` y revisar `review_findings.json`; pulir bugs del simulador.

### Fuera de este encargo (no hacer ahora)

- Curar a mano las 1016 zonas `pendiente` dentro del commit de cierre.
- Reabrir decisiones cerradas del README (Wedding 80, Nature sin tag, tours/paraguas, etc.).
- Clonar el generador oficial de lockout.live ni buscar paridad 1:1.
- Portar la vista mapa al TFG / Escape Room (eso es otro repo).
- Subir Python 3.12 → 3.14 en el repo, salvo que el usuario lo pida.
- Meter LLM, RAG u otras herramientas “de moda” en el bingo.
- Borrar `Simulator/` porque el README viejo lo marcaba como futuro.

---

## Qué es este repo

Respaldo personal del bingo Super Mario Odyssey para [lockout.live](https://lockout.live/).

| Ruta | Rol |
|------|-----|
| `Bingos/Super Mario Odyssey-Combined-YYYY-MM-DD.json` | **Fuente de verdad** del set |
| `Bingos/*Goals*` / Default / All Kingdoms | Referencias oficiales lockout; no son el Combined |
| `Catalog/` | Derivados + algunas fuentes manuales (`goal_lists.json`, `project.json`, zones) |
| `Files/` | Pipeline de sync/export |
| `Simulator/` | Prototipo Rush **local**; no certifica la web |
| `Tests/` | unittest + integridad |
| `utilidades.py` | CLI raíz (colas / limpieza sim) |

Detalle humano: `README.md`. Schema lockout: `Bingos/README.md`. Página vs sim: `Simulator/README.md`.

---

## Invariantes (no romper)

1. **Combined manda** para goals del tablero. Si `goals_referencia` u otro derivado discrepa, se corrige la fuente y se regenera. No se “arregla” el hub a mano.
2. **No editar a mano** JSON derivados (`goals_referencia`, `bingo_groups`, `bingo_lineas`, `goal_icons`, `items_goals`, `lunas-objetivos`, `tags_inventario`, `palabras_inventario`, `goals_individuales`, `capturas_lunas`…). Excepciones habituales: `goal_lists.json`, `project.json`, y **`zonas_inventario.json` para `zone`**.
3. **`zone` solo vive en `zonas_inventario.json`.** No poner zone en `goal_lists` ni en el hub.
4. Tras cambiar Combined o una fuente: `python Files/regenerate_all.py`. Luego audit + tests.
5. `review_findings.py` **lista** sospechos; **no** aplica fixes. Curación humana en la fuente que gane (tablas del README).
6. Colas `zonas_revision.json` y `review_findings.json` son **locales** (gitignored). Regenerar; no subirlas.
7. Un cambio **solo** en `Simulator/` no altera partidas reales de lockout. Un cambio en Combined / `apply_progression_accessibility.py` **sí** se nota al reimportar.
8. El simulador **no** tiene que coincidir celda a celda con la web.
9. Decisiones del README § “Decisiones (no reabrir sin criterio nuevo)” se respetan.
10. Python del repo = **3.12**. Stdlib para el bingo; pygame-ce solo para el simulador.
11. No inventar lunas, tags, zones ni goals. Si falta dato, cola de revisión o preguntar.
12. Secretos SMTP / datos de `Simulator/Data/` no se versionan ni se pegan en el chat.

Quién gana si A ≠ B: tablas de `README.md` § Revisar.

---

## Comandos

```bash
# Juego de datos
python Files/regenerate_all.py
python Files/regenerate_all.py --dry-run
python Files/regenerate_all.py --force

# Revisión (no auto-fix)
python Files/audit_catalog_consistency.py
python Files/review_findings.py --write
python Files/export_zona_revision.py

# Simulador
pip install -r Simulator/requirements.txt
python Simulator/main.py

# Utilidades
python utilidades.py
python utilidades.py limpiar-local

# CI local
pip install -r requirements-dev.txt
python -m unittest discover -s Tests -t . -v
mypy .
pre-commit run --all-files
```

`mypy.ini` usa `mypy_path = Files`. Varios exports tienen `ignore_errors`. No ampliar ignores para silenciar un fallo nuevo del simulador: corregir o acotar con criterio.

---

## Git

- Trabajar en `main` salvo que el usuario pida rama.
- No commitear si el usuario no lo pide.
- No actualizar git config.
- No `--no-verify`.
- No force-push a `main`.
- Mensaje: porqué, no lista de archivos.
- Antes de commit: status + diff + log (estilo: frases cortas, verbo en inglés tipo `Fix` / `Align` / `Add`, como el historial reciente).

Archivos que **nunca** deben entrar: ver `.gitignore` (`Simulator/Data/`, colas, caches, `.env`).

---

## Estilo de cambios

- Diff mínimo. El catálogo ya es denso; no reformatear JSON masivos sin necesidad.
- Docs: no duplicar changelog fuera de `README.md`.
- Tests: si tocas generador, decisión, mapa o hub `rush`, los tests del simulador y `test_rush_meta` tienen que seguir cubriendo el contrato de `Simulator/README.md` (cartas↔mapa).
- UI pygame: verificar de verdad (tests dummy y, si el cambio es visual, arranque). Un screenshot no basta si cambió el flujo.
- `Files/catalog_lib.py` borra al salir `__pycache__` y la carpeta `agent-tools` del proyecto Cursor de SMO. No ampliar ese acoplamiento.

---

## Mapa rápido de lectura

1. Este archivo (encargo + invariantes).
2. `README.md` (flujo, pendientes, decisiones, revisión híbrida).
3. Según la tarea: `Catalog/README.md` · `Bingos/README.md` · `Files/README.md` · `Simulator/README.md` · `Tests/README.md`.
