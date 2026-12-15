"""Independent scalar/subset oracle for every configuration in the sensitivity design."""
import itertools,json,math
from pathlib import Path
import numpy as np
from run_sensitivity import simulate
S=Path(__file__).resolve().parent
def scalar(n,runs,seed,sigma,h,cold,comfy,policy):
    rng=np.random.default_rng(seed);noises=[];uniforms=[]
    for t in range(24):noises.append(rng.normal(0,sigma,(runs,n)));uniforms.append(rng.random((runs,n)))
    outcomes=[]
    for r in range(runs):
        temp=[16.]*n;occ=[True]*n;mode=[2]*n;energy=discomfort=0;budget=comfort=False
        for t in range(24):
            eligible=[i for i in range(n) if occ[i] and temp[i]<comfy]
            subsets=[()]+[ss for k in [1,2] for ss in itertools.combinations(eligible,k)]
            ids=list(range(n))[::-1] if policy=='reverse_id' else list(range(n))
            def score(ss):
                retain=sum(mode[i]==0 for i in ss)*(-1 if policy=='switch_first' else 1)
                return (sum(math.floor(100-4*temp[i]+.5) for i in ss),retain,tuple(i in ss for i in ids))
            chosen=max(subsets,key=score)
            assigned=[0 if i in chosen else mode[i] for i in range(n)]
            mode=[1 if not occ[i] and temp[i]<cold else (0 if assigned[i]==0 and temp[i]<comfy else 2) for i in range(n)]
            p=[(1,.5,0)[x] for x in mode];budget|=mode.count(0)>2;energy+=sum(p);discomfort+=sum(occ[i] and temp[i]<cold for i in range(n))
            temp=[max(6,min(36,temp[i]-.08*(temp[i]-5)+2.5*p[i]+noises[t][r,i])) for i in range(n)]
            if h is not None:temp=[6+h*math.floor((x-6)/h+.5) for x in temp]
            occ=[uniforms[t][r,i]>=.08 if occ[i] else uniforms[t][r,i]<.25 for i in range(n)]
            if t<8:comfort|=min(temp)>=comfy
        outcomes.append([budget,energy,discomfort,comfort])
    return np.array(outcomes,dtype=float)
def main():
    c=json.loads((S/'PROTOCOL.json').read_text())['sensitivity'];count=0;largest=0
    for n,sigma,(cold,comfy),policy,h in itertools.product(c['N'],c['sigma'],c['threshold_pairs'],c['policies'],[None]+c['h']):
        a,_=simulate(n,40,20261109,sigma,h,cold,comfy,policy);b=scalar(n,40,20261109,sigma,h,cold,comfy,policy)
        delta=float(abs(a-b).max());largest=max(largest,delta);assert delta<1e-10,(n,sigma,cold,policy,h,delta);count+=1
    result={'configurations':count,'runs_per_configuration':40,'outcome_checks':count*40*4,'max_difference':largest,'oracle':'scalar exhaustive feasible-subset optimisation with independent state updates'}
    (S/'results/sensitivity_checks.json').write_text(json.dumps(result,indent=2));print(result)
if __name__=='__main__':main()
