"""Reproduce original encodings/DTMC experiments without overwriting published CSVs."""
import sys, os, json, hashlib, platform, datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'exgent-v2/experiments'))
import run_all as h
OUT=ROOT/'validation/results/reproduction'
OUT.mkdir(parents=True,exist_ok=True)
h.RAW=str(OUT/'raw');h.RES=str(OUT)
Path(h.RAW).mkdir(exist_ok=True)
manifest={'upstream_commit':'46e10b88c1ec7167be101cf0d39ee0fd37875950','purpose':'Reproduction, not independent runtime validation','runs':3000,'seed':20261102,'prism':h.PRISM,'python':sys.version,'platform':platform.platform(),'started':datetime.datetime.now(datetime.timezone.utc).isoformat(),'parts':['encodings','dtmc'],'hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for folder in ['exgent-v2/src','exgent-v2/specs','exgent-v2/sim','scenarios'] for p in (ROOT/folder).rglob('*') if p.is_file()}}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
for name,fn in [('encodings',h.encodings_agree),('dtmc',lambda:h.dtmc(3000))]:
 print('START',name,flush=True);fn();print('DONE',name,flush=True)
manifest['finished']=datetime.datetime.now(datetime.timezone.utc).isoformat()
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
