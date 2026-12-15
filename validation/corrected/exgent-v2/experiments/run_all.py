"""ExGenT v2 evaluation harness (RQ1-RQ4).

Usage:  python3 experiments/run_all.py [--only conformance,ladder,scalability] [--quick]
Needs: java, the compiled ExGenT v2 classes in build/, ../lib/*.jar, and PRISM (env PRISM or default path).
All raw artefacts go to experiments/raw/<id>/, tables to experiments/results/*.csv.
"""
import argparse
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(HERE, "raw")
RES = os.path.join(HERE, "results")
PRISM = os.environ.get("PRISM", "/home/claude/tools/prism-4.9-linux64-x86/bin/prism")
CP = os.pathsep.join([os.path.join(ROOT, "..", "lib", "*"), os.path.join(ROOT, "build")])
CP_DTMC = os.pathsep.join([os.path.join(ROOT, "..", "lib", "*"), os.path.join(ROOT, os.environ.get("EXGENT_BUILD", "build"))])
SPECS = {"fire": os.path.join(ROOT, "specs", "firebrigade.json"), "home": os.path.join(ROOT, "specs", "smarthome.json")}
SIMS = {"fire": "firebrigade_sim.py", "home": "smarthome_sim.py"}
ENV = dict(os.environ, JAVA_TOOL_OPTIONS="")

# Scenario regimes (environment parameters shared by simulator and transformation)
CONGESTED = {"SPEED": 50, "TRAFFIC": 0.0727}            # single-hop travel, geometric delay (high variance)
FINE_FIRE = {"L": 11, "W": 8, "KT": 1}
GRID_LADDER = [{"L": 11, "W": 6, "KT": 1}, {"L": 11, "W": 6, "KT": 4}, {"L": 21, "W": 16, "KT": 8}]
HOME_FINE = {"TMIN": 12, "DT": 1.5, "LT": 10}


def sh(cmd, timeout=None):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=ENV)
        return p.returncode, p.stdout + p.stderr, time.time() - t0
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return None, out, time.time() - t0


def exgent(case, mode, enc, sets, out, xmi=True, target="ctmc"):
    if os.path.isdir(out):
        shutil.rmtree(out)
    cp = CP_DTMC if target == "dtmc" else CP
    cmd = ["java", "-cp", cp, "exgent2.Main", "--spec", SPECS[case], "--mode", mode, "--encoding", enc, "--out", out, "--target", target]
    if not xmi:
        cmd.append("--no-xmi")
    for k, v in sets.items():
        cmd += ["--set", f"{k}={v}"]
    rc, log, wall = sh(cmd, timeout=600)
    if rc != 0:
        raise RuntimeError(f"ExGenT failed ({rc}): {log[-800:]}")
    with open(os.path.join(out, "report.json")) as f:
        rep = json.load(f)
    rep["_wall_s"] = wall
    return rep


def num(s):
    s = s.strip()
    if s.lower().startswith("infinity"):
        return math.inf
    if s.lower().startswith("nan"):
        return math.nan
    if s in ("true", "false"):
        return 1.0 if s == "true" else 0.0
    return float(s.split()[0])


def prism(out, timeout, engine=None):
    cmd = [PRISM, "-javamaxmem", "5g"] + ([engine] if engine else []) + [os.path.join(out, "model.sm"), os.path.join(out, "model.props")]
    rc, log, wall = sh(cmd, timeout=timeout)
    with open(os.path.join(out, "prism.log"), "w") as f:
        f.write(log)
    r = {"status": "timeout" if rc is None else ("ok" if rc == 0 and "Error" not in log else "error"), "wall_s": wall}
    m = re.search(r"^States:\s+(\d+)", log, re.M)
    r["states"] = int(m.group(1)) if m else None
    m = re.search(r"^Transitions:\s+(\d+)", log, re.M)
    r["transitions"] = int(m.group(1)) if m else None
    m = re.search(r"Time for model construction:\s+([\d.]+)", log)
    r["build_s"] = float(m.group(1)) if m else None
    r["check_s"] = sum(float(x) for x in re.findall(r"Time for model checking:\s+([\d.]+)", log)) or None
    r["results"] = [num(x) for x in re.findall(r"^Result:\s+(\S+)", log, re.M)]
    if r["status"] == "error":
        r["error"] = (re.findall(r"^Error:.*$", log, re.M) or [log[-300:]])[0]
    return r


def sim(case, n, sets, runs, seed=20261102):
    key = f"{case}_N{n}_" + "_".join(f"{k}{v}" for k, v in sorted(sets.items())) + f"_r{runs}_s{seed}"
    path = os.path.join(RAW, "sim", key + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cmd = [sys.executable, os.path.join(ROOT, "sim", SIMS[case]), "--spec", SPECS[case], "--N", str(n), "--runs", str(runs), "--seed", str(seed)]
    for k, v in sets.items():
        cmd += ["--set", f"{k}={v}"]
    rc, log, wall = sh(cmd)
    if rc != 0:
        raise RuntimeError(log[-800:])
    d = json.loads(log[log.index("{"):])
    d["wall_s"] = wall
    with open(path, "w") as f:
        json.dump(d, f, indent=1)
    return d


def prop_ids(case):
    with open(SPECS[case]) as f:
        return [p["id"] for p in json.load(f)["properties"]]


def env_params(case):
    with open(SPECS[case]) as f:
        return set(json.load(f)["params"].keys())


def write_csv(name, rows):
    os.makedirs(RES, exist_ok=True)
    if not rows:
        return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(os.path.join(RES, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote {name} ({len(rows)} rows)")


# ----------------------------------------------------------------------------- experiments

def conformance(runs):
    """RQ1/RQ2: trait-aware vs trait-agnostic CTMC vs reference simulator."""
    configs = []
    for n in (2, 3, 4, 5):
        configs.append(("fire", "congested", n, {**CONGESTED, **FINE_FIRE}))
    for i, lad in enumerate(GRID_LADDER):
        configs.append(("fire", f"free-flow/R{i + 1}", 3, dict(lad)))
    for n in (2, 3, 4):
        configs.append(("home", "default", n, dict(HOME_FINE)))
    rows, struct = [], []
    for case, regime, n, sets in configs:
        envset = {k: v for k, v in sets.items() if k in env_params(case)}
        s = sim(case, n, envset, runs)
        for mode in ("aware", "agnostic"):
            if regime.startswith("free-flow") and mode == "agnostic" and not regime.endswith("R2"):
                continue
            rid = f"conf_{case}_{regime.replace('/', '-')}_N{n}_{mode}"
            out = os.path.join(RAW, rid)
            rep = exgent(case, mode, "counting", {**sets, "N": n}, out)
            pr = prism(out, timeout=1500)
            print(f"  {rid}: {pr['status']} states={pr['states']} {['%.4g' % x for x in pr['results']]}")
            struct.append({"id": rid, "case": case, "mode": mode, "encoding": "counting", "N": n,
                           "tcoel2_xmi": rep["conformance"]["tcoel2"] if isinstance(rep["conformance"]["tcoel2"], str) else "invalid",
                           "prismctmc_xmi": rep["conformance"]["prismctmc"] if isinstance(rep["conformance"]["prismctmc"], str) else "invalid",
                           "prism_status": pr["status"], "states": pr["states"], "transitions": pr["transitions"],
                           "warnings": len(rep["warnings"]), "errors": len(rep["errors"])})
            for pid, val in zip(prop_ids(case), pr["results"]):
                g = s["results"][pid]
                rows.append({"case": case, "regime": regime, "N": n, "mode": mode, "property": pid, "kind": g["kind"],
                             "ctmc": val, "sim": g["estimate"], "sim_lo": g["ci_low"], "sim_hi": g["ci_high"],
                             "abs_err": abs(val - g["estimate"]) if math.isfinite(val) else math.inf,
                             "rel_err": abs(val - g["estimate"]) / abs(g["estimate"]) if g["estimate"] else None,
                             "within_ci": g["ci_low"] <= val <= g["ci_high"],
                             "states": pr["states"], "abstraction": json.dumps({k: v for k, v in sets.items() if k not in envset})})
    write_csv("conformance.csv", rows)
    write_csv("structural.csv", struct)


def tiebreak(runs):
    """RQ5 sensitivity: overstaffing / over-budget under stable vs solver-arbitrary (random) tie-breaking."""
    rows = []
    for case, pid, sets, ns in (("fire", "FB5", dict(CONGESTED), (4, 5)), ("home", "SH1", {}, (3, 4))):
        for n in ns:
            for ties in (1, 0):
                s = sim(case, n, {**sets, "TIES": ties}, runs)
                g = s["results"][pid]
                rows.append({"case": case, "property": pid, "N": n, "tiebreak": "stable" if ties else "random",
                             "sim": g["estimate"], "sim_lo": g["ci_low"], "sim_hi": g["ci_high"]})
    write_csv("tiebreak.csv", rows)


DTMC_FIRE = {"L": 26, "W": 16}
DTMC_HOME = {"TMIN": 12, "DT": 1.5, "LT": 10}


def dtmc(runs):
    """RQ1/RQ2 with the periodic DTMC target (same rules, synchronous 3-phase period)."""
    configs = [("fire", "free-flow", n, dict(DTMC_FIRE)) for n in (2, 3)]
    configs += [("fire", "congested", n, {**CONGESTED, **DTMC_FIRE}) for n in (2, 3)]
    configs += [("home", "default", n, dict(DTMC_HOME)) for n in (2, 3)]
    rows = []
    for case, regime, n, sets in configs:
        envset = {k: v for k, v in sets.items() if k in env_params(case)}
        s = sim(case, n, envset, runs)
        for mode in ("aware", "agnostic"):
            rid = f"dtmc_{case}_{regime}_N{n}_{mode}"
            out = os.path.join(RAW, rid)
            rep = exgent(case, mode, "product", {**sets, "N": n}, out, target="dtmc")
            pr = prism(out, timeout=2400, engine=os.environ.get("DTMC_ENGINE", "-explicit"))
            print(f"  {rid}: {pr['status']} states={pr['states']} {['%.4g' % x for x in pr['results']]}")
            for pid, val in zip(prop_ids(case), pr["results"]):
                g = s["results"][pid]
                rows.append({"target": "dtmc", "case": case, "regime": regime, "N": n, "mode": mode, "property": pid, "kind": g["kind"],
                             "ctmc": val, "sim": g["estimate"], "sim_lo": g["ci_low"], "sim_hi": g["ci_high"],
                             "abs_err": abs(val - g["estimate"]) if math.isfinite(val) else math.inf,
                             "within_ci": g["ci_low"] <= val <= g["ci_high"], "states": pr["states"],
                             "build_s": pr["build_s"], "check_s": pr["check_s"],
                             "xmi": rep["conformance"]["prismctmc"] if isinstance(rep["conformance"]["prismctmc"], str) else "invalid"})
    write_csv("dtmc.csv", rows)


def encodings_agree():
    """RQ3 sanity: product and counting encodings give identical property values."""
    rows = []
    for case, sets, n in (("fire", {"L": 11, "W": 6, "KT": 4}, 3), ("home", {"TMIN": 15, "DT": 3, "LT": 3}, 3)):
        for mode in ("aware", "agnostic"):
            vals = {}
            for enc in ("product", "counting"):
                out = os.path.join(RAW, f"enc_{case}_{mode}_{enc}")
                exgent(case, mode, enc, {**sets, "N": n}, out)
                vals[enc] = prism(out, timeout=900)
            diff = max(abs(a - b) for a, b in zip(vals["product"]["results"], vals["counting"]["results"]))
            rows.append({"case": case, "mode": mode, "N": n, "product_states": vals["product"]["states"],
                         "counting_states": vals["counting"]["states"], "max_abs_diff": diff})
            print(f"  encodings {case}/{mode}: diff={diff:.2e}")
    write_csv("encodings.csv", rows)


def scalability(reps):
    """RQ3: product vs counting encoding as the number of agents grows."""
    rows = []
    plans = [("fire", {"L": 11, "W": 6, "KT": 4}, range(2, 11)), ("home", {"TMIN": 15, "DT": 3, "LT": 3}, range(2, 13))]
    for case, sets, ns in plans:
        for enc in ("product", "counting"):
            dead = False
            for n in ns:
                if dead:
                    rows.append({"case": case, "encoding": enc, "N": n, "status": "skipped (previous timeout)"})
                    continue
                out = os.path.join(RAW, f"scal_{case}_{enc}_N{n}")
                tts = []
                for _ in range(reps):
                    rep = exgent(case, "aware", enc, {**sets, "N": n}, out, xmi=False)
                    tts.append(rep["timing"]["transformation_total_ms"])
                pr = prism(out, timeout=600)
                rows.append({"case": case, "encoding": enc, "N": n, "status": pr["status"], "states": pr["states"],
                             "transitions": pr["transitions"], "build_s": pr["build_s"], "check_s": pr["check_s"],
                             "prism_wall_s": round(pr["wall_s"], 2), "transform_ms_mean": round(sum(tts) / len(tts), 1),
                             "transform_ms_min": round(min(tts), 1), "transform_ms_max": round(max(tts), 1),
                             "sm_bytes": os.path.getsize(os.path.join(out, "model.sm"))})
                print(f"  scal {case}/{enc}/N{n}: {pr['status']} states={pr['states']} wall={pr['wall_s']:.1f}s")
                if pr["status"] != "ok":
                    dead = True
    write_csv("scalability.csv", rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="encodings,conformance,tiebreak,scalability")
    ap.add_argument("--runs", type=int, default=3000)
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    meta = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "prism": PRISM, "runs": a.runs, "reps": a.reps,
            "java": sh(["java", "-version"])[1].splitlines()[0], "cpu": os.cpu_count()}
    for part in a.only.split(","):
        print(f"== {part}")
        t0 = time.time()
        {"encodings": encodings_agree, "conformance": lambda: conformance(a.runs), "scalability": lambda: scalability(a.reps),
         "tiebreak": lambda: tiebreak(a.runs), "dtmc": lambda: dtmc(a.runs)}[part]()
        meta[part + "_s"] = round(time.time() - t0, 1)
    meta["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(RES, "meta_" + a.only.replace(",", "_") + ".json"), "w") as f:
        json.dump(meta, f, indent=1)


if __name__ == "__main__":
    main()

