"""Reference simulator for scenarios/SmartHomeScenario.scala (heating budget).

Literal re-implementation of the Scala scenario semantics, one period per step:
  1. Controller (initiator) resolves HeatingBudget: eligible heaters are those whose
     room is occupied and not comfortable; if at least 1 is eligible, up to 2 with the
     highest coldness (lowest temperature) are selected and set heaterState = HeatingMirror.
  2. Each Heater resolves {Heating, Eco, Standby} under
        Operational && (Heating -> (heaterState == HeatingMirror && !comfortable))
                    && (Eco <-> (!occupied && tooCold))
     maximising utility (Heating 2, Eco 1), then syncFields() updates heaterState.
  3. Actuation: valve power 1.0 (Heating), 0.5 (Eco), 0 (Standby).
  4. Environment: T += -A (T - TOUT) + B * power + N(0, SIGMA); occupancy flips
     (arrive with PARRIVE, leave with PLEAVE per period).
"""
import argparse
import json
import sys

import numpy as np

from simcommon import load_spec, resolve_states, summarise

HEAT, ECO, STANDBY = "HeatingMirror", "EcoMirror", "StandbyMirror"
ATOMIC = ("Heating", "Eco", "Standby")
UTIL = {"Heating": 2, "Eco": 1, "Standby": 0}


def run_once(spec, n, rng, horizon=24):
    p = spec["params"]
    temp = [p["TINIT"]] * n
    occ = [True] * n
    mirror = [STANDBY] * n
    energy = discomfort = 0.0
    over_budget_at = all_comfortable_at = None
    for t in range(1, horizon + 1):
        # 1. ensemble resolution (HeatingBudget)
        eligible = [i for i in range(n) if occ[i] and not temp[i] >= p["TCOMF"]]
        if len(eligible) >= 1:
            stable = p.get("TIES", 1) >= 0.5   # coldness ties: current members first (stable) or random
            order = sorted(eligible, key=lambda i: (temp[i], 0 if (stable and mirror[i] == HEAT) else 1, rng.random()))
            for i in order[:2]:
                mirror[i] = HEAT
        # 2. component resolution + syncFields
        for i in range(n):
            comfortable = temp[i] >= p["TCOMF"]
            too_cold = temp[i] < p["TCOLD"]
            mirror_heat = mirror[i] == HEAT

            def constraint(sel):
                return (len(sel) == 1  # TCOF StateOr is exclusive
                        and (("Heating" not in sel) or (mirror_heat and not comfortable))
                        and (("Eco" in sel) == ((not occ[i]) and too_cold)))

            sel = resolve_states(ATOMIC, constraint, lambda s: sum(UTIL[x] for x in s), rng)
            mirror[i] = HEAT if "Heating" in sel else (ECO if "Eco" in sel else STANDBY)
        nheat = sum(m == HEAT for m in mirror)
        if nheat > 2 and over_budget_at is None:
            over_budget_at = t
        # 3. actuation + 4. environment
        power = [1.0 if m == HEAT else (0.5 if m == ECO else 0.0) for m in mirror]
        energy += sum(power)
        # SH3: occupied-and-cold rooms at the start of the period (before this period's temperature update)
        discomfort += sum(1 for i in range(n) if occ[i] and temp[i] < p["TCOLD"])
        for i in range(n):
            temp[i] += -p["A"] * (temp[i] - p["TOUT"]) + p["B"] * power[i] + rng.normal(0.0, p["SIGMA"])
            if occ[i]:
                occ[i] = rng.random() >= p["PLEAVE"]
            else:
                occ[i] = rng.random() < p["PARRIVE"]
        if all_comfortable_at is None and all(x >= p["TCOMF"] for x in temp):
            all_comfortable_at = t
    return {"over_budget_at": over_budget_at, "energy": energy, "discomfort": discomfort, "all_comfortable_at": all_comfortable_at}


def outcomes_for(res):
    return {
        "over_budget_by:24": res["over_budget_at"] is not None,
        "energy_cum:24": res["energy"],
        "discomfort_cum:24": res["discomfort"],
        "all_comfortable_by:8": res["all_comfortable_at"] is not None and res["all_comfortable_at"] <= 8,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--N", type=int)
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args(argv)
    spec = load_spec(a.spec)
    for kv in a.set:
        k, v = kv.split("=")
        spec["params"][k] = float(v)
    n = a.N or int(spec["params"]["N"])
    rng = np.random.default_rng(a.seed)
    outs = [outcomes_for(run_once(spec, n, rng)) for _ in range(a.runs)]
    json.dump({"scenario": spec["scenario"], "N": n, "runs": a.runs, "seed": a.seed,
               "params": spec["params"], "results": summarise(spec, outs)}, sys.stdout, indent=1)


if __name__ == "__main__":
    main()

