"""Resume remaining configurations with a 600-second per-model budget.
Large free-flow N=3 is independently retried with sparse engine by retry_large.py.
Each result and status is written incrementally, including failed configurations.
"""
from pathlib import Path
import sys,json,datetime
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'exgent-v2/experiments'))
import run_all as h
OUT=ROOT/'validation/results/reproduction';h.RAW=str(OUT/'raw');h.RES=str(OUT)
rows=[];statuses=[]
configs=[('fire','free-flow',2,h.DTMC_FIRE),('fire','free-flow',3,h.DTMC_FIRE),('fire','congested',2,{**h.CONGESTED,**h.DTMC_FIRE}),('fire','congested',3,{**h.CONGESTED,**h.DTMC_FIRE}),('home','default',2,h.DTMC_HOME),('home','default',3,h.DTMC_HOME)]
for case,regime,n,sets in configs:
 s=h.sim(case,n,{k:v for k,v in sets.items() if k in h.env_params(case)},3000)
 for mode in ['aware','agnostic']:
  rid=f'dtmc_{case}_{regime}_N{n}_{mode}';out=OUT/'raw'/rid
  if case=='fire' and regime=='free-flow' and n==3 and mode=='aware':
   statuses.append({'id':rid,'status':'explicit interrupted; separate sparse_retry.json records retry'});continue
  if not (out/'model.sm').exists():h.exgent(case,mode,'product',{**sets,'N':n},str(out),target='dtmc')
  result=h.prism(str(out),600,engine='-sparse')
  statuses.append({'id':rid,'engine':'sparse',**result});(OUT/'statuses.json').write_text(json.dumps(statuses,indent=2))
  for pid,val in zip(h.prop_ids(case),result['results']):
   g=s['results'][pid];rows.append({'case':case,'regime':regime,'N':n,'mode':mode,'property':pid,'model':val,'sim':g['estimate'],'sim_lo':g['ci_low'],'sim_hi':g['ci_high'],'states':result['states']})
  h.write_csv('resumed_dtmc.csv',rows);print(rid,result['status'],result['results'],flush=True)
(OUT/'resume_complete.json').write_text(json.dumps({'completed':datetime.datetime.now(datetime.timezone.utc).isoformat(),'configurations':len(statuses),'successful':sum(r.get('status')=='ok' for r in statuses)},indent=2))
