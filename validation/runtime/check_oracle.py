"""Independent exhaustive subset oracle for the live TCOF solver probe."""
from pathlib import Path
import csv,itertools,json
p=Path(__file__).parent
inputs={r['id']:r for r in csv.DictReader((p/'inputs.csv').open())}
results=[]
for r in csv.DictReader((p/'observed.csv').open()):
 if r['id'] not in inputs:continue
 c=inputs[r['id']]; scores=list(map(int,c['scores'].split(';')));flags=list(map(int,c['eligible'].split(';')))
 eligible=[i for i,f in enumerate(flags) if f];chosen=tuple(map(int,r['selected'].split(';'))) if r['selected'] else ()
 feasible=[()]+[v for k in (2,3) for v in itertools.combinations(eligible,k)]
 best=max(sum(scores[i] for i in v) for v in feasible)
 ok=chosen in feasible and sum(scores[i] for i in chosen)==best
 top=tuple(sorted(sorted(eligible,key=lambda i:(-scores[i],i))[:3])) if len(eligible)>=2 else ()
 top_ok=sum(scores[i] for i in top)==best
 results.append({'id':r['id'],'runtime_optimal':ok,'top_M_optimal':top_ok,'runtime_selected':chosen,'top_M_selected':top,'optimum':best})
summary={'runtime_cases':len(results),'runtime_oracle_pass':sum(r['runtime_optimal'] for r in results),'top_M_nonoptimal_cases':sum(not r['top_M_optimal'] for r in results),'failures':[r for r in results if not r['runtime_optimal']],'top_M_counterexamples':[r for r in results if not r['top_M_optimal']][:10], 'scope':'TCOF core, optional single ensemble, additive utility; not full ProtectScenario execution'}
(p/'oracle_summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
assert not summary['failures']
