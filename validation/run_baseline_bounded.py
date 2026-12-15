"""Default baseline reproduction: 600s/model, sparse DTMCs; keep old tables intact."""
from pathlib import Path
import sys,subprocess,json,datetime,hashlib
ROOT=Path(__file__).resolve().parents[1];V=ROOT/'validation';sys.path.insert(0,str(ROOT/'exgent-v2/experiments'))
import run_all as h
OUT=V/'results/reproduction';OUT.mkdir(exist_ok=True,parents=True);h.RAW=str(OUT/'raw');h.RES=str(OUT);Path(h.RAW).mkdir(exist_ok=True)
h.encodings_agree()
h.exgent('fire','aware','product',{**h.DTMC_FIRE,'N':3},str(OUT/'raw/dtmc_fire_free-flow_N3_aware'),target='dtmc')
for script in ['finish_reproduction.py','retry_large.py']:
 subprocess.run([sys.executable,str(V/script)],check=True)

retry=OUT/'sparse_retry.json'
if retry.exists() and len(json.loads(retry.read_text()).get('results',[]))==2:
 subprocess.run([sys.executable,str(V/'retry_remaining.py')],check=True)
