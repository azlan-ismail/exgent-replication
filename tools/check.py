#!/usr/bin/env python3
"""Check this replication package.

  python3 tools/check.py hashes   offline, seconds: every recorded file matches the
                                  SHA-256 in the experiment manifests
  python3 tools/check.py rq5      about a minute: regenerate the RQ5 numbers, Table 11
                                  and Table S4 from the recorded results and compare
                                  them with the values printed in the paper
  python3 tools/check.py fig4     seconds: recompute the Figure 4 summary from the
                                  recorded sensitivity runs and redraw the figure
  python3 tools/check.py prism    about 30 to 60 minutes: re-run PRISM 4.9 on every
                                  recorded model (tools/rerun_prism.py); add
                                  --max-states 1000000 for a 5-minute subset
  python3 tools/check.py all      hashes, rq5, fig4 and prism

Files removed or edited for the public release are listed, with their original
SHA-256, in tools/RELEASE_CHANGES.json; the hash check takes them into account.
"""
import hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
V = ROOT / 'validation'
RELEASE = json.loads((ROOT / 'tools/RELEASE_CHANGES.json').read_text())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_hashes():
    removed = set(RELEASE['removed'])
    restored = set(RELEASE['restored_by_fetch'])
    edited = {k: v['release_sha256'] for k, v in RELEASE['edited'].items()}
    manifests = [('validation/package_manifest.json', ROOT,
                  json.loads((V / 'package_manifest.json').read_text()))]
    for stage in ['stage2', 'stage3', 'stage4']:
        manifests.append((f'validation/{stage}/manifest.json', V / stage,
                          json.loads((V / stage / 'manifest.json').read_text())))
    up = json.loads((V / 'step5/UPLOAD_MANIFEST.json').read_text())
    manifests.append(('validation/step5/UPLOAD_MANIFEST.json', ROOT,
                      {e['path']: e['sha256'] for e in up['files']}))
    total = bad = skipped = waiting = 0
    for label, base, entries in manifests:
        for name, digest in entries.items():
            path = base / name
            key = path.relative_to(ROOT).as_posix()
            if key in removed:
                skipped += 1
                continue
            if key in restored and not path.exists():
                waiting += 1
                continue
            total += 1
            if not path.exists() or sha(path) != edited.get(key, digest):
                bad += 1
                print('MISMATCH', label, key)
    print(f'hashes: {total - bad} of {total} manifest entries match; '
          f'{skipped} entries are third-party archives that are not redistributed')
    if waiting:
        print(f'hashes: {waiting} entries for TCOF-derived files not checked: '
              'run python3 tools/fetch_third_party.py first')
    return bad == 0


def numbers_in_rows(paths):
    out = []
    for p in paths:
        for line in pathlib.Path(p).read_text().splitlines():
            if '&' in line and not line.lstrip().startswith('%'):
                out += re.findall(r'(?<![A-Za-z0-9.])-?\d[\d,]*(?:\.\d+)?', line)
    return out


def check_rq5():
    want = json.loads((ROOT / 'tools/expected/rq5_manuscript_values.json').read_text())
    with tempfile.TemporaryDirectory() as out:
        for script in ['make_v3_outputs.py', 'make_merged_tables.py']:
            subprocess.run([sys.executable, str(V / 'v3' / script), out], check=True,
                           stdout=subprocess.DEVNULL)
        t = pathlib.Path(out) / 'tables'
        macros = dict(re.findall(r'\\newcommand\{\\(\w+)\}\{([^}]*)\}',
                                 (t / 'numbers.tex').read_text()))
        checks = {
            'numbers quoted in the text of RQ4, RQ5 and the conclusion': macros == want['numbers_tex'],
            'Table 11 (generated models against the reference simulators)':
                numbers_in_rows([t / 'tab_rerun_summary.tex', t / 'tab_timing_targets.tex'])
                == want['table_generated_models_vs_simulators'],
            'Table S4 (reachable states and PRISM time)':
                numbers_in_rows([t / 'tab_scal.tex']) == want['table_S4_scalability'],
        }
    for k, ok in checks.items():
        print('rq5:', 'MATCH  ' if ok else 'DIFFERS', k)
    return all(checks.values())


def check_fig4():
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / 'stage4'
        (copy / 'results').mkdir(parents=True)
        shutil.copy(V / 'stage4/make_outputs.py', copy)
        shutil.copy(V / 'stage4/results/sensitivity.json', copy / 'results')
        subprocess.run([sys.executable, str(copy / 'make_outputs.py')], check=True,
                       stdout=subprocess.DEVNULL)
        got = json.loads((copy / 'results/sensitivity_summary.json').read_text())
        shutil.copy(copy / 'results/sensitivity.pdf', pathlib.Path.cwd() / 'figure4_regenerated.pdf')
    want = json.loads((V / 'stage4/results/sensitivity_summary.json').read_text())
    ok = got == want
    print('fig4:', 'MATCH  ' if ok else 'DIFFERS',
          'Figure 4 summary; redrawn figure saved as figure4_regenerated.pdf')
    return ok


def check_prism(extra):
    return subprocess.run([sys.executable, str(ROOT / 'tools/rerun_prism.py'), *extra]).returncode == 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('hashes', 'rq5', 'fig4', 'prism', 'all'):
        print(__doc__)
        sys.exit(2)
    what, extra = sys.argv[1], sys.argv[2:]
    steps = {'hashes': check_hashes, 'rq5': check_rq5, 'fig4': check_fig4,
             'prism': lambda: check_prism(extra)}
    names = ['hashes', 'rq5', 'fig4', 'prism'] if what == 'all' else [what]
    results = [steps[n]() for n in names]
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
