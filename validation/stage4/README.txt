ExGenT Stage 4 — version 4.0.0

Start with REPORT.txt, formal_contract.txt and summary.json. This release builds
on main commit 71cc64fda85c9ee4cfd97dce6f9a04ff2eedaa56 (Stage 3). It adds a separate
policy-controlled source variant and experimental evidence. It does not modify
the original source or prior evidence.

From repository root, verify saved evidence without rerunning experiments:
  python validation/run_validation.py

Reproduce Stage 4 in a fresh checkout (results are written in place):
  python -m pip install -r validation/stage4/requirements.txt
  python validation/run_validation.py --bootstrap --rerun 4

The bootstrap pins upstream TCOF, PRISM, Scala, EMF and auxiliary dependencies via
the existing Stage 1/2 lock files. Use Linux x86-64, Java17 and Python3.12. The test
environment is in results/environment.json. No tools, compiled classes, machine
paths, virtual environments or upstream checkout are bundled in the export.

Optional full reproduction, including expensive earlier experiments:
  python validation/run_validation.py --bootstrap --rerun all
This full rerun was not performed as part of Stage 4. Earlier evidence
was hash-audited; Stage 4 experiments and their independent checks were executed.
Some earlier stages intentionally record resource errors/interval misses. Consult
their reports rather than interpreting process completion as universal correctness.

Entry points:
 run_runtime.py / check_runtime.py / compare_policy.py
   compile policy-controlled SmartHome and verify 10,016 periods and 200 full paths
 run_mdp.py
   independently construct bounded all-optimal-choice MDP and check with PRISM
 check_target.py
   generate ExGenT N3 control, replace thermal backend, check full reachable kernel
 run_external.py
   compile unchanged upstream TestScenario and check 36 controlled allocations
 check_sensitivity.py
   independent scalar/exhaustive-selection check of all 324 simulator configurations
 run_sensitivity.py
   frozen 243-grid / 81-continuous design, 20,000 runs per configuration
 make_outputs.py
   derived sensitivity summaries and publication figure
 audit.py
   scientific assertions, prior evidence integrity, policy patch and file hashes

The manifest fingerprints saved bytes, not a proof of correctness. Re-execution
can change timing/platform logs, so audit.py regenerates the Stage 4 manifest only
after checking substantive gates. Stage 2/3 manifests remain read-only inputs.

Interpretation:
- Explicit ranking refines the original optimal relation; it does not describe
  an undocumented default solver policy. The source restriction is supplied to
  match the target policy; automatic extraction of arbitrary Scala ranking code
  is not established.
- The MDP is a semantic reference for one sigma=0 eight-period configuration.
- The Gaussian/point-grid backend is experimental, not a general automatic
  transformation of arbitrary Scala physical code. Its XMI is pre-backend.
- External TestScenario is outside the compilation contract. Passing its runtime
  oracle is not successful automatic translation of a third application.
- Paired simulation differences are empirical. They are not universal error bounds.

