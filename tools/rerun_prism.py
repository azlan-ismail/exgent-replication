#!/usr/bin/env python3
"""Re-run PRISM on every recorded model and compare with the recorded results.

Each recorded run keeps a PRISM log whose "Command line:" gives the model, the
property file and the engine options. This script repeats that command on the
model in this repository (absolute paths from the original machines are mapped
to the repository, and -export* options are dropped), then compares every
"Result:" line with the log, in order, at a relative tolerance of 1e-9. A few
recorded runs stopped before their last properties; for those, only the
recorded results are compared.

Usage: python3 tools/rerun_prism.py [--prism PATH] [--only SUBSTRING]
                                     [--timeout SECONDS] [--max-states N] [--list]
PRISM 4.9 is found from --prism, then $PRISM, then
validation/tools/prism-4.9-linux64-x86/bin/prism, then `prism` on the PATH.
Writes a summary to prism_rerun_report.json in the current directory.
"""
import argparse, json, math, os, pathlib, re, shlex, shutil, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULT = re.compile(r'^Result: (.*)$', re.M)
SKIP_WITH_ARG = {'-exportstates', '-exporttrans', '-exportlabels', '-exportstaterewards',
                 '-exporttransrewards', '-exportresults', '-exportvector', '-exportsteadystate',
                 '-exporttransient', '-exportprism', '-exportdot', '-exportmodel', '-mainlog',
                 '-exportprodstates', '-exportprodtrans', '-exportstrat', '-exportadv'}


def find_prism(cli):
    for c in [cli, os.environ.get('PRISM'), ROOT / 'validation/tools/prism-4.9-linux64-x86/bin/prism',
              shutil.which('prism')]:
        if c and pathlib.Path(c).exists():
            return str(c)
    sys.exit('PRISM 4.9 not found: pass --prism or set PRISM')


def map_path(arg):
    """Map an absolute path from the original machine onto this repository."""
    parts = pathlib.PurePosixPath(arg).parts
    for i in range(1, len(parts)):
        cand = ROOT.joinpath(*parts[i:])
        if cand.exists():
            return str(cand)
    return None


def parse_command(log):
    m = re.search(r'^Command line: (.*)$', log, re.M)
    if not m:
        return None
    toks = shlex.split(m.group(1))[1:]
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t.startswith('-export') or t in SKIP_WITH_ARG:
            i += 1
            # -exportX takes one argument unless the next token is an option
            if i < len(toks) and not toks[i].startswith('-'):
                i += 1
            continue
        if t.startswith('/'):
            mapped = map_path(t)
            if mapped is None:
                raise FileNotFoundError(t)
            t = mapped
        out.append(t)
        i += 1
    return out


def value(s):
    s = s.strip()
    head = s.split(' (')[0].strip()
    if head in ('true', 'false'):
        return head
    try:
        return float(head)
    except ValueError:
        return head


def same(a, b, rel=1e-9, absol=1e-12):
    if isinstance(a, float) and isinstance(b, float):
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        if math.isinf(a) or math.isinf(b):
            return a == b
        return abs(a - b) <= max(absol, rel * max(abs(a), abs(b)))
    return a == b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--prism')
    ap.add_argument('--only', help='only logs whose path contains this text')
    ap.add_argument('--timeout', type=int, default=1800)
    ap.add_argument('--max-states', type=int,
                    help='skip runs whose log records more reachable states than this')
    ap.add_argument('--list', action='store_true', help='list the recorded runs and stop')
    a = ap.parse_args()
    logs = sorted(p for p in (ROOT / 'validation').rglob('*.log')
                  if 'prism' in p.name and 'tools' not in p.relative_to(ROOT).parts
                  and (not a.only or a.only in str(p)))
    if a.list:
        for p in logs:
            print(p.relative_to(ROOT))
        print(len(logs), 'recorded PRISM runs')
        return
    prism = find_prism(a.prism)
    report, failures = [], 0
    for p in logs:
        rel = str(p.relative_to(ROOT))
        log = p.read_text(errors='replace')
        expected = [value(x) for x in RESULT.findall(log)]
        entry = {'log': rel, 'expected': len(expected)}
        states = [int(x) for x in re.findall(r'^States:\s+(\d+)', log, re.M)]
        if a.max_states and states and max(states) > a.max_states:
            entry.update(status='skipped', detail=f'{max(states)} states')
            report.append(entry); print('SKIPPED ', rel, f'({max(states)} states)'); continue
        try:
            args = parse_command(log)
        except FileNotFoundError as e:
            entry.update(status='model missing', detail=str(e))
            report.append(entry); failures += 1
            print('MISSING ', rel, e); continue
        if args is None or not expected:
            entry.update(status='no command or results in log')
            report.append(entry); print('SKIP    ', rel); continue
        t0 = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run([prism, *args], cwd=tmp, capture_output=True, text=True,
                                   timeout=a.timeout)
                got = [value(x) for x in RESULT.findall(r.stdout)]
            except subprocess.TimeoutExpired:
                got = None
        entry['seconds'] = round(time.time() - t0, 1)
        if got is None:
            entry['status'] = 'timeout'; failures += 1
        elif len(got) < len(expected) or not all(same(x, y) for x, y in zip(got, expected)):
            entry.update(status='differs', got=[str(x) for x in got], want=[str(x) for x in expected])
            failures += 1
        else:
            # Some recorded runs stopped before the last properties (see
            # validation/REEXECUTION_2026-11-18.md); extra results are reported, not compared.
            entry['status'] = 'match'
            if len(got) > len(expected):
                entry['extra_results_not_recorded'] = [str(x) for x in got[len(expected):]]
        report.append(entry)
        print(f"{entry['status'].upper():8} {rel} ({len(expected)} results, {entry['seconds']} s)")
    pathlib.Path('prism_rerun_report.json').write_text(json.dumps(report, indent=1) + '\n')
    n = sum(e['status'] == 'match' for e in report)
    print(f'{n} of {len(report)} recorded PRISM runs reproduced; {failures} failed')
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
