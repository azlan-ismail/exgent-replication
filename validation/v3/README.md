# Consolidated rerun (manuscript RQ5, and the bundled baseline in RQ4)

This folder reruns the CTMC and DTMC comparison design with the corrected generator (`validation/corrected/exgent-v2`, exclusive `StateOr`) and the corrected reference simulators. It uses seed 20261112 and 3,000 simulation runs per configuration. Baseline code and results elsewhere in the repository are not modified.

The reference simulators are investigator-authored Python programs. They are not the TCOF runtime.

## Run

From the repository root, with Java 17, PRISM 4.9 (`PRISM` environment variable) and Python 3 with numpy and matplotlib:

```bash
python3 validation/v3/run_v3.py --only encodings,conformance,tiebreak
DTMC_ENGINE=-explicit python3 validation/v3/run_v3.py --only dtmc
python3 validation/v3/run_v3.py --only scalability
```

The full run took about seven hours on a two-core machine with 7 GB of memory. Model checking is limited to 1,500 seconds per model in the comparison runs and 600 seconds in the scalability runs.

In the DTMC runs, component-status properties are observed at phase 2 (after resolution) and the comfort event at phase 0 (after the environment step). `run_v3.py` applies this to the generated property files.

## Results

| File | Content |
|---|---|
| `results/encodings.csv` | Product against counting CTMC values and state counts |
| `results/conformance.csv` | CTMC values against the simulators, with trait bindings and with the bundled (trait-agnostic) baseline |
| `results/tiebreak.csv` | Simulator values under stable and random tie-breaking |
| `results/dtmc.csv` | Three-phase DTMC values against the simulators |
| `results/scalability.csv` | States and PRISM time for both CTMC encodings |
| `results/structural.csv` | Ecore validation of every generated model |
| `results/raw/` | Generated models, property files and PRISM logs |
| `results/manifest.json` | Source hashes, seed and run times |
| `run_A.log`, `run_B.log`, `run_C.log` | Console logs of the three parts |

## Manuscript tables and figures

```bash
python3 validation/v3/make_v3_outputs.py OUT      # numbers, per-property tables, figures
python3 validation/v3/make_merged_tables.py OUT   # summary and timing-target tables
```

| Manuscript item | Generated file |
|---|---|
| Numbers quoted in the abstract, RQ4, RQ5 and the conclusion | `OUT/tables/numbers.tex` |
| Table "Mean deviation of generated-model values from our reference simulators" (RQ5) | `OUT/tables/tab_rerun_summary.tex` |
| Table "Nearly fixed travel times" (RQ5) | `OUT/tables/tab_timing_targets.tex` |
| Table "Reachable states and PRISM time of the product and counting CTMC encodings" (RQ5) | `OUT/tables/tab_scal.tex` |
| Per-property values and the scalability chart (not printed in the manuscript) | `OUT/tables/tab_ctmc.tex`, `OUT/tables/tab_dtmc.tex`, `OUT/figures/fig_scalability.pdf` |

The data rows of the three printed tables match the manuscript exactly. The manuscript's captions and column headings were edited by hand; it calls the bundled baseline the baseline without trait bindings. Items are named by title because table numbers change between manuscript versions.
