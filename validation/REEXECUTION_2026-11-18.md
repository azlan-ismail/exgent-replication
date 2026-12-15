# Re-execution of the PRISM results, 18 November 2026

Every recorded model whose results depend on PRISM was run again with PRISM 4.9
(two cores, 7 GB, Java heap 5 GB for the large models) and compared with the
recorded output. Values were compared at a relative tolerance of 1e-9.

| Experiment | Location | Models | Outcome |
|---|---|---|---|
| One-step delivery check | `validation/results/selection_micro` | 15 | all values reproduced |
| Smart home, states and transitions | `validation/results/corrected/raw/home_N3` | 1 | 18,972 states, 140,499 transitions |
| Smart home, further configurations | `validation/stage2/results/heldout` | 5 | 20 of 20 values reproduced |
| Smart home, observation phase | `validation/stage2/results/home_N{2,3}_observations.props` | 2 | all values reproduced |
| Smart home, temperature model | `validation/stage3/results/gaussian_model` | 1 | 4 of 4 values reproduced |
| Tie-range MDP | `validation/stage4/results/tie_mdp.sm` | 1 | 8 of 8 bounds reproduced |
| Model under the fixed tie rule | `validation/stage4/results/target` | 1 | 4 of 4 values reproduced |
| Fire-mechanism study | `validation/step5/factorial` | 8 | 24 of 24 values reproduced |
| Farming adaptation | `validation/step5/adapted_farm/evaluation_v2` | 4 | 16 of 16 values reproduced |
| Timing targets and encodings | `validation/v3/results/raw` | 59 | 55 reproduced every recorded value; 4 exceeded 600 s, as recorded |

Notes

- The 137 values in `validation/v3/results/conformance.csv` and `dtmc.csv`, and
  the 17 completed state counts in `scalability.csv`, equal the re-executed ones.
  `make_v3_outputs.py` regenerates the same numbers file from them.
- Three large models were checked in more than one PRISM run on the same model
  file, because a single run here was limited to ten minutes:
  `dtmc_fire_free-flow_N3_aware` (properties 1, 2, 4, 5 and property 3),
  `conf_home_default_N4_aware` (properties 1-2 and 3-4) and
  `conf_home_default_N4_agnostic` (property 1, the only one recorded).
- The four models that exceeded 600 s are `scal_fire_product_N5`,
  `scal_home_product_N6`, `scal_fire_counting_N6` and `scal_home_counting_N8`.
  The two counting models again returned their first property before the limit,
  with the recorded value. Time-outs depend on the machine.
- Correction made on this date: `model.props` in
  `validation/results/selection_micro/N6_p0.5` and `N3_p1.0` held the
  generator's default properties, not the properties of the check that their
  `prism.log` records. They are rewritten as `run_selection_micro.py` writes
  them, and `validation/package_manifest.json` is updated. The recorded values
  were reproduced with the corrected files.
- Not re-executed, because they do not use PRISM: the TCOF executions, the
  reference simulators and the continuous simulations.
