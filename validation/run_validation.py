"""Unified validation entrypoint: verify saved evidence or reproduce a selected stage."""
from pathlib import Path
import argparse,json,hashlib,subprocess,sys
V=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--rerun',choices=['1','2','3','4','all'],help='Rerun in place; use a fresh checkout to retain existing experimental evidence.')
p.add_argument('--bootstrap',action='store_true',help='Download/verify pinned tool dependencies and build runtime.')
a=p.parse_args()
if a.bootstrap:
    for s in [V/'bootstrap.py',V/'stage2/bootstrap_runtime.py']:subprocess.run([sys.executable,str(s)],check=True)
if a.rerun:
    stages=['1','2','3','4'] if a.rerun=='all' else [a.rerun]
    for stage in stages:
        s=V/'run_stage1.py' if stage=='1' else V/f'stage{stage}/run_stage{stage}.py'
        subprocess.run([sys.executable,str(s)],check=True)
else:
    count=0
    for stage in ['stage2','stage3','stage4']:
        manifest=json.loads((V/stage/'manifest.json').read_text())
        for name,digest in manifest.items():
            assert hashlib.sha256((V/stage/name).read_bytes()).hexdigest()==digest,(stage,name)
            count+=1
    original=json.loads((V/'package_manifest.json').read_text())
    # scenarios/ holds TCOF example files that are not redistributed; they are
    # recreated by tools/fetch_third_party.py and checked here once present.
    missing=[]
    for name,digest in original.items():
        if name.startswith(('exgent-v2/','scenarios/')):
            if not (V.parent/name).exists() and name.startswith('scenarios/'):missing.append(name);continue
            assert hashlib.sha256((V.parent/name).read_bytes()).hexdigest()==digest,name
            count+=1
    if missing:print('Not checked (run tools/fetch_third_party.py first):',', '.join(missing))
    print('Verified',count,'saved evidence/source files. Read stage4/summary.json for scientific scope.')
