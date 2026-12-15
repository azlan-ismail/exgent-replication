from pathlib import Path
import json,csv,math,itertools,collections,numpy as np
S=Path(__file__).resolve().parent
read=lambda p:list(csv.DictReader((S/p).open()))
parse=lambda s,t=float:list(map(t,s.split(';'))) if s else []
checks=collections.Counter();fail=[];tie_differences=[];nonunique=0
for mode in ['controlled','closed_loop','grid']:
 rows=read('results/'+mode+'_trace.csv');inputs=read(mode+'_inputs.csv');assert len(rows)==len(inputs)
 history={};last='';expected_temp=np.array([16.]*3);expected_occ=[True]*3
 for r,inp in zip(rows,inputs):
  case=r['case'];n=len(parse(r['mirror_before']));t=int(r['period']);win=int(r['window']);temps=parse(r['temperature_before']);occ=parse(r['occupied_estimate'],int);before=parse(r['mirror_before'],int);chosen=tuple(parse(r['selected'],int));after=parse(r['mirror_after'],int);power=parse(r['power']);actual_temp=parse(r['temperature_after'])
  if case!=last:history={i:[] for i in range(n)};expected_temp=np.full(n,16.);expected_occ=[True]*n;last=case
  sensor=parse(inp['occupancy'],int) if mode=='controlled' else expected_occ
  for i in range(n):history[i].append(sensor[i]);history[i]=history[i][-win:]
  expect_occ=[int(sum(history[i])/len(history[i])>.5) for i in range(n)]
  if occ!=expect_occ:fail.append([case,t,'sensing'])
  checks['sensing']+=1
  eligible=[i for i in range(n) if occ[i] and temps[i]<21];scores={i:math.floor(100-4*temps[i]+.5) for i in eligible}
  sets=[()]+[ss for k in [1,2] for ss in itertools.combinations(eligible,k)];best=max(sum(scores[i] for i in ss) for ss in sets);optimal=[ss for ss in sets if sum(scores[i] for i in ss)==best]
  if chosen not in optimal:fail.append([case,t,'selection',chosen,optimal])
  checks['selection_optimum']+=1;nonunique+=len(optimal)>1
  canonical=tuple(sorted(sorted(eligible,key=lambda i:(-scores[i],before[i]!=0,i))[:2]))
  if chosen!=canonical:tie_differences.append({'case':case,'period':t,'actual':chosen,'canonical':canonical,'optimum_nonunique':len(optimal)>1})
  assigned=[0 if i in chosen else before[i] for i in range(n)]
  expected=[1 if not occ[i] and temps[i]<18 else (0 if assigned[i]==0 and temps[i]<21 else 2) for i in range(n)]
  if after!=expected:fail.append([case,t,'resolution',after,expected])
  if power!=[[1,.5,0][m] for m in expected]:fail.append([case,t,'power'])
  checks['resolution_writeback']+=1;checks['actuation']+=1
  if mode!='controlled':
   if max(abs(np.array(temps)-expected_temp))>1e-10:fail.append([case,t,'temperature_sensing'])
   noise=np.array(parse(inp['gaussian_innovations']));u=parse(inp['occupancy_uniforms']);expected_temp=np.array(temps)-.08*(np.array(temps)-5)+2.5*np.array(power)+noise
   if mode=='grid':expected_temp=6+np.floor((np.clip(expected_temp,6,36)-6)+.5)
   expected_occ=[u[i]>=.08 if expected_occ[i] else u[i]<.25 for i in range(n)]
   if max(abs(expected_temp-np.array(actual_temp)))>1e-10:fail.append([case,t,'environment'])
   checks['closed_loop_environment']+=1
summary={'controlled_periods':416,'closed_loop_runs':200,'closed_loop_periods':4800,'followup_grid_periods':4800,'checks':dict(checks),'failures':fail,'nonunique_optima':nonunique,'membership_identity_differences_from_stable_policy':len(tie_differences),'interpretation':'Explicit source policy refinement must have zero identity differences; this does not change the original nondeterministic optimal relation.'}
(S/'results/runtime_checks.json').write_text(json.dumps(summary,indent=2));(S/'results/tie_policy_differences.json').write_text(json.dumps(tie_differences,indent=2));print(summary);assert not fail;assert not tie_differences, 'Explicit policy must preserve selected identities'
# Requirement observations from actual executable variant.
byrun=collections.defaultdict(list)
for r in read('results/closed_loop_trace.csv'):byrun[r['case']].append(r)
out=[]
for case,rs in byrun.items():
 out.append({'run':case,'SH1':any(parse(r['mirror_after'],int).count(0)>2 for r in rs),'SH2':sum(sum(parse(r['power'])) for r in rs),'SH3':sum(sum(o and t<18 for o,t in zip(parse(r['occupied_estimate'],int),parse(r['temperature_before']))) for r in rs),'SH4':any(int(r['period'])<=8 and all(t>=21 for t in parse(r['temperature_after'])) for r in rs)})
(S/'results/runtime_outcomes.json').write_text(json.dumps(out,indent=2));est={p:float(np.mean([r[p] for r in out])) for p in ['SH1','SH2','SH3','SH4']};(S/'results/runtime_estimates.json').write_text(json.dumps({'runs':len(out),'estimates':est,'purpose':'Small actual-runtime execution cohort; not precision-matched to 20000-run approximation study'},indent=2))
