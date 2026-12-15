ExGenT Stage 1: runtime-core validation and reproduction

Purpose
Reproduce the results of the generator with the non-exclusive reading of StateOr, test TCOF's selection and state resolution directly, and record the exclusive-state correction. This stage does not establish full source-runtime equivalence.

Run from the package root on Linux x86-64 with Java 17, Git, Python 3.12+ and numpy:
  python validation/bootstrap.py
  python validation/run_stage1.py

Bootstrap downloads pinned, SHA-256 checked tools locally; it does not install system packages. The default runner uses sparse DTMC checking with a 600-second per-model budget. The initial explicit-engine attempt is recorded separately; run_reproduction.py retains the original longer protocol for optional reproduction. The recorded experiment used PRISM 4.9 with a 5 GB Java heap. The individual scripts can be run using PRISM=/absolute/path/to/prism.

Baseline
The exgent-v2/ and scenarios/ folders hold the generator and scenario files as they stood at development commit 46e10b88c1ec7167be101cf0d39ee0fd37875950. These sources are not edited by the experiments. The hashes recorded for these two folders in package_manifest.json are those of the files in this repository. The copies in the experiment workspace differed from them in line endings and trailing whitespace only; the generator in this repository regenerates the 20 recorded models under validation/results/reproduction byte for byte. The DTMC reference values of this generator are in exgent-v2/experiments/results/dtmc.csv. Newly executed experiments are under validation/results/.

Corrected variant
validation/corrected/ contains an isolated variant enforcing TCOF StateOr exclusivity and all-or-none StateAnd child membership for flat composite states. Nested/unknown or empty composites fail explicitly. StateOr_fix.patch contains the three code changes relative to the baseline. Do not apply it blindly to a later revision.

Runtime evidence
The bootstrap checks out TCOF a1ac8c824545768c5f4d87919659b91625b152f1. It compiles the unchanged core solver/model sources against Choco 4.0.0. For Java 17 compatibility, the compiler/library is Scala 2.12.20 rather than upstream 2.12.0, and Utils.scala's pretty-printing String.lines call is disambiguated in an alternate compilation unit. This is a compatibility-qualified runtime-core build, not the original deployment toolchain.

CoreProbe.scala tests actual TCOF/Choco selection against an independent exhaustive subset oracle over 190 deterministic configurations, plus a two-round retained-effects example. The test scenarios are deliberately constructed; they are not external application subjects.
StateProbe.scala executes the same state/constraint/utility constructs as the fire and smart-home components over 8 and 16 Boolean valuations. It also observes the local component lifecycle. It does not run the original ProtectScenario class, networking, or RoboCup environment.
compare_resolution.py compares those runtime states and write-back values with ExGenT's generated resolution tables, before and after the patch.
run_selection_micro.py generates real ExGenT DTMCs from ProtectScenario with movement/environment frozen and checks first-step assignment distributions against a binomial oracle over 15 N/probability configurations.
run_reproduction.py reproduces the existing product/counting and DTMC experiments with 3000 simulator runs/configuration, seed 20261102. Simulator runs are cached by environment parameters and seed as in the original harness.
run_corrected.py performs exploratory corrected runs on fire N=2 and home N=2,3. It keeps the baseline untouched.

Interpretation rules
- A core runtime test is not full runtime-in-the-loop validation of the original application.
- Reproduction establishes repeatability, not correctness of the original assumptions.
- A finite test suite is not a proof.
- Selecting top M by rank requires assumptions about utility signs, optional ensembles and global constraints.
- Persistent actuator effects and selected membership are different observables.
- Confidence intervals describe Monte Carlo uncertainty only. They do not bound abstraction error.
- Before/after simulator estimates are not paired experiments: changing state resolution changes random-number consumption.

Important semantic discrepancy: upstream TECHNICAL.md describes StateOr as at least one child, while the pinned executable StateSetOr.scala enforces cardinality equal to one. The corrected variant targets this executable implementation. The difference should be resolved explicitly with the framework specification/authors before a language-wide theorem is claimed.

The large free-flow N=3 model is also retried with the remaining properties alone when the first sparse attempt completes FB1-FB2 but times out on FB3. The report combines only completed individual results on the same generated model. Timings across these attempts are not presented as one uninterrupted benchmark.

Generated build directories, downloaded tools and third-party binaries are deliberately obtained by bootstrap rather than included.
