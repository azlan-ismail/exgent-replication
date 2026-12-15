from pathlib import Path
import sys,json,os,hashlib,subprocess,re,time
S=Path(__file__).resolve().parent;V=S.parent;ROOT=V.parent
sys.path.insert(0,str(V/'corrected/exgent-v2/experiments'));import run_all as h
from home_diagnosis import simulate
h.PRISM=json.loads((V/'toolchain.json').read_text())['prism']
configs=[(1,1.5),(4,1.5),(3,3.),(2,.75),(3,.75)]
freeze={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [S/'home_diagnosis.py',V/'corrected/exgent-v2/src/exgent2/Transform.java',S/'run_heldout.py']}
(S/'results/heldout_freeze.json').write_text(json.dumps({'files':freeze,'configs':configs,'seed':20261105,'runs':20000,'timeout_s':180,'scope':'Held-out configurations, not independent application subjects'},indent=2))
rows=[]
for n,dt in configs:
 out=S/'results/heldout'/f'N{n}_DT{dt}';out.mkdir(parents=True,exist_ok=True)
 sets={**h.DTMC_HOME,'N':n,'DT':dt,'LT':round(15/dt),'TMIN':12}
 start=time.monotonic();rep=h.exgent('home','aware','product',sets,str(out),target='dtmc');transform_s=time.monotonic()-start
 props=out/'model.props';props.write_text('P=? [ F<=72 (ph=2 & "over_budget") ]\nR{"energy"}=? [ C<=72 ]\nR{"discomfort"}=? [ C<=72 ]\nP=? [ F<=24 (ph=0 & "all_comfortable") ]\n')
 pr=h.prism(str(out),180,engine='-sparse')
 mc=simulate(n,20000,20261105,dt=dt,stable_id=True)
 row={'N':n,'DT':dt,'transform_s':transform_s,'prism':pr,'monte_carlo':mc};rows.append(row)
 (S/'results/heldout.json').write_text(json.dumps(rows,indent=2));print(n,dt,pr['status'],pr['states'],pr['results'],flush=True)
