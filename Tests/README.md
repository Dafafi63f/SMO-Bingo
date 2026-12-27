# Tests

Suite `unittest` (stdlib) para helpers y consistencia Combined ↔ `Catalog/`
(`test_catalog_files`, `test_combined_integrity`, `test_goals_individuales`,
`test_lockout_merch_icons`, `test_regenerate_lib`, rango/progression, etc.)
y para el **Simulador Rush** (`test_simulator_comun`, `test_simulator_grafico`).

```bash
pip install -r requirements-dev.txt
pip install -r Simulator/requirements.txt   # tests gráficos del simulador
python -m unittest discover -s Tests -t . -v
python -m mypy .
basedpyright
pre-commit run --all-files
```

En GitHub: `.github/workflows/tests.yml` (+ SonarCloud si hay `SONAR_TOKEN`).
El IDE y Basedpyright usan `pyrightconfig.json` (`Files/` y `Simulator/` en el path).

## Simulador

- `test_simulator_comun.py` — semillas, preferencias, historial, generador, partida, emojis, foco.
- `test_simulator_grafico.py` — barra/atajos/menú + **vistas cartas↔mapa** (salta si no hay `pygame-ce`).
  - `TestMapaPartida`: tecla M, 4 columnas (D=Skip), barra compartida, feedback compartido,
    scroll persistente, fin por timer / abandonar desde mapa → resumen en cartas.
- Helper: `simulator_support.py` (añade `Simulator/` al path).

Contrato UI a migrar al TFG: [`Simulator/README.md`](../Simulator/README.md#vistas-cartas--mapa-transferible-a-tfg).

## Notas de convención

- Combined: glob `Super Mario Odyssey-Combined-*.json` (no fijar fecha en el test).
- Zone: asserts contra **`zonas_inventario.json`** (no `goal_lists`).
- Colas locales gitignored (`zonas_revision`, `review_findings`): opcionales; tests hacen `skip` si faltan.

Cambios y pendientes del repo: [`README.md`](../README.md#cambios-recientes).
