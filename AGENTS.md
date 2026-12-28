# AGENTS.md — SMO Bingo

Instrucciones para un agente que abre **esta carpeta** como workspace.
Leer este archivo entero **antes** de editar, regenerar o commitear.

Respuestas al usuario: **español**.
No abrir `Documents`, `Videojuegos` ni `C:\` como workspace: solo esta raíz.

---

## Encargo actual (28/12/2026)

**Objetivo:** Combined, catálogo, checks y GitHub CI ya están cerrados en `origin/main`. Siguiente: revisar el simulador Rush. Zonas aparcadas para más adelante. El resto del repo queda cerrado por ahora. Commit/push solo si lo pide.

Último commit publicado: `d181614`.

### Hechos comprobados

| Pieza | Estado |
|-------|--------|
| Combined | `Bingos/Super Mario Odyssey-Combined-2026-12-27.json` (295 objectives), publicado |
| Catálogo | Audit: 0 CRITICAL, 0 WARN |
| Simulador | Prototipo Rush local en `Simulator/` (UI tomada de Escape Room; no portar de vuelta el mapa) |
| CI local | unittest + mypy + basedpyright + pre-commit (Ruff) en Python **3.14** de este PC |
| GitHub CI | Tests #54 y SonarCloud #53 en `d181614`: **success** |
| Cola zonas | `Catalog/zonas_revision.json` ahora **ausente** en disco (gitignored). Regenerar si se cura. El README cita **1016** `pendiente` de la última exportación. Aparcada |
| Hallazgos | `Catalog/review_findings.json` ahora **ausente**. Regenerar con `review_findings.py --write`. No auto-arreglar |
| Secretos | SMTP del autor vive fuera del repo (`~/Privado`). **No buscarlo, no leerlo, no versionarlo, no copiarlo** |
| Python | Repo/CI y este PC: **3.14** (`.python-version`, `mypy.ini`, `sonar.python.version`) |
| Remoto | `https://github.com/Dafafi63f/SMO-Bingo.git` · rama `main` |
| Hermanos | Escape Room es el juego pygame vivo (GitHub al día). TFG local está congelado y **sin remoto**. FECAPA, prácticas, Godot y Música Mix **no** se mezclan aquí |

### Qué queda

1. **No descartar** cambios locales que el usuario no haya pedido tirar.
2. Commit/push solo si el usuario lo pide. No deben entrar `Simulator/Data/**`, colas locales, `.regenerate_state.json` ni caches. No force-push.
3. Siguiente encargo: revisar el simulador. Zonas quedan para el futuro. El resto del proyecto está cerrado por ahora.

### Fuera de este encargo (no hacer ahora)

- Curar a mano las 1016 zonas `pendiente`.
- Reabrir decisiones cerradas del README (Wedding 80, Nature sin tag, tours/paraguas, etc.).
- Clonar el generador oficial de lockout.live ni buscar paridad 1:1.
- Portar la vista mapa al TFG / Escape Room (eso es otro repo).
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
10. Python del repo = **3.14**. Stdlib para el bingo; pygame-ce solo para el simulador.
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
python -m mypy .
basedpyright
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
- Cada `.py` borra al salir solo su bytecode (`propia_cache`). `catalog_lib` limpia solo caches en memoria propias. mypy se lanza con `python -m mypy .`; `.mypy_cache` y `.ruff_cache` los borra el job de CI y `utilidades.py limpiar-caches`. No volver a un barrido global desde un solo módulo.

---

## Mapa rápido de lectura

1. Este archivo (encargo + invariantes).
2. `README.md` (flujo, pendientes, decisiones, revisión híbrida).
3. Según la tarea: `Catalog/README.md` · `Bingos/README.md` · `Files/README.md` · `Simulator/README.md` · `Tests/README.md`.
