"""Independent finite environment and exact TCOF-controller Markov chain.

No generated formulas, PRISM commands, or target state list are read here.
State: phase,m0,l0,progress0,b0,m1,l1,progress1,b1,birds,damage.
"""
import csv, itertools, json, time
from collections import defaultdict, deque
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix

NAMES = ('ph','mode_1','loc_1','prog_1','battery_1','mode_2','loc_2','prog_2','battery_2','birds','damage')
INITIAL = (0,2,0,0,2,2,0,0,2,1,0)

def tables(folder):
    selected = {}
    for r in csv.DictReader((folder/'selections.csv').open()):
        key = tuple(int(r[k]) for k in ('m0','m1','l0','l1','b0','b1'))
        selected[key] = tuple(int(i) for i in r['selected'].split(';') if i)
    resolved = {(int(r['mode']),int(r['battery'])):int(r['resolved'])
                for r in csv.DictReader((folder/'states.csv').open())}
    assert len(selected) == 729 and len(resolved) == 9
    return selected, resolved

def options(no, yes, p):
    return [(no,1-p),(yes,p)] if 0 < p < 1 else [(yes if p == 1 else no,1.)]

def successors(s, params, selected, resolved):
    ph,m0,l0,g0,b0,m1,l1,g1,b1,birds,damage = s
    modes=[m0,m1]; locs=[l0,l1]; progress=[g0,g1]; energy=[b0,b1]
    if ph == 0:
        chosen = selected[m0,m1,l0,l1,b0,b1]
        new = [i for i in chosen if modes[i] != 0]
        assert len(new) <= 1
        if not new:
            yield (1,*s[1:]),1.; return
        i = new[0]
        for delivered,p in options(False,True,params['PMSG']):
            t=list(s);t[0]=1
            if delivered:t[1+4*i]=0
            yield tuple(t),p
        return
    if ph == 1:
        t=list(s);t[0]=2
        for i in range(2):t[1+4*i]=resolved[modes[i],energy[i]]
        yield tuple(t),1.;return
    # Every effect below reads the same pre-actuation state. All Bernoulli
    # events are independent conditional on that state, as declared in contract.
    guarding = [modes[i]==0 and locs[i]==1 and energy[i]>0 for i in range(2)]
    alternatives=[]
    for i in range(2):
        dest=1 if modes[i]==0 else 2 if modes[i]==1 else None
        if dest is not None and locs[i] != dest:
            steps=abs((0,2,1)[locs[i]]-(0,2,1)[dest])
            assert 0 <= progress[i] < steps, ('route change outside adaptation contract',s)
            success=(dest,0) if progress[i]+1==steps else (locs[i],progress[i]+1)
            travel=options((locs[i],progress[i]),success,params['TRAFFIC'])
        else:
            travel=[((locs[i],0),1.)]
        battery=[(energy[i],1.)]
        if guarding[i]:battery=options(energy[i],energy[i]-1,params['DRAIN'])
        elif modes[i]==1 and locs[i]==2 and energy[i]<2:
            battery=options(energy[i],energy[i]+1,params['CHARGE'])
        alternatives.append([((modes[i],l,g,b),p*q) for ((l,g),p),(b,q) in itertools.product(travel,battery)])
    birds_next=options(0,1,params['ARRIVAL']) if birds==0 else options(1,0,params['REPEL']*sum(guarding))
    damage_next=[(damage,1.)]
    if birds and damage<3:
        damage_next=options(damage,damage+1,params['RESIDUAL'] if any(guarding) else params['DAMAGE'])
    merged=defaultdict(float)
    for (a,p),(b,q),(bird,r),(loss,u) in itertools.product(*alternatives,birds_next,damage_next):
        merged[(0,*a,*b,bird,loss)]+=p*q*r*u
    for state,p in merged.items():
        if p>0:yield state,p

def build(params, selected, resolved):
    states=[INITIAL]; ids={INITIAL:0}; queue=deque([INITIAL]); rows=[]; cols=[]; values=[]
    max_normalization=0.
    while queue:
        s=queue.popleft(); i=ids[s]
        outgoing=defaultdict(float)
        for t,p in successors(s,params,selected,resolved):outgoing[t]+=p
        max_normalization=max(max_normalization,abs(sum(outgoing.values())-1))
        for t,p in outgoing.items():
            if t not in ids:ids[t]=len(states);states.append(t);queue.append(t)
            rows.append(i);cols.append(ids[t]);values.append(p)
    matrix=csr_matrix((values,(rows,cols)),shape=(len(states),len(states)))
    a=np.array(states)
    goals=[a[:,10]==3,a[:,9]==0,(a[:,1]==1)|(a[:,5]==1),(a[:,1]==0)&(a[:,5]==0)]
    horizons=[60,30,60,60]; probabilities=[]
    for goal,horizon in zip(goals,horizons):
        v=goal.astype(float)
        for _ in range(horizon):v=np.where(goal,1.,matrix@v)
        probabilities.append(float(v[0]))
    return states, matrix, {'states':len(states),'transitions':matrix.nnz,
        'maximum_row_sum_error':max_normalization,'probabilities':probabilities}

def compare_target(folder, states, matrix):
    lines=(folder/'states.sta').read_text().splitlines()
    header=lines[0].strip('()').split(',')
    order=[header.index(n) for n in NAMES]
    target_ids={}
    for line in lines[1:]:
        i,v=line.split(':');v=tuple(map(int,v.strip('()').split(',')))
        target_ids[int(i)]=tuple(v[j] for j in order)
    reference_ids={s:i for i,s in enumerate(states)}
    assert set(target_ids.values())==set(states), 'reachable state sets differ'
    target_rows=[defaultdict(float) for _ in states]
    for line in (folder/'transitions.tra').read_text().splitlines()[1:]:
        cells=line.split(); i,j,p=int(cells[0]),int(cells[1]),float(cells[2])
        target_rows[reference_ids[target_ids[i]]][reference_ids[target_ids[j]]]+=p
    max_error=0.;max_tv=0.;mismatches=0
    for i,target in enumerate(target_rows):
        row=matrix.getrow(i); ref=dict(zip(row.indices,row.data))
        differences=[abs(ref.get(j,0)-target.get(j,0)) for j in ref.keys()|target.keys()]
        err=max(differences,default=0.);max_error=max(max_error,err);max_tv=max(max_tv,sum(differences)/2)
        mismatches+=err>1e-12
    return {'reachable_states_compared':len(states),'rows_above_tolerance':mismatches,
        'maximum_transition_probability_error':max_error,'maximum_row_total_variation':max_tv,
        'tolerance':1e-12}
