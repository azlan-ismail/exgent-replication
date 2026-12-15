"""Frozen paired follow-up study; estimates are not abstraction error guarantees."""
from pathlib import Path
import json, hashlib, math, csv
import numpy as np
from scipy.stats import norm
S=Path(__file__).resolve().parent

def simulate(n,runs,seed,sigma,h,cold,comfy,policy):
    rng=np.random.default_rng(seed); temp=np.full((runs,n),16.); occ=np.ones((runs,n),bool)
    mode=np.full((runs,n),2); energy=np.zeros(runs); discomfort=np.zeros(runs)
    budget=np.zeros(runs,bool); comfort=np.zeros(runs,bool); clips=0
    for step in range(24):
        eligible=occ&(temp<comfy); utility=np.floor(100-4*temp+.5)
        ids=np.arange(n)[None,:]
        secondary=(mode!=0)*(n+1)+ids
        if policy=='reverse_id': secondary=(mode!=0)*(n+1)+(n-1-ids)
        if policy=='switch_first': secondary=(mode==0)*(n+1)+ids
        key=-utility*(4*n+4)+secondary
        order=np.argsort(np.where(eligible,key,np.inf),axis=1)
        for j in range(min(2,n)):
            ix=order[:,j]; rows=np.flatnonzero(eligible[np.arange(runs),ix]); mode[rows,ix[rows]]=0
        mode=np.where(~occ&(temp<cold),1,np.where((mode==0)&(temp<comfy),0,2))
        power=np.array([1,.5,0])[mode]; budget|=(mode==0).sum(1)>2
        energy+=power.sum(1); discomfort+=(occ&(temp<cold)).sum(1)
        raw=temp-.08*(temp-5)+2.5*power+rng.normal(0,sigma,(runs,n))
        clips+=int(((raw<6)|(raw>36)).sum());temp=np.clip(raw,6,36)
        if h is not None: temp=6+h*np.floor((temp-6)/h+.5)
        u=rng.random((runs,n));occ=np.where(occ,u>=.08,u<.25)
        if step<8:comfort|=(temp>=comfy).all(1)
    return np.array([budget,energy,discomfort,comfort],dtype=float).T,clips

def main():
    protocol=json.loads((S/'PROTOCOL.json').read_text());c=protocol['sensitivity'];runs=c['runs']
    freeze={'protocol_sha256':hashlib.sha256((S/'PROTOCOL.json').read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'design':c}
    (S/'results/sensitivity_freeze.json').write_text(json.dumps(freeze,indent=2))
    configs=len(c['N'])*len(c['sigma'])*len(c['h'])*len(c['threshold_pairs'])*len(c['policies'])
    z=float(norm.ppf(1-.05/(2*configs)));out=[]
    for n in c['N']:
      for sigma in c['sigma']:
       for cold,comfy in c['threshold_pairs']:
        for policy in c['policies']:
         cont,cc=simulate(n,runs,c['seed'],sigma,None,cold,comfy,policy)
         for h in c['h']:
          grid,gc=simulate(n,runs,c['seed'],sigma,h,cold,comfy,policy); d=grid-cont
          row={'N':n,'sigma':sigma,'h':h,'cold':cold,'comfortable':comfy,'policy':policy,'runs':runs,'continuous_clips':cc,'grid_clips':gc,'properties':{}}
          for j,name in enumerate(['SH1','SH2','SH3','SH4']):
           mean=float(d[:,j].mean());sd=float(d[:,j].std(ddof=1));se=sd/math.sqrt(runs)
           row['properties'][name]={'continuous':float(cont[:,j].mean()),'grid':float(grid[:,j].mean()),'grid_minus_continuous':mean,'difference_sum':float(d[:,j].sum()),'difference_sum_squares':float((d[:,j]**2).sum()),'se':se,'nominal95':[mean-1.96*se,mean+1.96*se]}
           if name=='SH4':
            row['properties'][name].update({'simultaneous95_bonferroni_normal':[mean-z*se,mean+z*se],'grid_only_successes':int((d[:,j]==1).sum()),'continuous_only_successes':int((d[:,j]==-1).sum())})
          out.append(row)
        print('completed',n,sigma,cold,comfy,flush=True)
    (S/'results/sensitivity.json').write_text(json.dumps({'configurations':configs,'continuous_configurations':configs//len(c['h']),'bonferroni_z':z,'warning':'Normal intervals are approximate; zero observed variance is not proof of zero error. SH4 family adjustment covers all grid/continuous comparisons, not other properties.','results':out},indent=2))
    with (S/'results/sensitivity.csv').open('w') as f:
     w=csv.writer(f);w.writerow(['N','sigma','h','cold','comfortable','policy','property','continuous','grid','difference','nominal_low','nominal_high'])
     for r in out:
      for p,v in r['properties'].items():w.writerow([r[k] for k in ['N','sigma','h','cold','comfortable','policy']]+[p,v['continuous'],v['grid'],v['grid_minus_continuous'],*v['nominal95']])
if __name__=='__main__':main()
