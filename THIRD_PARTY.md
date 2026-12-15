# Third-party material

## Not included: downloaded by `tools/fetch_third_party.py`

The TCOF framework and the AFCEns application carry no licence file, so this repository does not redistribute them. `python3 tools/fetch_third_party.py` clones both from their public repositories at the revisions used in the paper, then checks every file the experiments depend on against the SHA-256 recorded when the experiments were run.

| Material | Upstream repository and revision | Used for |
|---|---|---|
| TCOF framework | `github.com/d3scomp/tcoef` (formerly `d3scomp/tcof`), commit `a1ac8c824545768c5f4d87919659b91625b152f1` | Runtime checks of Stages 1 to 4 and Step 5 |
| AFCEns smart-farming application | `github.com/smartarch/afcens`, commit `44ec32c8b30bb7144edad1f1e90cc01b194459af` | The admission diagnostic in `validation/step5/independent_afcens` |

The script also recreates eight files that the experiments used and that derive from TCOF. They are listed in `tools/third_party_restore.json`:

- `scenarios/ProtectScenario.scala`, `scenarios/Test.scala` and `scenarios/TestScenario.scala`: TCOF example scenarios, with Windows line endings.
- The same three files under `validation/corrected/scenarios/`, with a final newline added.
- `validation/runtime/Utils_Java17.scala` and `validation/step5/runtime/Utils_Java17.scala`: TCOF's `Utils.scala` with one call changed so that it compiles on Java 17 (`str.lines` becomes `scala.Predef.augmentString(str).lines`).

The two archives that earlier versions of the experiment records held (`validation/step5/runtime/tcof-source.tar.gz` and `validation/step5/independent_afcens/upstream.tar.gz`) are replaced by the download. The clone reproduces their contents file for file. Their recorded SHA-256 values stay in the provenance files.

## Downloaded by `validation/bootstrap.py`

This repository includes no third-party software. PRISM 4.9 (GPL-2.0), the Eclipse JDT compiler, the Eclipse Modeling Framework 2.10 libraries (EPL-1.0; placed in `lib/`), Scala 2.12.20 and Choco Solver 4.0.0 are downloaded at pinned versions and checked by SHA-256; see `validation/dependencies.json`. None of them is redistributed here.
