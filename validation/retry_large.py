from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'exgent-v2/experiments'))
import run_all as h
out=ROOT/'validation/results/reproduction/raw/dtmc_fire_free-flow_N3_aware'
log=out/'prism.log'
# The original explicit run's log is preserved if it is already present.
if log.exists():(out/'prism-explicit.log').write_bytes(log.read_bytes())
r=h.prism(str(out),600,engine='-sparse')
(out/'prism-sparse.log').write_bytes(log.read_bytes())
(ROOT/'validation/results/reproduction/sparse_retry.json').write_text(json.dumps(r,indent=2));print(r)
