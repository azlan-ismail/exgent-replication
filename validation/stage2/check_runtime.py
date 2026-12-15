from pathlib import Path
import json,csv,math,itertools,collections,re
S=Path(__file__).resolve().parent
rows=list(csv.DictReader((S/'results/application_trace.csv').open()));cases=collections.defaultdict(list)
for r in rows:cases[r['case']].append(r)
snaps=collections.defaultdict(list)
for line in (S/'results/application_wire.log').read_text().splitlines():
 if line.startswith('SNAPSHOT,'):
  _,case,t,id,state,assigned,x,y=line.split(',');snaps[case,t].append((int(id),state,int(assigned),float(x),float(y)))
checks=[];failed=[]
def check(name,ok,details=None):
 checks.append({'check':name,'passed':bool(ok),'details':details})
 if not ok:failed.append(name)
for name,rs in cases.items():
 n=int(re.match(r'n(\d+)',name)[1])
 for r in rs:
  if r['actor']=='station':
   snap=snaps[name,r['period']];eligible=[(i,100-math.floor(math.hypot(x-1000,y)/10000+.5)) for i,state,a,x,y in snap if state=='IdleMirror' or state=='ProtectingMirror' and a==2]
   scores=dict(eligible);choices=[()] + [ss for k in [2,3] for ss in itertools.combinations(scores,k)]
   optimum=max(sum(scores[i] for i in ss) for ss in choices);sel=tuple(map(int,r['selected'].split(';'))) if r['selected'] else ()
   check(name+':selection:'+r['period'],sel in choices and sum(scores.get(i,-10000) for i in sel)==optimum)
 first=[r for r in rs if r['period']=='1' and r['actor'].isdigit()]
 active=sum(r['mirror']=='ProtectingMirror' for r in first)
 if '_mask' in name:
  mask=int(name.split('_mask')[1]);k=min(n,3) if n>=2 else 0;check(name+':delivery',active==sum(bool(mask&(1<<i)) for i in range(k)))
 elif 'droptrue' in name or 'delay1' in name:check(name+':no_early_activity',active==0)
 elif 'emptytrue' in name:check(name+':empty_tank',all(r['mirror']=='RefillingMirror' and r['assigned_fire']=='-1' and r['action']=='rest' for r in first))
 else:check(name+':immediate_activity',active==(min(n,3) if n>=2 else 0))
rs=cases['n4_delay1_dropfalse_emptyfalse'];last=[r for r in rs if r['period']=='3'];check('persistent_activity_distinct_from_selected',len(next(r for r in last if r['actor']=='station')['selected'].split(';'))==3 and sum(r['mirror']=='ProtectingMirror' for r in last if r['actor'].isdigit())==4)
# Reweight exhaustive message-delivery masks to compare actual-callback outcomes to binomial oracle.
distributions=[]
for n in range(1,5):
 k=min(n,3) if n>=2 else 0
 for p in [.25,.5,1.]:
  pmf=collections.defaultdict(float)
  for mask in range(1<<n):
   rs=cases[f'n{n}_delay0_dropfalse_emptyfalse_mask{mask}'];active=sum(r['mirror']=='ProtectingMirror' for r in rs if r['period']=='1' and r['actor'].isdigit());ones=mask.bit_count();pmf[active]+=p**ones*(1-p)**(n-ones)
  expected={j:math.comb(k,j)*p**j*(1-p)**(k-j) for j in range(k+1)}
  err=max(abs(pmf.get(j,0)-expected.get(j,0)) for j in set(pmf)|set(expected));check(f'binomial_n{n}_p{p}',err<1e-14);distributions.append({'N':n,'p':p,'actual_callback_pmf':dict(pmf),'oracle':expected,'max_difference':err})
summary={'application_cases':len(cases),'periods':len(cases)*3,'assertions':len(checks),'failures':failed,'wire_roundtrips':sum(l.startswith('WIRE,') for l in (S/'results/application_wire.log').read_text().splitlines()),'checks':checks,'delivery_distributions':distributions}
(S/'results/runtime_summary.json').write_text(json.dumps(summary,indent=2));print({k:v for k,v in summary.items() if k not in ['checks','delivery_distributions']});assert not failed
