# ExGenT generator

This folder holds the single ExGenT generator that the manuscript describes: the transformation rules R1–R10, the three-phase DTMC target, the product and counting CTMC targets, exclusive `StateOr` resolution, and the trait bindings including the geometric priority binding and the travel, delivery and priority switches of the fire-mechanism study.

## Why this folder exists

The experiments were run with three copies of the generator:

| Copy | Role | Status |
|---|---|---|
| `exgent-v2/` | Non-exclusive reading of `StateOr` | Kept for the comparison of the two readings in RQ1 |
| `validation/corrected/exgent-v2/` | Exclusive `StateOr`; produced the consolidated rerun | Kept with its recorded results |
| `validation/step5/compiler/` | The corrected version plus the mechanism switches and the geometric priority binding; produced the fire-mechanism and farming results | Kept with its recorded results |

The source here is the third copy, which contains everything in the second. When a specification has no mechanism switches, the two behave identically. The three copies stay in place because the recorded evidence refers to them by file hash.

## Check

```bash
python3 exgent/verify_unified.py
```

The script regenerates the recorded models of the consolidated rerun (`validation/v3`) and of the fire-mechanism and farming studies (`validation/step5`) with this generator, from the recorded specification and options, and compares the PRISM model and property files byte for byte. Identical model text implies identical model-checking results. The outcome is written to `verification.json`.

Result on 17 November 2026: 88 of 88 reproducible generations are identical (59 from the consolidated rerun, 29 from the domain studies). Two recorded folders are skipped: a rejected admission diagnostic that produced no model, and a farming pilot whose specification was revised afterwards.

Scope: the check covers the models behind RQ4 and RQ5. The records of the earlier stages (`validation/results`, `validation/stage2` to `validation/stage4`) are not covered. Some of them were produced deliberately with the non-exclusive generator to document the `StateOr` error, and others have property files or thermal parts that were modified by scripts after generation, so a byte-for-byte comparison does not apply to them directly.

For DTMC models of the consolidated rerun, the harness adds the observation phase to event properties after generation (`validation/v3/run_v3.py`). The check applies the same step before comparing property files.

## Use

Java 17 and the EMF jars in `lib/`:

```bash
javac -d exgent/build -cp "lib/*" exgent/src/exgent2/*.java
java -cp "lib/*:exgent/build" -Dexgent.metamodels=exgent/metamodels exgent2.Main \
  --spec validation/corrected/exgent-v2/specs/smarthome.json \
  --mode aware --encoding product --target dtmc --set N=3 --out out
```

`--mode` is `aware` or `agnostic`; `--encoding` is `product` or `counting`; `--target` is `dtmc` or `ctmc`; `--no-xmi` skips the structural exports.
