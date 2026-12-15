#!/usr/bin/env python3
"""Check that the unified ExGenT generator reproduces every recorded model.

For each folder that holds a recorded generation report, the script regenerates
the model with the generator in exgent/src, using the recorded specification and
options, and compares the PRISM model and property files byte for byte with the
recorded ones. Identical model text implies identical model-checking results.

Usage (from the repository root, Java 17 on PATH):
  python3 exgent/verify_unified.py
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "exgent" / "src" / "exgent2"
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="")

# Observation phases that the rerun harness adds to DTMC properties (validation/v3/run_v3.py).
# Recorded generations that no current specification reproduces, with the reason.
SUPERSEDED = {
    "validation/step5/adapted_farm/pilot":
        "pilot run; its specification was revised afterwards, and the generator copy used at the time differs from it in the same way",
}

QUALIFY = {
    '"team_formed"': '(ph=2 & "team_formed")',
    '"overstaffed"': '(ph=2 & "overstaffed")',
    '"over_budget"': '(ph=2 & "over_budget")',
    '"all_comfortable"': '(ph=0 & "all_comfortable")',
}


def qualify(txt):
    for k, v in QUALIFY.items():
        txt = re.sub(r"(F(<=\d+)? )" + re.escape(k), lambda m: m.group(1) + v, txt)
    return txt


def find_spec(folder, recorded):
    local = folder / "spec.json"
    if local.exists():
        return local
    m = re.search(r"validation/.*", recorded)
    if m and (ROOT / m.group(0)).exists():
        return ROOT / m.group(0)
    return None


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        build = tmp / "build"
        build.mkdir()
        subprocess.run(["javac", "-nowarn", "-d", str(build), "-cp", str(ROOT / "lib" / "*")]
                       + [str(f) for f in sorted(SRC.glob("*.java"))], check=True, env=ENV,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cp = os.pathsep.join([str(ROOT / "lib" / "*"), str(build)])
        reports = sorted(p for base in ("validation/v3/results/raw", "validation/step5")
                         for p in (ROOT / base).rglob("report.json"))
        rows, bad = [], 0
        for n, rp in enumerate(reports):
            folder = rp.parent
            rel = str(folder.relative_to(ROOT))
            if rel in SUPERSEDED:
                rows.append((rel, "skipped", SUPERSEDED[rel]))
                continue
            if not (folder / "model.sm").exists():
                rows.append((rel, "skipped", "no recorded model"))
                continue
            rep = json.loads(rp.read_text())
            if rep.get("errors"):
                rows.append((rel, "skipped", "recorded generation reported errors"))
                continue
            spec = find_spec(folder, rep.get("spec", ""))
            if spec is None:
                rows.append((rel, "skipped", "specification not in repository"))
                continue
            out = tmp / f"out{n}"
            cmd = ["java", "-cp", cp, f"-Dexgent.metamodels={ROOT / 'exgent' / 'metamodels'}", "exgent2.Main",
                   "--spec", str(spec), "--mode", rep["mode"],
                   "--encoding", "counting" if "counting" in rep["encoding"] else "product",
                   "--target", rep["target"], "--no-xmi", "--out", str(out)]
            for k, v in (rep.get("overrides") or {}).items():
                cmd += ["--set", f"{k}={v:g}" if isinstance(v, float) else f"{k}={v}"]
            r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
            if r.returncode != 0 or not (out / "model.sm").exists():
                rows.append((rel, "FAILED", (r.stderr or r.stdout).strip().splitlines()[-1][:120] if (r.stderr or r.stdout) else "no output"))
                bad += 1
                continue
            sm_same = (out / "model.sm").read_bytes() == (folder / "model.sm").read_bytes()
            new_props = (out / "model.props").read_text()
            old_props = (folder / "model.props").read_text()
            props_same = new_props == old_props or qualify(new_props) == old_props
            if sm_same and props_same:
                rows.append((rel, "identical", ""))
            else:
                rows.append((rel, "DIFFERENT", ("model " if not sm_same else "") + ("properties" if not props_same else "")))
                bad += 1
        for rel, status, note in rows:
            print(f"{status:10s} {rel}  {note}")
        same = sum(1 for r in rows if r[1] == "identical")
        skipped = sum(1 for r in rows if r[1] == "skipped")
        print(f"\n{same} identical, {bad} different or failed, {skipped} skipped, {len(rows)} recorded generations")
        (ROOT / "exgent" / "verification.json").write_text(json.dumps(
            {"identical": same, "different_or_failed": bad, "skipped": skipped,
             "rows": [{"folder": a, "status": b, "note": c} for a, b, c in rows]}, indent=2) + "\n")
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
