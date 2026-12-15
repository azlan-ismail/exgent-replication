"""Explicit bounded MDP retaining every optimum; independent of ExGenT generator.
This is a semantic reference backend, not an automatic Scala-to-MDP translation.
"""
from pathlib import Path
from itertools import combinations
import math,json,time,subprocess,re
import numpy as np
S=Path(__file__).resolve().parent

def optimal(temp,occ):
    eligible=[i for i in range(3) if occ>>i&1 and temp[i]<21]
    choices=[()]+[s for k in [1,2] for s in combinations(eligible,k)]
    score=lambda s:sum(math.floor(100-4*temp[i]+.5) for i in s)
    best=max(map(score,choices));return [s for s in choices if score(s)==best]

def main():
    c=json.loads((S/'PROTOCOL.json').read_text())['MDP'];H=c['horizon'];start=time.monotonic()
    # State: (temperatures, occupancy mask, mirrors, budget-ever). Time is a layer.
    initial=((16,16,16),7,(2,2,2),False);layers=[[initial]];edges=[];counts=[];ties=0
    for t in range(H):
        index={};nxt=[];ed=[]
        for temp,occ,mode,ever in layers[-1]:
            actions=[];choices=optimal(temp,occ);ties+=len(choices)>1
            for chosen in choices:
                assigned=tuple(0 if i in chosen else mode[i] for i in range(3))
                after=tuple(1 if not(occ>>i&1) and temp[i]<18 else (0 if assigned[i]==0 and temp[i]<21 else 2) for i in range(3))
                powers=[(1,.5,0)[m] for m in after]
                new=tuple(max(6,min(36,math.floor(temp[i]-.08*(temp[i]-5)+2.5*powers[i]+.5))) for i in range(3))
                budget=ever or after.count(0)>2;branches=[]
                for mask in range(8):
                    prob=math.prod((.92 if occ>>i&1 else .25) if mask>>i&1 else (.08 if occ>>i&1 else .75) for i in range(3))
                    state=(new,mask,after,budget)
                    if state not in index:index[state]=len(nxt);nxt.append(state)
                    branches.append((index[state],prob))
                actions.append((chosen,sum(powers),sum(bool(occ>>i&1) and temp[i]<18 for i in range(3)),branches))
            ed.append(actions)
        assert len(nxt)<=c['max_layer_states'] and sum(map(len,layers))+len(nxt)<=c['max_total_states'],'Frozen resource budget exceeded'
        edges.append(ed);layers.append(nxt);counts.append(len(nxt));print('layer',t+1,len(nxt),flush=True)
    values=np.array([[float(min(st[0])>=21)]*2+[float(st[3])]*2+[0.]*4 for st in layers[-1]])
    for t in range(H-1,-1,-1):
        prev=[]
        for st,actions in zip(layers[t],edges[t]):
            av=[]
            for chosen,energy,discomfort,branches in actions:
                v=sum(p*values[idx] for idx,p in branches);v[4:6]+=energy;v[6:8]+=discomfort
                if min(st[0])>=21:v[:2]=1
                if st[3]:v[2:4]=1
                av.append(v)
            av=np.array(av);prev.append([av[:,j].min() if j%2==0 else av[:,j].max() for j in range(8)])
        values=np.array(prev)
    total=sum(map(len,layers));offsets=np.cumsum([0]+[len(x) for x in layers[:-1]]).tolist()
    out=S/'results/tie_mdp.sm'
    with out.open('w') as f:
        f.write('mdp\nmodule bounded\ns : [0..'+str(total-1)+'] init 0;\n')
        for t,layer in enumerate(edges):
            for i,actions in enumerate(layer):
                for a,(_,en,di,branches) in enumerate(actions):
                    f.write(f'[a{a}] s={offsets[t]+i} -> '+' + '.join(f'{p:.17g}:(s\'={offsets[t+1]+j})' for j,p in branches)+';\n')
        f.write(f'[] s>={offsets[-1]} -> (s\'=s);\nendmodule\n')
        for label,condition in [('comfort',lambda st:min(st[0])>=21),('budget',lambda st:st[3])]:
            ids=[offsets[t]+i for t,layer in enumerate(layers) for i,st in enumerate(layer) if condition(st)]
            # A Boolean array of individual IDs would create deep parser recursion; compress ranges.
            ranges=[]
            for idx in ids:
                if ranges and ranges[-1][1]==idx-1:ranges[-1][1]=idx
                else:ranges.append([idx,idx])
            expr=' | '.join(f'(s>={lo} & s<={hi})' for lo,hi in ranges) or 'false'
            f.write(f'label "{label}" = {expr};\n')
        for name,which in [('energy',1),('discomfort',2)]:
            f.write(f'rewards "{name}"\n')
            for t,layer in enumerate(edges):
                for i,actions in enumerate(layer):
                    for a,action in enumerate(actions):
                        if action[which]:f.write(f'[a{a}] s={offsets[t]+i} : {action[which]};\n')
            f.write('endrewards\n')
    props=S/'results/tie_mdp.props';props.write_text('\n'.join([f'P{q}=? [ F<={H} "{p}" ]' for p in ['comfort','budget'] for q in ['min','max']]+[f'R{{"{p}"}}{q}=? [ C<={H} ]' for p in ['energy','discomfort'] for q in ['min','max']])+'\n')
    res={'configuration':c,'layer_states':[len(x) for x in layers],'total_states':total,'state_actions':sum(len(a) for layer in edges for a in layer),'nonunique_state_occurrences':ties,'property_order':['comfort_min','comfort_max','budget_min','budget_max','energy_min','energy_max','discomfort_min','discomfort_max'],'backward_induction':values[0].tolist(),'build_s':time.monotonic()-start,'scope':'independently implemented bounded semantic MDP, not ExGenT-generated; sigma=0 only'}
    prism=json.loads((S.parent/'toolchain.json').read_text())['prism']
    try:
        r=subprocess.run([prism,'-javamaxmem','3g',str(out),str(props),'-explicit'],capture_output=True,text=True,timeout=180)
        log=r.stdout+r.stderr;vals=[float(v) for v in re.findall(r'Result: ([\d.eE+-]+)',log)]
        res.update({'prism_status':'ok' if r.returncode==0 and len(vals)==8 else 'error','prism_values':vals})
        if len(vals)==8:res['max_prism_difference']=float(np.max(np.abs(values[0]-vals)));assert res['max_prism_difference']<1e-8
    except subprocess.TimeoutExpired as e:
        log=(e.stdout or b'').decode() if isinstance(e.stdout,bytes) else e.stdout or '';res['prism_status']='timeout'
    (S/'results/tie_mdp_prism.log').write_text(log);(S/'results/tie_mdp.json').write_text(json.dumps(res,indent=2));print(res)
if __name__=='__main__':main()
