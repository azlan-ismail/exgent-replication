from pathlib import Path
import sys,json,datetime,os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'validation/corrected/exgent-v2/experiments'))
import run_all as h
OUT=ROOT/'validation/results/corrected';OUT.mkdir(exist_ok=True,parents=True)
h.RAW=str(OUT/'raw');h.RES=str(OUT);Path(h.RAW).mkdir(exist_ok=True)
manifest={'purpose':'Post-fix exploratory validation; StateOr cardinality fix','runs':3000,'seed':20261102,'started':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
# Smaller cases first; preserve full baseline separately. Fire N=3 model unchanged
# in observables is not assumed; it is deferred until byte comparison below.
rows=[]
for case,n,sets in [('home',2,h.DTMC_HOME),('home',3,h.DTMC_HOME),('fire',2,h.DTMC_FIRE)]:
 envset={k:v for k,v in sets.items() if k in h.env_params(case)}
 s=h.sim(case,n,envset,3000)
 out=OUT/'raw'/f'{case}_N{n}'
 rep=h.exgent(case,'aware','product',{**sets,'N':n},str(out),target='dtmc')
 pr=h.prism(str(out),600,engine='-explicit')
 assert pr['status']=='ok',pr
 for pid,val in zip(h.prop_ids(case),pr['results']):
  g=s['results'][pid];rows.append({'case':case,'N':n,'property':pid,'model':val,'sim':g['estimate'],'sim_lo':g['ci_low'],'sim_hi':g['ci_high'],'states':pr['states'],'abs_err':abs(val-g['estimate'])})
 print(case,n,pr['results'],flush=True)
h.write_csv('corrected.csv',rows)
manifest['finished']=datetime.datetime.now(datetime.timezone.utc).isoformat();(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))

print("Corrected product/counting checks",flush=True)
h.encodings_agree()
