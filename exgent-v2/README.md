# Generator with the non-exclusive reading of `StateOr`

This folder holds the generator that lets several states of a flat `StateOr` be active together. The TCOF runtime allows exactly one. The manuscript reports both readings in RQ1: the models of this generator reproduce the 56 reference values in `experiments/results/dtmc.csv`, and the checks against TCOF then show that the reading is wrong. The corrected generator is in [`validation/corrected/exgent-v2`](../validation/corrected/exgent-v2/), and the generator that the manuscript describes is in [`exgent/`](../exgent/README.md).

The sources in this folder are not edited by any experiment. Their hashes are recorded in `validation/package_manifest.json`.

## Layout

```
src/exgent2/     Java sources (Extract, Transform, Expr, Model, Xmi, Json, Main)
metamodels/      Ecore metamodels of the source and target models
specs/           abstraction specifications: firebrigade.json (ProtectScenario), smarthome.json (SmartHomeScenario)
sim/             reference simulators (Python)
experiments/     run_all.py (harness) and results/dtmc.csv (the 56 reference values)
```

The Scala inputs are `../scenarios/ProtectScenario.scala` (unchanged TCOF scenario) and `../scenarios/SmartHomeScenario.scala` (written for this study in TCOF style).

## Build and run

```bash
mkdir -p build && javac -d build -cp "../lib/*" src/exgent2/*.java
java -cp "../lib/*:build" exgent2.Main --spec specs/firebrigade.json --mode aware --encoding counting --out out/fb
prism out/fb/model.sm out/fb/model.props
```

Options:

- `--mode aware|agnostic` selects the trait bindings or the baseline without them.
- `--encoding product|counting` selects the CTMC encoding.
- `--target ctmc|dtmc` selects the target (default ctmc).
- `--set KEY=VALUE` overrides a scenario or abstraction parameter, e.g. `N=4`.
- `--no-xmi` skips the structural export.

Outputs: `model.sm`, `model.props`, `tcoel.xmi`, `ctmc.xmi`, `trace.csv`, `report.json`.

The Stage 1 scripts in `validation/` rerun this generator; see `validation/README.txt`.
