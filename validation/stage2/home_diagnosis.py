from pathlib import Path
import numpy as np,json,sys,math
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).parent/'results';OUT.mkdir(exist_ok=True)
# Independent vectorised period-level implementation; no generated expressions imported.
def simulate(n,runs,seed,discrete=True,dt=1.5,sigma=.4,independent_ties=False,stable_id=False):
 rng=np.random.default_rng(seed);lo=12.;hi=27.;lt=round((hi-lo)/dt)
 temp=np.full((runs,n),math.floor((16-lo)/dt) if discrete else 16.,dtype=float)
 occ=np.ones((runs,n),bool);mode=np.full((runs,n),2);energy=np.zeros(runs);discomfort=np.zeros(runs);budget=np.zeros(runs,bool);comfort=np.zeros(runs,bool)
 for t in range(24):
  cold=(lo+dt*(temp+1)<=18) if discrete else temp<18
  comfy=(lo+dt*temp>=21) if discrete else temp>=21
  eligible=occ&~comfy
  if independent_ties:
   # Deliberately invalid negative control: independent fractional selection; NOT ExGenT. Each idle member receives a fractional share
   # of remaining slots at its priority. Existing active effects persist.
   chosen=np.zeros((runs,n),bool)
   for i in range(n):
    higher=(eligible & ((temp<temp[:,i,None])|((temp==temp[:,i,None])&(mode==0)))).sum(axis=1)
    tied=(eligible&(temp==temp[:,i,None])&(mode!=0)).sum(axis=1)
    prob=np.clip((2-higher)/np.maximum(1,tied),0,1)
    chosen[:,i]=eligible[:,i] & ((mode[:,i]==0)|(rng.random(runs)<prob))
  else:
   # Exact size-bounded subset: random key only breaks equal priority/current-mode ties.
   key=temp*10+(mode!=0)+(np.arange(n)[None,:]/(n+1)*.5 if stable_id else rng.random((runs,n))*.5)
   key=np.where(eligible,key,np.inf)
   order=np.argsort(key,axis=1);chosen=np.zeros((runs,n),bool)
   for j in range(min(2,n)):
    ids=order[:,j];chosen[np.arange(runs),ids]=eligible[np.arange(runs),ids]
  mode=np.where(chosen,0,mode)
  # Observe transient assignment budget separately from post-resolution activity.
  pre=(mode==0).sum(axis=1)>2
  mode=np.where(~occ&cold,1,np.where((mode==0)&~comfy,0,2))
  budget|=(mode==0).sum(axis=1)>2
  power=np.where(mode==0,1,np.where(mode==1,.5,0))
  energy+=power.sum(axis=1);discomfort+=(occ&cold).sum(axis=1)
  if discrete:
   mu=(2.5*power-.08*(lo+dt*(temp+.5)-5))/dt
   fl=np.floor(mu);temp=np.clip(temp+fl+(rng.random((runs,n))<mu-fl),0,lt)
  else:temp+=-.08*(temp-5)+2.5*power+rng.normal(0,sigma,(runs,n))
  occ=np.where(occ,rng.random((runs,n))>=.08,rng.random((runs,n))<.25)
  if t<8:comfort|=((lo+dt*temp>=21) if discrete else temp>=21).all(axis=1)
 def stat(x):
  m=float(x.mean());se=float(x.std(ddof=1)/np.sqrt(runs))
  if x.dtype==bool:
   den=1+1.96**2/runs;c=(m+1.96**2/(2*runs))/den;h=1.96*np.sqrt(m*(1-m)/runs+1.96**2/(4*runs**2))/den
  else:c=m;h=1.96*se
  return {'estimate':m,'ci_low':c-h,'ci_high':c+h}
 return dict(zip(['SH1','SH2','SH3','SH4'],map(stat,[budget,energy,discomfort,comfort])))
if __name__=='__main__':
 rows=[]
 for n in [2,3]:
  for seed in [20261103,20261104]:
   for name,opts in [('continuous',dict(discrete=False)),('continuous_no_noise',dict(discrete=False,sigma=0)),('discrete_subset',{}),('negative_control_independent_selection',dict(independent_ties=True)),('discrete_stable_id',dict(stable_id=True)),('fine_subset',dict(dt=.75))]:
    r={'N':n,'seed':seed,'runs':20000,'variant':name,'results':simulate(n,20000,seed,**opts)};rows.append(r);print(n,seed,name,r['results']['SH4']['estimate'],flush=True)
 (OUT/'home_diagnosis.json').write_text(json.dumps(rows,indent=2))
