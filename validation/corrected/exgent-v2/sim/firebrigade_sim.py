"""Reference simulator for rcrs.scenario.ProtectScenario (fire brigades).

Literal re-implementation of the Scala scenario semantics, one period per step:
  1. FireStation (initiator) resolves ProtectionTeam: eligible brigades are those
     with brigadeState == IdleMirror, or ProtectingMirror assigned to this fire
     (sameLocations); if 2..3 can be selected, the 3 (or fewer) with the highest
     proximityToFire are selected and sent brigadeState = ProtectingMirror. Each
     message is delivered independently with probability PMSG (RCRS speak channel).
  2. Each FireBrigade resolves its states {Protecting, Refilling, Idle} under
        Operational && (Protecting -> brigadeState == ProtectingMirror)
                    && (Refilling <-> (refillingAtRefuge || tankEmpty))
     maximising utility = #Protecting, then syncFields() updates brigadeState.
  3. performAction(): Refilling & !refillingAtRefuge -> move towards refuge;
     Protecting -> extinguish if at the fire, else move towards it; else rest.
     Moving advances SPEED cells along a shortest grid path, blocked by traffic
     with probability 1 - TRAFFIC.
  4. Environment: refuge refills tanks; fire intensity += G + N(0, SIGMA) minus E per
     extinguishing brigade; out at <= 0, burned down at >= XMAX.
"""
import argparse
import json
import sys

import numpy as np

from simcommon import bfs_paths, load_spec, resolve_states, summarise

IDLE, PROT, REFILL = "IdleMirror", "ProtectingMirror", "RefillingMirror"
ATOMIC = ("Protecting", "Refilling", "Idle")


def run_once(spec, n, rng, tmax=1000):
    p = spec["params"]
    m = spec["map"]
    places = {k: tuple(v) for k, v in m["places"].items()}
    dist_to = {name: bfs_paths(m["width"], m["height"], m["blocked"], pos) for name, pos in places.items()}

    pos = [places["Station"]] * n
    progress = [0.0] * n
    water = [p["WCAP"]] * n
    mirror = [IDLE] * n
    x = p["X0"]
    out = {"team_formed_at": None, "overstaffed": False}

    def at(i, place):
        return pos[i] == places[place]

    def step_towards(i, place):
        d = dist_to[place]
        if rng.random() >= p["TRAFFIC"]:
            return
        progress[i] += p["SPEED"]
        while progress[i] >= 1.0 and pos[i] != places[place]:
            c = pos[i]
            nbrs = [(c[0] + dx, c[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            nbrs = [q for q in nbrs if q in d and d[q] == d[c] - 1]
            pos[i] = nbrs[rng.integers(len(nbrs))]
            progress[i] -= 1.0
        if pos[i] == places[place]:
            progress[i] = 0.0

    t = 0
    while True:
        t += 1
        # 1. ensemble resolution by the initiator (ProtectionTeam for the single fire)
        eligible = [i for i in range(n) if mirror[i] == IDLE or mirror[i] == PROT]
        if len(eligible) >= 2:
            # proximityToFire; ties: TIES=1 current members first (stable), TIES=0 uniformly random (solver-arbitrary)
            stable = p.get("TIES", 1) >= 0.5
            key = {i: (-dist_to["Fire"][pos[i]], 1 if (stable and mirror[i] == PROT) else 0, rng.random()) for i in eligible}
            selected = sorted(eligible, key=lambda i: key[i], reverse=True)[:3]
            for i in selected:
                if rng.random() < p["PMSG"]:
                    mirror[i] = PROT
        # 2. component state resolution + syncFields
        for i in range(n):
            tank_empty = water[i] <= 1e-9
            refilling_at_refuge = at(i, "Refuge") and water[i] < p["WCAP"] - 1e-9
            mirror_prot = mirror[i] == PROT

            def constraint(sel):
                operational = len(sel) == 1  # TCOF StateOr selects exactly one child
                imp = ("Protecting" not in sel) or mirror_prot
                equiv = ("Refilling" in sel) == (refilling_at_refuge or tank_empty)
                return operational and imp and equiv

            sel = resolve_states(ATOMIC, constraint, lambda s: 1 if "Protecting" in s else 0, rng)
            mirror[i] = REFILL if "Refilling" in sel else (PROT if "Protecting" in sel else IDLE)
        nprot = sum(1 for i in range(n) if mirror[i] == PROT)
        if nprot >= 2 and out["team_formed_at"] is None:
            out["team_formed_at"] = t
        if nprot > 3:
            out["overstaffed"] = True
        # 3. actuation
        extinguishing = 0
        for i in range(n):
            refilling_at_refuge = at(i, "Refuge") and water[i] < p["WCAP"] - 1e-9
            if mirror[i] == REFILL and not refilling_at_refuge:
                step_towards(i, "Refuge")
            elif mirror[i] == PROT:
                if at(i, "Fire"):
                    if water[i] > 1e-9:
                        water[i] = max(0.0, water[i] - p["WUSE"])
                        extinguishing += 1
                else:
                    step_towards(i, "Fire")
        # 4. environment
        for i in range(n):
            if at(i, "Refuge"):
                water[i] = min(p["WCAP"], water[i] + p["REFILL"])
        x += p["G"] + rng.normal(0.0, p["SIGMA"]) - p["E"] * extinguishing
        if x <= 0 or x >= p["XMAX"] or t >= tmax:
            out.update(t_done=t, fire_out=x <= 0, burned=x >= p["XMAX"])
            return out


def outcomes_for(spec, res):
    tf = res["team_formed_at"]
    return {
        "fire_out_by:30": bool(res["fire_out"] and res["t_done"] <= 30),
        "burned_down": bool(res["burned"]),
        "time_to_done": float(res["t_done"]),
        "team_formed_by:2": bool(tf is not None and tf <= 2),
        "overstaffed": bool(res["overstaffed"]),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--N", type=int)
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--set", action="append", default=[], help="override param KEY=VALUE")
    a = ap.parse_args(argv)
    spec = load_spec(a.spec)
    for kv in a.set:
        k, v = kv.split("=")
        spec["params"][k] = float(v)
    n = a.N or int(spec["params"]["N"])
    rng = np.random.default_rng(a.seed)
    outs = [outcomes_for(spec, run_once(spec, n, rng)) for _ in range(a.runs)]
    json.dump({"scenario": spec["scenario"], "N": n, "runs": a.runs, "seed": a.seed,
               "params": spec["params"], "results": summarise(spec, outs)}, sys.stdout, indent=1)


if __name__ == "__main__":
    main()

