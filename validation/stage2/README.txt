Stage 2 — start with REPORT.txt and SEMANTIC_CONTRACT.txt

Prerequisites: repository at or after Stage 1 commit a19a9f8; Linux x86-64, Java17, Python3.12+, numpy, git, network access to pinned upstream tools. Stage 1 data are read, not modified.

From repository root:
  python validation/bootstrap.py
  python validation/stage2/run_stage2.py

The Stage 2 runtime bootstrap verifies dependency hashes and compiles the pinned original TCOF/RCRS source closure. No system packages are installed. Machine-local paths go into ignored runtime_config.json. Historical dependency versions reproduce the pinned framework; they are not a deployment recommendation.

Individual entry points:
  home_diagnosis.py        continuous/discrete/noise/selection ablations
  run_runtime.py          compile and run original ProtectScenario callbacks in controlled fixtures
  check_runtime.py        exhaustive selection/delivery assertions and retained-activity observation
  check_source.py         record original SmartHome compile failure and application provenance
  check_observations.py   compare all-phase vs post-resolution property observations
  check_kernel.py         exhaustive reachable one-step distributions, independent semantics
  generate_home.py        experimental model generation with explicit observation contract
  test_contract.py        unsupported/missing declarations and property boundary regression
  run_heldout.py          frozen new configurations, model checking and fresh-seed simulation
  retry_n4.py             bounded explicit retry, preserving symbolic failure
  audit.py                fingerprints, summary, package manifest

The top-level runner may finish successfully while scientific gates remain open: SmartHome compile failure is a recorded finding, and model-checking errors/timeouts are retained rather than replaced by fabricated values. Read summary.json and REPORT.txt, not only the process exit status.

Two follow-up exact checks for configurations with nominal interval misses:
  python validation/stage2/check_kernel.py --N 1 --model validation/stage2/results/heldout/N1_DT1.5/model.sm --tag kernel_N1
  python validation/stage2/check_kernel.py --N 2 --DT .75 --model validation/stage2/results/heldout/N2_DT0.75/model.sm --tag kernel_N2_fine

Kernel .sta/.tra exports are regenerated, not committed. Raw PRISM logs, generated models/properties/XMI, runtime traces and wire payloads, Monte Carlo estimates/intervals, source failure logs, dependency hashes and frozen implementation hashes are included. Downloaded third-party binaries, compiled classes, caches and absolute runtime configuration are excluded.

No baseline source or Stage 1 result is replaced. The Stage 2 generator uses the isolated Stage 1 StateOr correction plus explicit observation properties. The existing SmartHome source is not silently repaired/replaced; its compilation failure is evidence requiring a separately validated integration.
