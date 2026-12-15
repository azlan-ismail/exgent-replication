"""Full-horizon controlled reference using actual TCOF solver lookup tables.
Environment dynamics are independently implemented from the declared finite
contract, not executed RCRS physics. No generated PRISM expressions are parsed.
"""
from pathlib import Path
import numpy as np,json,csv,math,time,hashlib,collections
S=Path(__file__).resolve().parent;D=S/'reference';N=262144;H=30
ALPHA=.01;M=24;EPS=math.sqrt(math.log(2*M/ALPHA)/(2*N));TOL=.01
protocol={'status':'fixed before reference sampling','replicates_per_variant':N,'horizon_periods':H,'seed_rule':'2026110400 + binary variant index','primary_and_secondary_outcomes':['fire_out_30','burned_down_30','team_formed_2'],
 'simultaneous_error_bound':'Hoeffding, union bound over 24 probabilities, family error 0.01','half_width':EPS,
 'declared_absolute_tolerance':TOL,'tolerance_interpretation':'engineering validation threshold of one percentage point for this bounded reference; not a deployment accuracy requirement',
 'acceptance':'absolute estimate-target discrepancy + simultaneous half-width <= tolerance for each outcome',
 'reference':'actual TCOF selection and component-state truth tables, separately coded finite environment',
 'limitation':'validates the declared controlled abstraction; does not validate full RCRS physical behaviour or independent application transfer'}
pf=D/'sampling_protocol.json'
if pf.exists():raise RuntimeError('Preserve existing reference run; do not overwrite protocol')
pf.write_text(json.dumps(protocol,indent=2)+'\n')
look=[]
for p in [0,1]:
 a=np.zeros(20736,dtype=np.uint8);count=0
 for r in csv.DictReader((D/f'selections_P{p}.csv').open()):
  a[int(r['id'])]=sum(1<<int(i) for i in r['selected'].split(';') if i);count+=1
 assert count==20736;look.append(a)
state_table=np.zeros(8,dtype=np.int8)
for r in csv.DictReader((D/'state_truth.csv').open()):
 i=4*(r['empty']=='true')+2*(r['refuge']=='true')+(r['mirror']=='true');state_table[i]={'Protecting':0,'Refilling':1,'Idle':2}[r['writeback']]
targets={r['variant']:r['values'] for r in json.loads((S/'factorial/results.json').read_text())}
targets['110']=json.loads((S/'factorial/110/retry_1.json').read_text())['values']
sp=json.loads((S/'factorial/111/spec.json').read_text());mp=sp['map'];names=sp['components']['FireBrigade']['knowledge']['loc']['values'];blocked={(x,y) for a,b,c,d in mp['blocked'] for x in range(a,c+1) for y in range(b,d+1)}
dist=np.zeros((4,4),dtype=int)
for i,n in enumerate(names):
 origin=tuple(mp['places'][n]);seen={origin:0};q=collections.deque([origin])
 while q:
  x,y=q.popleft()
  for v in [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]:
   if 0<=v[0]<mp['width'] and 0<=v[1]<mp['height'] and v not in blocked and v not in seen:seen[v]=seen[(x,y)]+1;q.append(v)
 for j,b in enumerate(names):dist[i,j]=seen[tuple(mp['places'][b])]
steps=np.ceil(dist/16).astype(int);common=math.ceil(float(np.median(steps[steps>0])))
rows=[]
for variant in range(8):
 key=f'{variant:03b}';t,d,p=map(int,key);rng=np.random.default_rng(2026110400+variant);start=time.monotonic()
 state=np.full((N,4),2,dtype=np.int8);loc=np.tile([0,2,3,1],(N,1)).astype(np.int8);water=np.ones((N,4),dtype=np.int8);prog=np.zeros((N,4),dtype=np.int8);assigned=np.zeros((N,4),dtype=bool)
 fire=np.ones(N,dtype=np.int8);formed=np.zeros(N,dtype=bool);violations=0
 for period in range(H):
  live=(fire>0)&(fire<3);live4=live[:,None]
  indices=(loc@np.array([64,16,4,1]))*81+(state@np.array([27,9,3,1]))
  selected=(look[p][indices,None] & (1<<np.arange(4)))!=0
  delivered=selected&(state!=0)&(rng.random((N,4))<(0.5 if d else 1))&live4
  state[delivered]=0;assigned[delivered]=True
  if period<2:formed|=(state==0).sum(axis=1)>=2
  # Source state solver truth table, followed by source-style syncFields.
  si=(water==0).astype(int)*4+((loc==2)&(water<1)).astype(int)*2+(state==0)
  state=np.where(live4,state_table[si],state).astype(np.int8);assigned[(state!=0)&live4]=False
  violations+=int(np.count_nonzero((state==0)&~assigned))
  if period<2:formed|=(state==0).sum(axis=1)>=2
  # Synchronous phase: all environment effects read the pre-phase state.
  ext=(state==0)&(loc==1)&(water>0);count=ext.sum(axis=1)
  mu=(4.5-4*count)*2/100;fl=np.floor(mu).astype(np.int8)
  nextfire=np.clip(fire+fl+(rng.random(N)<mu-fl),0,3)
  water_mu=np.where(ext,-1/16,0)+np.where((loc==2)&(water<1),4/16,0)
  wf=np.floor(water_mu).astype(np.int8);nextwater=np.clip(water+wf+(rng.random((N,4))<water_mu-wf),0,1)
  dest=np.where(state==1,2,1);moving=((state==1)&(loc!=2))|((state==0)&(loc!=1))
  need=steps[loc,dest] if t else np.full((N,4),common)
  success=(rng.random((N,4))<.8)&moving&live4
  advance=success&(prog<need-1);arrive=success&(prog==need-1)
  prog[advance]+=1;loc[arrive]=dest[arrive];prog[arrive]=0
  prog[(~moving)&(prog>0)]=0
  water=np.where(live4,nextwater,water).astype(np.int8);fire=np.where(live,nextfire,fire).astype(np.int8)
  if period<2:formed|=(state==0).sum(axis=1)>=2
 counts=[int((fire==0).sum()),int((fire==3).sum()),int(formed.sum())];est=[v/N for v in counts];diff=[abs(a-b) for a,b in zip(est,targets[key])]
 row={'variant':key,'counts':counts,'estimates':est,'target':targets[key],'absolute_differences':diff,'simultaneous_half_width':EPS,'upper_discrepancy_bounds':[x+EPS for x in diff],'pass':all(x+EPS<=TOL for x in diff),'assignment_invariant_violations':violations,'wall_seconds':time.monotonic()-start}
 rows.append(row);(D/'full_horizon_results.json').write_text(json.dumps(rows,indent=2)+'\n');print(row,flush=True)
assert all(r['pass'] and r['assignment_invariant_violations']==0 for r in rows)
