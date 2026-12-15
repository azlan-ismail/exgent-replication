# Step 5: fire-mechanism study and farming adaptation

The experiments in this folder are complete: the matched fire ablations and the
bounded farming adaptation. Translation of the unchanged AFCEns application was
attempted and rejected; no success is claimed for it.

## Evidence

| Study | Evidence | Scope |
|---|---|---|
| Fire T/D/P factorial | [Results](STEP5_BOUNDED_RESULTS.txt), [raw runs](factorial/), [generated models](generated/) | Eight matched bounded variants; initial failed 110 attempt and successful unchanged retry retained |
| Fire source/reference validation | [Report](STEP5_REFERENCE_RESULTS.txt), [raw reference evidence](reference/) | 41,472 controller cases; 2,097,152 trajectories; all 24 comparisons pass the declared simultaneous criterion |
| Original AFCEns admission | [Assessment](independent_afcens/ASSESSMENT.txt), [provenance and outputs](independent_afcens/) | Original application rejected; no unchanged whole-application success claimed |
| Bounded farming adaptation | [Results](adapted_farm/RESULTS.txt), [contract](adapted_farm/CONTRACT.txt), [completed runs](adapted_farm/evaluation_v2/) | Four variants; full reachable transition comparison and 16 bounded probability checks |
| Farming observation diagnostics | [Outputs](adapted_farm/posthoc_diagnostics/) | Post hoc distinction between retained modes and physically guarding drones |

Scripts, frozen protocols, inputs, generated PRISM models/properties, traces,
state/transition exports, raw logs, timing records and failed attempts are included.
Consult the linked reports for reproduction commands and pinned dependencies.
For farming use resume_evaluation.py as described in adapted_farm/RESULTS.txt.

## Integrity

Run from repository root:

```sh
python3 validation/step5/verify_upload.py
```

The upload manifest records SHA-256 and Git blob hashes for every evidence file
in this folder (excluding itself). No experimental measurement was recomputed or
edited.

The TCOF and AFCEns sources are not redistributed. Run
`python3 tools/fetch_third_party.py` from the repository root to download them at
the recorded revisions; the two source archives that the upload manifest lists are
replaced by that download, and verify_upload.py skips them. See THIRD_PARTY.md and
tools/RELEASE_CHANGES.json at the repository root.
