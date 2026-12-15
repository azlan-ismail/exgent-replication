Stage 3: executable SmartHome and Gaussian abstraction validation

Read REPORT.txt and formal_contract.txt first. Original source and prior results remain unchanged. The runnable integration is runtime/SmartHomeScenario.scala, with an explicit port interface; SmartHome_integration.patch records the repair.

Prerequisites: Linux x86-64, Java17, Git, Python3.12+, numpy and matplotlib. From repository root:
  python validation/bootstrap.py
  python validation/stage2/bootstrap_runtime.py
  python validation/stage3/run_stage3.py

The first two commands download/check the pinned dependencies and compile the framework. Stage 3 uses this exact compatibility-qualified framework build. No system package installation is required. Third-party binaries/build products and machine-local runtime configs are not packaged.

run_stage3.py generates reproducible input streams, compiles the repaired scenario, executes controlled and closed-loop callback tests, checks source solver/state/power semantics, compares tie policies, performs the fixed Gaussian sensitivity study, generates/checks a restricted PRISM target, checks each generated Gaussian row, tests actual grid-runtime trace support, generates the scientific figure and audits manifests.
The primary protocol was frozen in PROTOCOL.txt. The two-room grid-runtime cohort is an explicitly labelled follow-up after successful Gaussian-target construction; it reuses the first two innovation/uniform streams of the original 200-run cohort.

Main outputs
- runtime/ and SmartHome_integration.patch: executable integration, no silent baseline replacement.
- controlled_inputs.csv, closed_loop_inputs.csv, grid_inputs.csv: full inputs/innovations.
- results/*_trace.csv: sensing, selected sets, mirrors, powers and temperatures.
- results/runtime_checks.json: independent feasible-subset and component-state checks.
- results/policy_comparison.json: paired runtime/canonical trace and property differences.
- results/thermal_comparison.json: 18 point-grid/noise/population configurations, continuous comparators, paired confidence intervals.
- results/gaussian_model/model.sm and model.props: actual PRISM target analysed.
- results/gaussian_model/exgent_control_baseline.sm: original generated control target before thermal replacement.
- results/gaussian_prism.json and prism.log: exact target properties and resource evidence.
- results/gaussian_target_checks.json: independent CDF check of all generated thermal commands.
- results/grid_target_checks.json: actual source execution under the target discrete environment.
- results/comfort_error.png/.pdf: publication-exportable diagnostic figure.

Scope
This is a repaired study-authored case, not a new independent application. The primary occupancy estimator uses one sample; the original file did not define that implementation. The actual solver's optimal tie choices differ from the target's canonical stable policy. No source equivalence is claimed when policies differ. The Gaussian target is a restricted experimental backend layered on the ExGenT control model, not a general Scala-to-Gaussian transformation. Its pre-backend XMI/report is preserved as provenance and does not validate the replacement thermal commands.
Continuous-noise approximation remains measurable and sometimes non-monotone under refinement. The formal result is conditional on the declared semantics; it is not a machine-checked whole-transformer proof or a universal physical-error bound.
