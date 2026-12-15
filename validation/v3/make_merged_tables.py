"""Reporting tables for the consolidated rerun, in the layout of the manuscript.

Usage: python3 validation/v3/make_merged_tables.py OUTDIR
Reads validation/v3/results/*.csv only; does not rerun any experiment.
Writes OUTDIR/tables/tab_rerun_summary.tex and OUTDIR/tables/tab_timing_targets.tex.
"""
import csv, math, sys
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"
OUT = Path(sys.argv[1]) / "tables"
OUT.mkdir(parents=True, exist_ok=True)


def rows(name):
    return list(csv.DictReader(open(RES / name)))


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


def ok(r):
    v = f(r["ctmc"])
    return not (math.isnan(v) or math.isinf(v))


def err(r):
    v, s = f(r["ctmc"]), f(r["sim"])
    return abs(v - s) if r["kind"] == "probability" else abs(v - s) / abs(s)


def mean(xs):
    return sum(xs) / len(xs) if xs else math.nan


def cell(sel, kind, pct):
    xs = [err(r) for r in sel if ok(r) and (r["kind"] == "probability") == (kind == "p")]
    if not xs:
        return "--"
    return f"{100 * mean(xs):.1f}\\%" if pct else f"{mean(xs):.3f}"


C, D = rows("conformance.csv"), rows("dtmc.csv")
families = [
    ("CTMC (counting)", "Fire, congested", "2--5", [r for r in C if r["case"] == "fire" and r["regime"] == "congested"]),
    ("CTMC (counting)", "Smart home", "2--4", [r for r in C if r["case"] == "home"]),
    ("Three-phase DTMC", "Fire, congested", "2--3", [r for r in D if r["case"] == "fire" and r["regime"] == "congested"]),
    ("Three-phase DTMC", "Fire, free-flow", "2--3", [r for r in D if r["case"] == "fire" and r["regime"] == "free-flow"]),
    ("Three-phase DTMC", "Smart home", "2--3", [r for r in D if r["case"] == "home"]),
]
L = ["\\begin{table*}[!t]", "\\centering\\small",
     "\\caption{Consolidated rerun: mean deviation of generated-model values from the investigator-authored reference simulator "
     "(3,000 runs per configuration, seed 20261112). Probabilities: mean absolute difference. Expectations: mean relative difference. "
     "The bundled baseline replaces timing, delivery and priority bindings together. Values that exceeded the time limit are excluded; "
     "per-property values are in \\ref{app:rerun}.}",
     "\\label{tab:rerunsummary}",
     "\\begin{tabular}{@{}lllrrrrr@{}}", "\\toprule",
     " & & & & \\multicolumn{2}{c}{With trait bindings} & \\multicolumn{2}{c}{Bundled baseline}\\\\",
     "\\cmidrule(lr){5-6}\\cmidrule(l){7-8}",
     "Target & Scenario & $N$ & Values & Probabilities & Expectations & Probabilities & Expectations\\\\", "\\midrule"]
for target, scen, ns, sel in families:
    a = [r for r in sel if r["mode"] == "aware"]
    g = [r for r in sel if r["mode"] == "agnostic"]
    L.append(f"{target} & {scen} & {ns} & {sum(ok(r) for r in a)} & {cell(a, 'p', False)} & {cell(a, 'e', True)} & "
             f"{cell(g, 'p', False)} & {cell(g, 'e', True)}\\\\")
L += ["\\bottomrule", "\\end{tabular}", "\\end{table*}", ""]
(OUT / "tab_rerun_summary.tex").write_text("\n".join(L))

# free-flow N=3: simulator vs finest CTMC vs DTMC
ff_c = {r["property"]: r for r in C if r["regime"] == "free-flow/R3" and r["mode"] == "aware"}
ff_d = {r["property"]: r for r in D if r["case"] == "fire" and r["regime"] == "free-flow" and r["N"] == "3" and r["mode"] == "aware"}
names = {"FB1": "Fire out within 30 periods", "FB2": "Building burned", "FB3": "Expected mission time (periods)"}
L = ["\\begin{table}[!t]", "\\centering\\small",
     "\\caption{Near-deterministic travel (free-flow regime, three brigades): reference simulator, finest CTMC tried "
     f"({int(f(ff_c['FB1']['states'])):,} states) and three-phase DTMC ({int(f(ff_d['FB1']['states'])):,} states). "
     "Intervals are 95\\% Wilson or normal intervals from 3,000 runs.}",
     "\\label{tab:timingtargets}",
     "\\resizebox{\\columnwidth}{!}{\\begin{tabular}{@{}lrrr@{}}", "\\toprule",
     "Property & Simulator [95\\% interval] & CTMC & DTMC\\\\", "\\midrule"]
for pid, nm in names.items():
    c, d = ff_c[pid], ff_d[pid]
    fm = (lambda v: f"{v:.3f}") if c["kind"] == "probability" else (lambda v: f"{v:.2f}")
    L.append(f"{nm} & {fm(f(d['sim']))} [{fm(f(d['sim_lo']))}, {fm(f(d['sim_hi']))}] & {fm(f(c['ctmc']))} & {fm(f(d['ctmc']))}\\\\")
L += ["\\bottomrule", "\\end{tabular}}", "\\end{table}", ""]
(OUT / "tab_timing_targets.tex").write_text("\n".join(L))
print(open(OUT / "tab_rerun_summary.tex").read())
print(open(OUT / "tab_timing_targets.tex").read())
