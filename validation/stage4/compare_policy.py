from pathlib import Path
import json,csv,collections,math,numpy as np
S=Path(__file__).resolve().parent;bycase=collections.defaultdict(list)
for r in csv.DictReader((S/'closed_loop_inputs.csv').open()):bycase[r['case']].append(r)
actual=collections.defaultdict(list)
for r in csv.DictReader((S/'results/closed_loop_trace.csv').open()):actual[r['case']].append(r)
out=[];firsts=[]
for case,inputs in bycase.items():
 temp=np.full(3,16.);occ=np.ones(3,bool);mode=np.full(3,2);energy=discomfort=0.;budget=comfort=False;first=None
 for r,a in zip(inputs,actual[case]):
  t=int(r['period']);eligible=[i for i in range(3) if occ[i] and temp[i]<21];utility=np.floor(100-4*temp+.5);chosen=sorted(sorted(eligible,key=lambda i:(-utility[i],mode[i]!=0,i))[:2])
  actual_chosen=list(map(int,a['selected'].split(';'))) if a['selected'] else []
  if first is None and chosen!=actual_chosen:
   # Up to this first difference, both implementations saw identical physical states.
   assert abs(sum(utility[i] for i in chosen)-sum(utility[i] for i in actual_chosen))<1e-12
   first={'case':case,'period':t,'cause':'equal-objective membership choice','canonical':chosen,'runtime':actual_chosen}
  mode[chosen]=0;mode=np.where(~occ&(temp<18),1,np.where((mode==0)&(temp<21),0,2));power=np.array([1,.5,0])[mode]
  budget|=sum(mode==0)>2;energy+=power.sum();discomfort+=sum(occ&(temp<18))
  temp=temp-.08*(temp-5)+2.5*power+np.array(list(map(float,r['gaussian_innovations'].split(';'))));u=np.array(list(map(float,r['occupancy_uniforms'].split(';'))));occ=np.where(occ,u>=.08,u<.25)
  if first is None:assert np.max(abs(temp-np.array(list(map(float,a['temperature_after'].split(';'))))))<1e-10
  if t<=8:comfort|=all(temp>=21)
 if first:firsts.append(first)
 out.append({'run':case,'SH1':bool(budget),'SH2':float(energy),'SH3':float(discomfort),'SH4':bool(comfort)})
rt={r['run']:r for r in json.loads((S/'results/runtime_outcomes.json').read_text())};summary={'runs':len(out),'identical_full_paths':len(out)-len(firsts),'first_divergences':firsts,'paired_outcome_differences':{}}
for p in ['SH1','SH2','SH3','SH4']:
 d=np.array([float(rt[r['run']][p])-float(r[p]) for r in out]);mean=float(d.mean());se=float(d.std(ddof=1)/np.sqrt(len(d)));summary['paired_outcome_differences'][p]={'runtime_minus_canonical':mean,'ci95':[mean-1.96*se,mean+1.96*se],'canonical_estimate':float(np.mean([r[p] for r in out]))}
(S/'results/policy_comparison.json').write_text(json.dumps(summary,indent=2));print({k:v for k,v in summary.items() if k!='first_divergences'})

assert not firsts, 'Policy-controlled paths must agree'
