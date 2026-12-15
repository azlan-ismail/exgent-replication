from pathlib import Path
import json,csv,hashlib,platform,subprocess
ROOT=Path(__file__).resolve().parents[1];V=ROOT/'validation';s=json.loads((V/'summary.json').read_text())
corrected=list(csv.DictReader((V/'results/corrected/corrected.csv').open()))
lines=['ExGenT Stage 1 experiment report','3 November 2026','',
'Outcome: experiment infrastructure is working. Baseline results were reproduced where reported below, and runtime-core tests exposed a state-composition mismatch. A separate corrected variant passed the targeted resolution tests.','',
'1. Fixed baselines and build qualification',
'ExGenT baseline: 46e10b88c1ec7167be101cf0d39ee0fd37875950.',
'TCOF core: a1ac8c824545768c5f4d87919659b91625b152f1.',
'PRISM 4.9, Java 17, Eclipse compiler 3.38.0, EMF 2.10.0. TCOF compiled using Scala 2.12.20 and Choco 4.0.0. The original build requests Scala 2.12.0. One alternate Utils pretty-printing compilation unit disambiguates String.lines on Java 17; core solver, state, ensemble and action code is unchanged.',
'Private repository direct clone was unavailable; the GitHub connection retrieved pinned text files. The complete upstream TCOF public repository was cloned for runtime-core compilation. SHA-256 tool dependencies and input-source hashes are included. GitHub main was not changed.','',
'2. Completed tests',
f"TCOF selection versus exhaustive subset oracle: {s['runtime_selection_pass']}/{s['runtime_selection_cases']} cases passed. Cases cover sizes 1-7, eligibility masks, ties, positive/zero/negative additive utilities and optional single-ensemble selection. These are constructed semantic tests, not independent application subjects.",
f"Rank-only top-M policy: {s['top_M_counterexamples']} cases were not utility-optimal under these broader conditions. These are counterexamples to an unrestricted top-M equivalence claim, not evidence of a TCOF solver fault. The existing application fragment may satisfy stronger restrictions; these must be stated and checked.",
'Two-round persistence probe: selected members changed from {0,1,2} to {1,2,3}; each selected set had size 3, while retained effects after round 2 belonged to {0,1,2,3}. This is a deliberately constructed set-only actuation example using TCOF core, not a full execution of ProtectScenario.',
f"Resolution comparison: original atomic-state selections matched {s['original_state_match']}/{s['state_cases']} runtime valuations; original write-back values matched {s['original_writeback_match']}/{s['state_cases']}. Corrected selections and write-back both matched {s['corrected_state_match']}/{s['state_cases']}.",
f"Generated DTMC first-step assignment distributions: all {s['one_step_configurations']} configurations passed the binomial oracle at tolerance 1e-12. N in {{1,2,3,4,6}}, delivery p in {{0.25,0.5,1}}, initially tied idle agents, frozen movement/environment. This validates only that specific initial-step policy.",
f"Product/counting CTMCs: four scenario/mode comparisons completed; largest absolute property-value difference {s['product_counting_max_difference']:.12g}. This numerical check is not a lumpability proof.",
f"Baseline DTMC reproduction: {s['dtmc_values_reproduced']}/{s['expected_dtmc_values']} committed property values have successful newly executed counterparts. Largest absolute difference {s['max_delta_from_committed_values']:.12g}. All successful reruns have matching state counts: {s['all_reproduced_state_counts_match']}.",
f"Large free-flow N=3 initial sparse attempt: {s['large_model_retry_status']}; remaining-properties attempt: {s['remaining_retry_status']}; all five completed across attempts: {s['large_model_all_properties_completed']}. Completed individual property results are retained even where a later property timed out. See both logs; no missing result is filled using committed values.",
'Local component lifecycle probe: sensing -> constraint construction/resolution -> ensemble-resolution action -> actuation. This does not determine the global ordering between station and brigade processes or message-delivery latency.','',
f"Corrected product/counting maximum difference: {s['corrected_product_counting_max_difference']:.12g}.",'',
'3. Confirmed semantic discrepancy and correction',
'The pinned StateSetOr.scala enforces exactly one selected child when its parent is selected. ExGenT used inclusive OR, permitting multiple active children. Its Python reference simulators shared that interpretation. Upstream TECHNICAL.md says at least one child, so the executable implementation and prose documentation differ. The correction targets the pinned implementation; a language-wide semantic contract still requires clarification.',
'Fire: for mirror=Protecting and either refilling-at-refuge or tank-empty, the original model selected Protecting and Refilling together. The runtime selected Refilling only. The write-back priority masked this mismatch in three cases.',
'Home: mirror=Heating, comfortable=false, occupied=false, tooCold=true produced Heating+Eco in the original model and Heating write-back; the runtime selected Eco and wrote back Eco.',
'The isolated patch rejects invalid flat-group selections before utility maximisation. StateAnd flat groups are constrained to all or none. Nested, unknown and empty composite groups fail explicitly in this experimental variant. The targeted runtime differential suite validates the two existing StateOr applications; it is not broad validation of every StateAnd/nested construct.',
'Both reference simulators were corrected to require a singleton selection in their Operational StateOr. No baseline code or baseline results were overwritten.','',
'4. Corrected exploratory results (3000 simulator runs/configuration)',
'case,N,property,model,simulator,95% CI,absolute error']
for r in corrected:lines.append(f"{r['case']},{r['N']},{r['property']},{float(r['model']):.6f},{float(r['sim']):.6f},[{float(r['sim_lo']):.6f};{float(r['sim_hi']):.6f}],{float(r['abs_err']):.6f}")
lines += ['', 'Home N=3 comfort probability remains discrepant: model approximately 0.110 versus simulator approximately 0.187. The corrected transformation is not yet validated against the full application runtime. No general accuracy or semantic-preservation claim follows from these numbers.',
'Before/after simulator values are not paired causal comparisons: changing the admissible state sets changes random-number consumption even with the same seed. Confidence intervals measure Monte Carlo uncertainty, not abstraction error.', '',
'5. Resource limitation and reproduction protocol',
'The original explicit-engine fire N=3 free-flow attempt ran for over 600 seconds and reached roughly 5.5 GB resident memory. The original runner was interrupted through session control. This was an operational intervention after observing resource cost, not a prespecified benchmark timeout. The model was retried with the sparse engine; other remaining DTMC configurations also used sparse checking. These runs must not be used as clean cross-engine timing comparisons.',
'The delivered default runner uses a documented 600-second per-model limit for sparse DTMCs, writes each status and result incrementally, and preserves failures. The longer original runner is retained for optional replication.', '',
'6. Reproduction and evidence',
'Read validation/README.txt. Run python validation/bootstrap.py and python validation/run_stage1.py from the package root. Dependency downloads are checksummed. Raw CSVs, JSON, PRISM models, reports, trace links, logs, input cases, runtime probe sources and the isolated code patch are included.',
'Pinned implementation source: https://github.com/d3scomp/tcof/blob/a1ac8c824545768c5f4d87919659b91625b152f1/src/main/scala/tcof/StateSetOr.scala',
'ExGenT source: exgent-v2/ in this repository',
'The evidence identifies and repairs a mismatch in the reading of StateOr.']
(V/'REPORT.txt').write_text('\n'.join(lines)+'\n')
print('Report written')
