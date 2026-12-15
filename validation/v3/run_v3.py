"""Consolidated rerun (12 Nov 2026).

Reruns the CTMC and DTMC comparison design with the corrected generator (exclusive StateOr,
validation/corrected/exgent-v2) and the corrected reference simulators, using a
fresh simulator seed. DTMC properties whose labels depend on component status are
observed at the post-resolution boundary (phase 2), and the SmartHome comfort event
at completed environment updates (phase 0), as fixed in Stage 2. CTMC properties
are unchanged (no phases). Baseline code and results are not modified.

Usage (from the repository root):
  python3 validation/v3/run_v3.py --only encodings,conformance,tiebreak
  python3 validation/v3/run_v3.py --only dtmc
  python3 validation/v3/run_v3.py --only scalability
"""
import argparse, hashlib, json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORR = ROOT / "validation" / "corrected" / "exgent-v2"
OUT = ROOT / "validation" / "v3" / "results"
SEED = 20261112

sys.path.insert(0, str(CORR / "experiments"))
import run_all as h  # noqa: E402  (corrected harness)

h.RAW = str(OUT / "raw")
h.RES = str(OUT)
# the corrected tree has no lib/ beside it; use the repository's pinned jars
h.CP = os.pathsep.join([str(ROOT / "lib" / "*"), str(CORR / "build")])
h.CP_DTMC = h.CP

# fresh evaluation seed for every simulator call
_sim = h.sim
def sim(case, n, sets, runs, seed=SEED):
    return _sim(case, n, sets, runs, seed=seed)
h.sim = sim

# DTMC observation boundaries (Stage 2 contract)
QUALIFY = {
    '"team_formed"': '(ph=2 & "team_formed")',
    '"overstaffed"': '(ph=2 & "overstaffed")',
    '"over_budget"': '(ph=2 & "over_budget")',
    '"all_comfortable"': '(ph=0 & "all_comfortable")',
}
_exgent = h.exgent
def exgent(case, mode, enc, sets, out, xmi=True, target="ctmc"):
    rep = _exgent(case, mode, enc, sets, out, xmi=xmi, target=target)
    if target == "dtmc":
        p = Path(out) / "model.props"
        txt = p.read_text()
        for k, v in QUALIFY.items():
            txt = re.sub(r"(F(<=\d+)? )" + re.escape(k), lambda m: m.group(1) + v, txt)
        p.write_text(txt)
    return rep
h.exgent = exgent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="encodings,conformance,tiebreak")
    ap.add_argument("--runs", type=int, default=3000)
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    build = CORR / "build"
    if not (build / "exgent2" / "Main.class").exists():
        build.mkdir(exist_ok=True)
        subprocess.run(["javac", "-d", str(build), "-cp", str(ROOT / "lib" / "*")] +
                       [str(f) for f in sorted((CORR / "src" / "exgent2").glob("*.java"))],
                       check=True, env=dict(os.environ, JAVA_TOOL_OPTIONS=""))
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {
        "purpose": "Consolidated rerun with corrected generator and simulators",
        "seed": SEED, "runs": a.runs,
        "sources": {str(f.relative_to(ROOT)): sha(f) for f in sorted((CORR / "src" / "exgent2").glob("*.java"))
                    + sorted((CORR / "sim").glob("*.py")) + sorted((CORR / "specs").glob("*.json"))},
        "dtmc_observation": QUALIFY, "parts": {}}
    for part in a.only.split(","):
        t0 = time.time()
        print(f"== {part}", flush=True)
        {"encodings": h.encodings_agree, "conformance": lambda: h.conformance(a.runs),
         "tiebreak": lambda: h.tiebreak(a.runs), "dtmc": lambda: h.dtmc(a.runs),
         "scalability": lambda: h.scalability(a.reps)}[part]()
        manifest["parts"][part] = {"finished": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - t0, 1)}
        manifest_path.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
