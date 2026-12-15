"""Shared helpers for the ExGenT v2 reference simulators.

The simulators are the ground truth of the evaluation. They execute the TCOF
scenario semantics directly (periodic sensing -> ensemble resolution ->
component state resolution -> actuation -> environment) on the *concrete*
environment (continuous quantities, grid positions), and they are written
independently of the ExGenT transformation: they never read generated models,
resolution tables or abstraction levels.
"""
import itertools
import json
import math
from collections import deque

import numpy as np


def load_spec(path):
    with open(path) as f:
        return json.load(f)


def resolve_states(atomic, constraint, utility, rng):
    """Brute-force TCOF state resolution: among all subsets of atomic states that
    satisfy `constraint(sel)` pick one with maximal `utility(sel)`; ties are broken
    uniformly at random (TCOF delegates to a CP solver whose choice is arbitrary)."""
    best, best_u = [], None
    for r in range(len(atomic) + 1):
        for combo in itertools.combinations(atomic, r):
            sel = frozenset(combo)
            if not constraint(sel):
                continue
            u = utility(sel)
            if best_u is None or u > best_u:
                best, best_u = [sel], u
            elif u == best_u:
                best.append(sel)
    if not best:
        raise RuntimeError("no consistent state selection")
    return best[rng.integers(len(best))]


def bfs_paths(width, height, blocked_rects, target):
    """Shortest-path distance and next-hop field towards `target` on a 4-connected grid."""
    blocked = set()
    for x1, y1, x2, y2 in blocked_rects:
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                blocked.add((x, y))
    dist = {tuple(target): 0}
    q = deque([tuple(target)])
    while q:
        c = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c[0] + dx, c[1] + dy)
            if 0 <= n[0] < width and 0 <= n[1] < height and n not in blocked and n not in dist:
                dist[n] = dist[c] + 1
                q.append(n)
    return dist


def wilson(k, n, z=1.96):
    if n == 0:
        return (math.nan, math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def mean_ci(xs, z=1.96):
    xs = np.asarray(xs, dtype=float)
    m = float(xs.mean())
    h = z * float(xs.std(ddof=1)) / math.sqrt(len(xs)) if len(xs) > 1 else math.nan
    return (m, m - h, m + h)


def summarise(spec, outcomes):
    """outcomes: list of dicts produced per run; spec properties carry a `sim` key
    of the form name or name:arg, matched by the simulator's outcome keys."""
    res = {}
    for prop in spec["properties"]:
        key = prop["sim"]
        vals = [o[key] for o in outcomes]
        if all(isinstance(v, (bool, np.bool_)) for v in vals):
            est, lo, hi = wilson(sum(bool(v) for v in vals), len(vals))
            kind = "probability"
        else:
            est, lo, hi = mean_ci(vals)
            kind = "expectation"
        res[prop["id"]] = {"estimate": est, "ci_low": lo, "ci_high": hi, "kind": kind, "runs": len(vals)}
    return res

