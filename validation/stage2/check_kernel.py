"""Compare EVERY reachable target one-step distribution with independent period semantics."""
from pathlib import Path
import json,subprocess,ast,itertools,math,collections
import argparse
ap=argparse.ArgumentParser();ap.add_argument('--N',type=int,default=3);ap.add_argument('--DT',type=float,default=1.5);ap.add_argument('--model');ap.add_argument('--tag',default='kernel');args=ap.parse_args();N=args.N;DT=args.DT;LT=round(15/DT)
S=Path(__file__).resolve().parent;V=S.parent;P=json.loads((V/'toolchain.json').read_text())['prism'];out=S/'results'/args.tag;out.mkdir(exist_ok=True)
model=Path(args.model).resolve() if args.model else V/'results/corrected/raw/home_N3/model.sm'
r=subprocess.run([P,str(model),'-explicit','-exportstates',str(out/'states.sta'),'-exporttrans',str(out/'transitions.tra')],text=True,capture_output=True,timeout=180);(out/'export.log').write_text(r.stdout+r.stderr);r.check_returncode()
lines=(out/'states.sta').read_text().splitlines();names=lines[0].strip('()').split(',');states={}
for l in lines[1:]:
 i,v=l.split(':');states[int(i)]=ast.literal_eval(v.replace('true','True').replace('false','False'))
lookup={v:k for k,v in states.items()};actual=collections.defaultdict(dict)
for line in (out/'transitions.tra').read_text().splitlines()[1:]:
 a,b,p,*_=line.split();actual[int(a)][int(b)]=actual[int(a)].get(int(b),0)+float(p)
idx={s:i for i,s in enumerate(names)};errors=[];maxerr=0.;phase_counts=collections.Counter()
for k,st in states.items():
 ph=st[idx['ph']];phase_counts[ph]+=1;temp=[st[idx[f'temp_{i}']] for i in range(1,N+1)];occ=[st[idx[f'occ_{i}']] for i in range(1,N+1)];mode=[st[idx[f'heaterState_{i}']] for i in range(1,N+1)]
 comfy=[12+DT*x>=21 for x in temp];cold=[12+DT*(x+1)<=18 for x in temp];base=list(st);base[idx['ph']]=(ph+1)%3
 if ph==0:
  elig=[i for i in range(N) if occ[i] and not comfy[i]];chosen=sorted(elig,key=lambda i:(temp[i],mode[i]!=0,i))[:2]
  for i in chosen:base[idx[f'heaterState_{i+1}']]=0
  expected={lookup[tuple(base)]:1.}
 elif ph==1:
  for i in range(N):base[idx[f'heaterState_{i+1}']]=1 if not occ[i] and cold[i] else (0 if mode[i]==0 and not comfy[i] else 2)
  expected={lookup[tuple(base)]:1.}
 else:
  distributions=[]
  for i in range(N):
   power=[1,.5,0][mode[i]];mu=(2.5*power-.08*(12+DT*(temp[i]+.5)-5))/DT;fl=math.floor(mu);f=mu-fl
   ts=[(max(0,min(LT,temp[i]+fl)),1-f),(max(0,min(LT,temp[i]+fl+1)),f)]
   os=[(True,.92 if occ[i] else .25),(False,.08 if occ[i] else .75)]
   distributions.append([(t,o,pt*po) for t,pt in ts for o,po in os if pt*po>1e-16])
  expected=collections.defaultdict(float)
  for choices in itertools.product(*distributions):
   v=base.copy();prob=1.
   for i,(t,o,p) in enumerate(choices):v[idx[f'temp_{i+1}']]=t;v[idx[f'occ_{i+1}']]=o;prob*=p
   expected[lookup[tuple(v)]]+=prob
 err=max(abs(expected.get(j,0)-actual[k].get(j,0)) for j in set(expected)|set(actual[k]));maxerr=max(maxerr,err)
 if err>1e-12:errors.append({'state':k,'phase':ph,'max_difference':err})
summary={'states_checked':len(states),'transitions':sum(map(len,actual.values())),'phase_counts':dict(phase_counts),'max_absolute_difference':maxerr,'mismatches':errors[:20],'mismatch_count':len(errors)}
(out/'summary.json').write_text(json.dumps(summary,indent=2));print(summary);assert not errors
