# ExGenT: Trait-Aware Transformation of Ensemble Specifications into Markov Models

This is the replication package for the paper *ExGenT: Trait-Aware Transformation of Ensemble Specifications into Markov Models* by Nur Diana Madinah Ab Hadi, Norizan Md Diah and Azlan Ismail. ExGenT translates a supported fragment of executable TCOF ensemble specifications into PRISM models. The primary target is a periodic discrete-time Markov chain (DTMC). The product and counting continuous-time Markov chains (CTMCs) provide alternative timing approximations.

The package holds the generator, the abstraction specifications, every generated PRISM model and property file, the experiment and reference scripts, and the recorded results and logs. The TCOF framework and the AFCEns application are not included; a script downloads them (see [Third-party sources](#third-party-sources)).

**Which generator to use:** use [`exgent/`](exgent/README.md), the generator the paper describes. `exgent-v2/` is the earlier generator that lets several states of a `StateOr` be active at once; it is kept only for the RQ1 comparison of the two readings and because validation scripts and recorded hashes refer to its files.

## Quick check (about 5 minutes)

Requirements: Linux x86-64, Python 3.12 with the packages in `validation/stage4/requirements.txt`, and git. The PRISM step also needs Java 17 and PRISM 4.9.

```sh
python3 -m pip install -r validation/stage4/requirements.txt
python3 tools/fetch_third_party.py              # TCOF and AFCEns at the revisions used
python3 tools/check.py hashes                    # recorded files match their manifests
python3 tools/check.py rq5                       # RQ5 numbers, Table 11 and Table S4 as printed
python3 tools/check.py fig4                      # Figure 4 summary, figure redrawn
python3 tools/check.py prism --max-states 1000000   # re-run PRISM on 82 of the 86 recorded models
```

`python3 tools/check.py prism` without `--max-states` re-runs all 86 recorded PRISM runs. Four of them have more than a million states, three of those about six million, so allow an hour and 6 GB of memory. Each re-run uses the engine options recorded in its log and must give every result to a relative tolerance of 1e-9.

The [Dockerfile](Dockerfile) builds an image with Java 17, PRISM 4.9, the pinned Scala and solver libraries and the Python packages, and runs the quick check:

```sh
docker build -t exgent .
docker run --rm exgent                           # runs tools/check.py hashes, rq5 and fig4
docker run --rm exgent python3 tools/check.py prism
```

## Paper items and how to reproduce them

The full reruns overwrite recorded results and logs in place, so run them in a fresh copy; `tools/check.py hashes` then lists the files they rewrote. `validation/run_validation.py --bootstrap` downloads and checks the pinned toolchain first, and `validation/step5/bootstrap_development.py` does the same for Step 5. If the PRISM website cannot be reached, place the same archive from PRISM's GitHub release (`v4.9`, `prism-4.9-linux64-x86.tar.gz`) in `validation/tools/` and `../step5_tools/`; both scripts check its SHA-256 and skip the download.

| Paper item | Source in this package | Recheck from recorded results | Full rerun |
|---|---|---|---|
| Figure 1 (fire-brigade scenario) | `scenarios/ProtectScenario.scala` (downloaded from TCOF) | – | – |
| Figure 2 and Table 1 (ExGenT pipeline and rules) | Generator in [`exgent/`](exgent/README.md) | `python3 exgent/verify_unified.py` regenerates the recorded models byte for byte | – |
| Figure 3 (worked smart-home example) | Generated model `validation/stage4/results/target/model.sm` | `tools/check.py prism --only stage4` | `python3 validation/run_validation.py --bootstrap --rerun 4` |
| Tables 2 to 5 and Table 8 | Definitions, design and properties; no computed values | – | – |
| Table 6 (RQ1), controller decisions | Stage 1: [report](validation/REPORT.txt); Stage 2: [report](validation/stage2/REPORT.txt); Stage 4 runtime checks: [report](validation/stage4/REPORT.txt); delivery checks: `validation/results/selection_micro/` | `tools/check.py hashes`; `tools/check.py prism --only selection_micro` | `python3 validation/run_validation.py --bootstrap --rerun 1` (then `2`, `4`) |
| Table 6 (RQ1), generated discrete models | Stage 4 `check_target.py` (all reachable states), Stage 2 held-out runs `validation/stage2/results/heldout/`, Stage 3 thermal model [report](validation/stage3/REPORT.txt) | `tools/check.py prism --only stage2`, `--only stage3` | `--rerun 2`, `--rerun 3`, `--rerun 4` |
| Table 7(a) (RQ2, tie resolution) | `validation/stage4/run_mdp.py`, model `validation/stage4/results/tie_mdp.sm` | `tools/check.py prism --only tie_mdp` | `--rerun 4` |
| Table 7(b) and Figure 4 (RQ3, grid against continuous) | `validation/stage4/run_sensitivity.py`, results `validation/stage4/results/sensitivity.json` | `tools/check.py fig4` | `--rerun 4` (20,000 simulated runs for each of 324 configurations) |
| Table 9 (RQ4, fire-mechanism study) | `validation/step5/run_factorial.py`, `analyse_factorial.py`; [results](validation/step5/STEP5_BOUNDED_RESULTS.txt) | `tools/check.py prism --only factorial` | Steps 1 to 5 in `validation/step5/STEP5_BOUNDED_RESULTS.txt` |
| Table 10 (RQ4, farming adaptation) | `validation/step5/adapted_farm/`; [results](validation/step5/adapted_farm/RESULTS.txt) | `tools/check.py prism --only adapted_farm` | `build_runtime.py`, then `resume_evaluation.py` as in `RESULTS.txt` |
| Table 11, Table S4 and the RQ4/RQ5 numbers in the text | `validation/v3/` ([README](validation/v3/README.md)) | `tools/check.py rq5` | `run_v3.py` as in `validation/v3/README.md`; about 7 hours on a two-core machine with 7 GB of memory |
| Tables S1 to S3 (CTMC rules and rates) | Generator in `exgent/` | – | – |

Every recorded PRISM result was also re-executed on 18 November 2026 and reproduced; see the [re-execution record](validation/REEXECUTION_2026-11-18.md).

## Research questions and evidence

| Research question | Evidence |
|---|---|
| RQ1: controller decisions and discrete models | Stages 1–3, Step 5 farming comparisons |
| RQ2: optimal selection policies (tie-range model) | Stages 3 and 4 |
| RQ3: continuous-to-grid approximation | Stages 3 and 4 |
| RQ4: domain bindings across applications | Step 5 factorial (the fire-mechanism study), reference and admission records, adapted farming; consolidated rerun (baseline without trait bindings) |
| RQ5: timing targets and encodings | Consolidated rerun |

## Names used in the paper

The folders keep the working names of the experiments. The paper uses these names for them:

| In the paper | In this package |
|---|---|
| Controller decisions (RQ1) | Runtime checks of Stages 1 and 2 |
| Tie-range model (RQ2) | `validation/stage4/results/tie_mdp.sm` |
| Fire-mechanism study (RQ4) | Step 5 factorial, `validation/step5/factorial` |
| Farming adaptation (RQ4) | `validation/step5/adapted_farm` |
| Baseline without trait bindings (RQ4, RQ5) | Bundled or trait-agnostic baseline, mode `agnostic` |
| Timing targets and encodings (RQ5) | Consolidated rerun, `validation/v3` |
| Reference simulators (RQ5) | Python simulators under `validation/corrected/exgent-v2/sim` |

## Layout

| Folder | Content |
|---|---|
| `exgent/` | The ExGenT generator described in the paper, unifying the copies used by the experiments |
| `exgent-v2/` | Baseline generator, specifications and results (non-exclusive reading of `StateOr`) |
| `validation/` | Stages 1 to 4, Step 5 and the consolidated rerun (`v3`), each with its protocol, scripts, generated models, logs and report |
| `scenarios/` | Scenario sources; the three TCOF examples are downloaded, `SmartHomeScenario.scala` is ours |
| `tools/` | Download of third-party sources, checks and the record of release changes |
| `lib/` | Created by `validation/bootstrap.py`: the Eclipse EMF 2.10 libraries, downloaded from Maven Central |

The stage records quote commit identifiers such as `46e10b8` and `71cc64f`. They identify points in the development history of the experiments, which the authors keep; this package holds the resulting files. Some recorded logs and JSON files contain absolute paths of the machines the experiments ran on (`/home/claude/...`, `/workspace/scratch/...`). They are kept as recorded; the scripts in `tools/` map them to this package.

## Third-party sources

The TCOF framework and the AFCEns application have no licence file, so they are not redistributed. `tools/fetch_third_party.py` clones them at the pinned revisions and recreates eight TCOF-derived files that the experiments used, including a one-call Java 17 fix to TCOF's `Utils.scala`. Every recreated file is checked against the SHA-256 recorded when the experiments ran. Details are in [THIRD_PARTY.md](THIRD_PARTY.md).

Preparing the package for publication changed a few files: the two source archives and the three Eclipse EMF jars were removed, and the scripts that read them now call the download script. [tools/RELEASE_CHANGES.json](tools/RELEASE_CHANGES.json) lists every removed or edited file with its original and new SHA-256. No recorded result was changed.

## Licence

- Code (files ending in `.py`, `.java`, `.scala`, `.ecore` and `.patch`, and the `Dockerfile`): [Apache License 2.0](LICENSE).
- Everything else written for this project, including specifications, generated models and property files, recorded results, logs, figures and documentation: [Creative Commons Attribution 4.0 International](LICENSES/CC-BY-4.0.txt).

## Citation

See [CITATION.cff](CITATION.cff). Please cite the paper and the archived version of this package.
