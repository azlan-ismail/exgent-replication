"""Check generated DTMC first-step delivery distribution against a binomial oracle.
This isolates R7 on the actual fire source with movement/environment frozen.
It is not evidence for the original scenario's full runtime schedule.
"""
from pathlib import Path
import sys,os,json,math
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'exgent-v2/experiments'))
import run_all as h
OUT=ROOT/'validation/results/selection_micro';OUT.mkdir(parents=True,exist_ok=True)
rows=[]
for n in [1,2,3,4,6]:
 for p in [0.25,0.5,1.0]:
  out=OUT/f'N{n}_p{p}'
  rep=h.exgent('fire','aware','product',{'N':n,'G':0,'E':0,'TRAFFIC':0,'PMSG':p},str(out),target='dtmc')
  expr=' + '.join(f'(brigadeState_{i}=ProtectingMirror ? 1 : 0)' for i in range(1,n+1))
  (out/'model.props').write_text('\n'.join(f'P=? [ X (({expr})={k}) ]' for k in range(n+1)))
  result=h.prism(str(out),60,engine='-explicit')
  assert result['status']=='ok',result
  assert len(result['results'])==n+1,result
  m=min(n,3) if n>=2 else 0
  expected=[math.comb(m,k)*p**k*(1-p)**(m-k) if k<=m else 0 for k in range(n+1)]
  err=max(abs(a-b) for a,b in zip(expected,result['results']))
  row={'N':n,'p':p,'expected':expected,'observed':result['results'],'max_abs_error':err,'pass':err<1e-12,'states':result['states']};rows.append(row)
  print(n,p,'error',err,flush=True)
(OUT/'summary.json').write_text(json.dumps({'configurations':len(rows),'all_pass':all(r['pass'] for r in rows),'results':rows},indent=2))
assert all(r['pass'] for r in rows)
