"""Builds the tables, figures and numeric macros of the consolidated rerun from validation/v3/results.

Usage: python3 validation/v3/make_v3_outputs.py OUTDIR
Writes OUTDIR/tables/*.tex, OUTDIR/tables/numbers.tex and OUTDIR/figures/*.pdf.
Every number quoted from the consolidated rerun in the manuscript comes from here.
"""
import csv, json, math, os, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

RES = Path(__file__).resolve().parent / "results"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "paper")
(OUT / "tables").mkdir(parents=True, exist_ok=True)
(OUT / "figures").mkdir(parents=True, exist_ok=True)

C_AWARE, C_AGN, C_DTMC, C_SIM = "#2a78d6", "#eb6834", "#1baf7a", "#52514e"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e4e3df", "grid.linewidth": 0.6, "axes.edgecolor": "#8a8984", "lines.linewidth": 1.6,
                     "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight"})

LABEL = {"FB1": "P(out $\\le$30)", "FB2": "P(burned)", "FB3": "E[mission time]", "FB4": "P(team $\\le$2)",
         "FB5": "P($>$3 protecting)", "SH1": "P($>$2 heating $\\le$24)", "SH2": "E[energy $\\le$24]",
         "SH3": "E[discomfort $\\le$24]", "SH4": "P(all comfort $\\le$8)"}
PLAIN = {k: v.replace("$\\le$", "≤").replace("$>$", ">").replace("$", "") for k, v in LABEL.items()}


def rows(name):
    p = RES / name
    return list(csv.DictReader(open(p))) if p.exists() else []


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


def fmt(v, kind):
    if v is None or math.isnan(v):
        return "--"
    if math.isinf(v):
        return "$\\infty$"
    return f"{v:.3f}" if kind == "probability" else f"{v:.2f}"


def inci(r, key):
    return f(r["sim_lo"]) - 1e-9 <= f(r[key]) <= f(r["sim_hi"]) + 1e-9


macros = {}
WORDS = "zero one two three four five six seven eight nine".split()
def M(name, value):
    # LaTeX macro names cannot contain digits: FB1 -> FBone, N4 -> Nfour
    macros["".join(WORDS[int(c)] if c.isdigit() else c for c in name)] = value


def err(r, key):
    v, s = f(r[key]), f(r["sim"])
    if r["kind"] == "probability":
        return abs(v - s)
    return abs(v - s) / abs(s) if s else math.nan


def mean(xs):
    xs = [x for x in xs if not math.isnan(x) and not math.isinf(x)]
    return sum(xs) / len(xs) if xs else math.nan


def pct(x):
    return f"{100 * x:.1f}\\%"

# ------------------------------------------------------------------ encodings
E = rows("encodings.csv")
if E:
    M("EncMaxDiff", f"${max(f(r['max_abs_diff']) for r in E):.1e}".replace("e-", "\\cdot10^{-") + "}$")
    for case, tag in (("fire", "Fire"), ("home", "Home")):
        r = next(r for r in E if r["case"] == case and r["mode"] == "aware")
        M(f"EncRatio{tag}", f"{f(r['product_states']) / f(r['counting_states']):.1f}")

# ------------------------------------------------------------------ CTMC conformance
C = rows("conformance.csv")
if C:
    cong = [r for r in C if r["case"] == "fire" and r["regime"] == "congested"]
    home = [r for r in C if r["case"] == "home"]
    for tag, sel in (("Cong", cong), ("Home", home)):
        for mode, mt in (("aware", "Aware"), ("agnostic", "Agn")):
            s = [r for r in sel if r["mode"] == mode and f(r["ctmc"]) == f(r["ctmc"]) and not math.isinf(f(r["ctmc"]))]
            M(f"{tag}{mt}MAE", f"{mean([err(r, 'ctmc') for r in s if r['kind'] == 'probability']):.3f}")
            M(f"{tag}{mt}MRE", pct(mean([err(r, 'ctmc') for r in s if r['kind'] != 'probability'])))
            M(f"{tag}{mt}InCI", f"{sum(inci(r, 'ctmc') for r in s)}/{len(s)}")
    # aware vs agnostic: count comparisons where both exist and differ
    closer = total = 0
    for a in C:
        if a["mode"] != "aware":
            continue
        g = next((r for r in C if r["mode"] == "agnostic" and r["case"] == a["case"] and r["regime"] == a["regime"]
                  and r["N"] == a["N"] and r["property"] == a["property"]), None)
        if not g or math.isinf(f(g["ctmc"])) or math.isnan(f(g["ctmc"])):
            continue
        ea, eg = err(a, "ctmc"), err(g, "ctmc")
        if abs(f(a["ctmc"]) - f(g["ctmc"])) < 1e-9:
            continue
        total += 1
        closer += ea < eg
    M("CloserCount", str(closer)); M("CompareCount", str(total))
    times = [f(r["ctmc"]) for r in cong if r["mode"] == "agnostic" and r["property"] == "FB3"]
    M("AgnTimeLo", f"{min(times):.0f}"); M("AgnTimeHi", f"{max(times):.0f}")
    st = [f(r["sim"]) for r in cong if r["mode"] == "aware" and r["property"] == "FB3"]
    M("SimTimeLo", f"{min(st):.0f}"); M("SimTimeHi", f"{max(st):.0f}")
    # free-flow ladder
    ff = [r for r in C if r["regime"].startswith("free-flow") and r["mode"] == "aware"]
    if ff:
        best = [r for r in ff if r["regime"].endswith("R3")]
        for r in best:
            M(f"FFCtmc{r['property']}", fmt(f(r["ctmc"]), r["kind"]))
            M(f"FFSim{r['property']}", fmt(f(r["sim"]), r["kind"]))
        M("FFCtmcStates", f"{int(f(best[0]['states'])):,}")
    # table: CTMC conformance
    L = ["\\begin{table*}[tbp]", "\\centering",
         "\\caption{RQ3/RQ4: corrected product-equivalent (counting) CTMCs, trait-aware and trait-agnostic, against the corrected reference simulator "
         "(3,000 runs, fresh seed; mean or proportion with 95\\% CI). \\checkmark{} marks model values inside the interval; -- = exceeded the 1,500\\,s limit. Fire: congested travel regime.}",
         "\\label{tab:ctmc}", "\\small", "\\resizebox{\\textwidth}{!}{\\begin{tabular}{@{}llrrrr@{}}", "\\toprule",
         "Case, $N$ & Property & Simulator [95\\% CI] & Trait-aware & Trait-agnostic \\\\", "\\midrule"]
    for case, sel in (("Fire", cong), ("Home", home)):
        for n in sorted({int(r["N"]) for r in sel}):
            pids = [r["property"] for r in sel if int(r["N"]) == n and r["mode"] == "aware"]
            for k, pid in enumerate(pids):
                a = next(r for r in sel if int(r["N"]) == n and r["property"] == pid and r["mode"] == "aware")
                g = next((r for r in sel if int(r["N"]) == n and r["property"] == pid and r["mode"] == "agnostic"), None)
                kd = a["kind"]
                ck = lambda r: " \\checkmark" if r and not math.isinf(f(r["ctmc"])) and inci(r, "ctmc") else ""
                gv = "--" if g is None or math.isinf(f(g["ctmc"])) or math.isnan(f(g["ctmc"])) else fmt(f(g["ctmc"]), kd) + ck(g)
                L.append(f"{case + f', {n}' if k == 0 else ''} & {LABEL[pid]} & {fmt(f(a['sim']), kd)} [{fmt(f(a['sim_lo']), kd)}, {fmt(f(a['sim_hi']), kd)}] & "
                         f"{fmt(f(a['ctmc']), kd)}{ck(a)} & {gv} \\\\")
            L.append("\\midrule")
    L[-1] = "\\bottomrule"
    L += ["\\end{tabular}}", "\\end{table*}", ""]
    (OUT / "tables" / "tab_ctmc.tex").write_text("\n".join(L))

    # figure
    panels = [("fire", "congested", "FB1"), ("fire", "congested", "FB3"), ("fire", "congested", "FB5"),
              ("home", "default", "SH2"), ("home", "default", "SH3"), ("home", "default", "SH4")]
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.0))
    for ax, (case, regime, pid) in zip(axes.flat, panels):
        sel = [r for r in C if r["case"] == case and r["regime"] == regime and r["property"] == pid]
        ns = sorted({int(r["N"]) for r in sel})
        sim = {int(r["N"]): r for r in sel if r["mode"] == "aware"}
        x = [n for n in ns if n in sim]
        y = [f(sim[n]["sim"]) for n in x]
        ax.errorbar(x, y, yerr=[[max(0.0, y[i] - f(sim[n]["sim_lo"])) for i, n in enumerate(x)], [max(0.0, f(sim[n]["sim_hi"]) - y[i]) for i, n in enumerate(x)]],
                    color=C_SIM, marker="s", ms=4, capsize=2, lw=1.2, label="simulator (95% CI)")
        for mode, col, mk in (("aware", C_AWARE, "o"), ("agnostic", C_AGN, "^")):
            pts = sorted((int(r["N"]), f(r["ctmc"])) for r in sel if r["mode"] == mode and not math.isinf(f(r["ctmc"])) and not math.isnan(f(r["ctmc"])))
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, marker=mk, ms=4.5, label=f"CTMC trait-{mode}")
        ax.set_title(("Fire: " if case == "fire" else "Home: ") + PLAIN[pid], fontsize=8, loc="left")
        ax.set_xticks(ns)
        ax.set_xlabel("brigades" if case == "fire" else "rooms", color="#52514e")
    axes[0, 0].legend(loc="best", fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "figures" / "fig_ctmc.pdf")
    fig.savefig(OUT / "figures" / "fig_ctmc.png", dpi=200)
    plt.close(fig)

# ------------------------------------------------------------------ DTMC
D = rows("dtmc.csv")
if D:
    for mode, mt in (("aware", "Aware"), ("agnostic", "Agn")):
        s = [r for r in D if r["mode"] == mode and not math.isinf(f(r["ctmc"])) and not math.isnan(f(r["ctmc"]))]
        pe = [err(r, "ctmc") for r in s if r["kind"] == "probability"]
        ee = [err(r, "ctmc") for r in s if r["kind"] != "probability"]
        M(f"Dtmc{mt}MAE", f"{mean(pe):.3f}"); M(f"Dtmc{mt}MaxAE", f"{max(pe):.3f}")
        M(f"Dtmc{mt}MRE", pct(mean(ee))); M(f"Dtmc{mt}MaxRE", pct(max(ee)))
        M(f"Dtmc{mt}InCI", f"{sum(inci(r, 'ctmc') for r in s)}/{len(s)}")
    ffd = [r for r in D if r["case"] == "fire" and r["regime"] == "free-flow" and r["N"] == "3" and r["mode"] == "aware"]
    for r in ffd:
        M(f"FFDtmc{r['property']}", fmt(f(r["ctmc"]), r["kind"]))
        M(f"FFDtmcSim{r['property']}", fmt(f(r["sim"]), r["kind"]))
    if ffd:
        M("FFDtmcStates", f"{int(f(ffd[0]['states'])):,}")
    L = ["\\begin{table*}[tbp]", "\\centering",
         "\\caption{RQ3/RQ4: corrected periodic DTMCs (trait-aware, trait-agnostic) against the corrected reference simulator (3,000 runs, fresh seed). "
         "Component-status properties are observed after resolution, the comfort event after the environment step. \\checkmark{} marks values inside the 95\\% CI.}",
         "\\label{tab:dtmc}", "\\small", "\\resizebox{\\textwidth}{!}{\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
         "Case, regime, $N$ & Property & Simulator [95\\% CI] & Trait-aware & Trait-agnostic & States (aware) \\\\", "\\midrule"]
    keys = []
    for r in D:
        k = (r["case"], r["regime"], r["N"])
        if k not in keys:
            keys.append(k)
    for case, regime, n in keys:
        sel = [r for r in D if (r["case"], r["regime"], r["N"]) == (case, regime, n)]
        pids = [r["property"] for r in sel if r["mode"] == "aware"]
        for k, pid in enumerate(pids):
            a = next(r for r in sel if r["property"] == pid and r["mode"] == "aware")
            g = next((r for r in sel if r["property"] == pid and r["mode"] == "agnostic"), None)
            kd = a["kind"]
            ck = lambda r: " \\checkmark" if r and inci(r, "ctmc") else ""
            name = f"{'Fire' if case == 'fire' else 'Home'}, {regime}, {n}" if k == 0 else ""
            st = f"{int(f(a['states'])):,}" if k == 0 else ""
            L.append(f"{name} & {LABEL[pid]} & {fmt(f(a['sim']), kd)} [{fmt(f(a['sim_lo']), kd)}, {fmt(f(a['sim_hi']), kd)}] & {fmt(f(a['ctmc']), kd)}{ck(a)} & "
                     f"{fmt(f(g['ctmc']), kd) + ck(g) if g else '--'} & {st} \\\\")
        L.append("\\midrule")
    L[-1] = "\\bottomrule"
    L += ["\\end{tabular}}", "\\end{table*}", ""]
    (OUT / "tables" / "tab_dtmc.tex").write_text("\n".join(L))

# ------------------------------------------------------------------ tie-break
T = rows("tiebreak.csv")
for r in T:
    M(f"Tie{r['property']}N{r['N']}{r['tiebreak'].capitalize()}", f"{f(r['sim']):.3f}")
if C:
    for n in ("4", "5"):
        r = next((r for r in C if r["case"] == "fire" and r["regime"] == "congested" and r["N"] == n and r["mode"] == "aware" and r["property"] == "FB5"), None)
        if r:
            M(f"CtmcFBfiveN{n}", f"{f(r['ctmc']):.3f}")
            M(f"SimFBfiveN{n}", f"{f(r['sim']):.3f}")
            g = next((x for x in C if x["case"] == "fire" and x["regime"] == "congested" and x["N"] == n and x["mode"] == "agnostic" and x["property"] == "FB5"), None)
            if g:
                M(f"AgnFBfiveN{n}", f"{f(g['ctmc']):.3f}")

# ------------------------------------------------------------------ scalability
S = [r for r in rows("scalability.csv") if r.get("status") == "ok"]
if S:
    for case, tag in (("fire", "Fire"), ("home", "Home")):
        for enc, et in (("product", "Prod"), ("counting", "Cnt")):
            ns = [int(r["N"]) for r in S if r["case"] == case and r["encoding"] == enc]
            M(f"Scal{tag}{et}MaxN", str(max(ns)) if ns else "--")
        common = sorted({int(r["N"]) for r in S if r["case"] == case and r["encoding"] == "product"} &
                        {int(r["N"]) for r in S if r["case"] == case and r["encoding"] == "counting"})
        if common:
            n = common[-1]
            p = next(r for r in S if r["case"] == case and r["encoding"] == "product" and int(r["N"]) == n)
            c = next(r for r in S if r["case"] == case and r["encoding"] == "counting" and int(r["N"]) == n)
            M(f"Scal{tag}Ratio", f"{f(p['states']) / f(c['states']):.0f}")
            M(f"Scal{tag}RatioN", str(n))
    tms = [f(r["transform_ms_mean"]) for r in S]
    M("TransformMinS", f"{min(tms) / 1000:.1f}"); M("TransformMaxS", f"{max(tms) / 1000:.1f}")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.4))
    for ax, case in zip(axes, ("fire", "home")):
        for enc, col, mk in (("product", C_AWARE, "o"), ("counting", C_AGN, "^")):
            pts = sorted((int(r["N"]), f(r["states"])) for r in S if r["case"] == case and r["encoding"] == enc)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, marker=mk, ms=4.5, label=f"{enc} encoding")
        ax.set_yscale("log")
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax.set_ylabel("reachable states", color="#52514e")
        ax.set_xlabel("brigades" if case == "fire" else "rooms", color="#52514e")
        ax.set_title("Fire brigade" if case == "fire" else "Smart home", fontsize=8, loc="left")
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "figures" / "fig_scalability.pdf")
    fig.savefig(OUT / "figures" / "fig_scalability.png", dpi=200)
    plt.close(fig)
    L = ["\\begin{table}[tbp]", "\\centering", "\\caption{RQ5: reachable states and PRISM time (build and check, seconds) of the corrected CTMC encodings. -- = exceeded 600\\,s.}",
         "\\label{tab:scal}", "\\small", "\\resizebox{\\ifdim\\width>\\columnwidth\\columnwidth\\else\\width\\fi}{!}{\\begin{tabular}{@{}lrrrrr@{}}", "\\toprule",
         "Case & $N$ & Product states & Product s & Counting states & Counting s \\\\", "\\midrule"]
    allS = rows("scalability.csv")
    for case in ("fire", "home"):
        for n in sorted({int(r["N"]) for r in allS if r["case"] == case}):
            cells = []
            for enc in ("product", "counting"):
                r = next((r for r in allS if r["case"] == case and r["encoding"] == enc and int(r["N"]) == n), None)
                if r and r.get("status") == "ok":
                    cells += [f"{int(f(r['states'])):,}", f"{f(r['prism_wall_s']):.1f}"]
                else:
                    cells += ["--", "--"]
            if cells == ["--"] * 4:
                continue
            L.append(f"{'Fire' if case == 'fire' else 'Home'} & {n} & " + " & ".join(cells) + " \\\\")
        L.append("\\midrule")
    L[-1] = "\\bottomrule"
    L += ["\\end{tabular}}", "\\end{table}", ""]
    (OUT / "tables" / "tab_scal.tex").write_text("\n".join(L))

(OUT / "tables" / "numbers.tex").write_text(
    "% generated by validation/v3/make_v3_outputs.py\n" + "\n".join(f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(macros.items())) + "\n")
print(json.dumps(macros, indent=1))
