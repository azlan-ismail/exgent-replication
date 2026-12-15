"""Bounded semantic diagnostics; NOT a TCOF runtime or PRISM experiment.

Run from any directory with Python 3. No third-party dependencies.
The geometric scaling cases are explicit sensitivity assumptions, not a
recovered mapping from RCRS positions to the supplied grid.
"""
from pathlib import Path
from itertools import product, combinations
from collections import deque
import json, math, hashlib

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'results'
OUT.mkdir(exist_ok=True)
spec_path = ROOT / 'validation/corrected/exgent-v2/specs/firebrigade.json'
source_path = ROOT / 'scenarios/ProtectScenario.scala'
transform_path = ROOT / 'validation/corrected/exgent-v2/src/exgent2/Transform.java'
sp = json.loads(spec_path.read_text())
src = source_path.read_text()
tf = transform_path.read_text()
# Fail closed if the source expressions used by this diagnostic change.
assert '100 - (brigade.brigadePosition.distanceTo(firePosition) / 10000).round.toInt' in src
assert 'else val = -dist;' in tf
assert 'brigades.cardinality >= 2 && brigades.cardinality <= 3' in src
assert sp['components']['FireBrigade']['predicates']['sameLocations'] == 'true'
assert sp['ensembles']['ProtectionTeam']['priority']['expr'] == 'proximity(loc, Fire)'
mp = sp['map']; places = mp['places']; names = list(places)
blocked = {(x,y) for a,b,c,d in mp['blocked'] for x in range(a,c+1) for y in range(b,d+1)}
def bfs(start):
    d = {tuple(start): 0}; q = deque(d)
    while q:
        x,y = q.popleft()
        for n in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)]:
            if 0 <= n[0] < mp['width'] and 0 <= n[1] < mp['height'] and n not in blocked and n not in d:
                d[n] = d[(x,y)] + 1; q.append(n)
    return d
dist = {a:{b:bfs(xy).get(tuple(uv),-1) for b,uv in places.items()} for a,xy in places.items()}
assert all(v >= 0 for row in dist.values() for v in row.values())
def feasible(n):
    return [s for k in (2,3) for s in combinations(range(n), k)]
def source_selection(locations, scale):
    scores = [100-math.floor(math.dist(places[p],places['Fire'])*scale/10000+0.5) for p in locations]
    fs = feasible(len(locations)); best = max(sum(scores[i] for i in s) for s in fs)
    opt = [s for s in fs if sum(scores[i] for i in s)==best]
    return min(opt), scores, len(opt)
def target_idle_selection(locations):
    # phase-0 rank for all-Idle fixture: descending -pathDistance, then index.
    return tuple(sorted(sorted(range(len(locations)),key=lambda i:(dist[locations[i]]['Fire'],i))[:3]))
cases=[]
for scale in (1,10000):
    for n in (3,4):
        mismatch=[]; ties=0; checked=0
        for locs in product(names,repeat=n):
            s,scores,k=source_selection(locs,scale); t=target_idle_selection(locs)
            checked+=1; ties+=k>1
            if s!=t:
                mismatch.append({'locations':locs,'source_scores':scores,'source_selected_1based':[i+1 for i in s],
                                 'target_selected_1based':[i+1 for i in t],'source_optimum_count':k})
        cases.append({'assumed_source_units_per_grid_cell':scale,'N':n,'location_assignments':checked,
                      'assignments_with_source_ties':ties,'selected_set_mismatches':len(mismatch),'first_counterexample':mismatch[:1]})
eligibility=[]
for state in ('IdleMirror','ProtectingMirror','RefillingMirror'):
    for assigned in ('none','same_fire','other_fire'):
        a=state=='IdleMirror' or (state=='ProtectingMirror' and assigned=='same_fire')
        b=state in ('IdleMirror','ProtectingMirror')
        eligibility.append({'state':state,'assigned_location':assigned,'source_eligible':a,'abstract_eligible':b,'equal':a==b})
# Distinguish candidate ranking from retained component status. No runtime claim.
locs=('Station','Fire','Fire','Refuge'); members=(True,False,False,False)
prio=[-dist[p]['Fire'] for p in locs]
joining=[]
for i in range(4):
    ahead=sum(prio[j]>prio[i] or (prio[j]==prio[i] and (members[j] or j<i)) for j in range(4) if j!=i)
    if not members[i] and ahead<3: joining.append(i)
after=[i+1 for i in range(4) if members[i] or i in joining]
result={
 'status':'BLOCKED_SEMANTIC_ADMISSION',
 'execution_kind':'Python enumeration of inspected expressions; no TCOF solver, generator, or PRISM execution',
 'repository_commit':'93d0cdc073123855658ecedfe15b15a8523b2cc6',
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (spec_path,source_path,transform_path)},
 'actual_fixture':{'N':sp['params']['N'],'initial_location':'Station','all_idle':True,'priority_observable_under_initial_state':False},
 'map_shortest_paths':dist,
 'priority_diagnostics':cases,
 'priority_caveat':'Grid-to-RCRS distance mapping is absent. Both scales are hypothetical diagnostics; N=4 is a development extension, not an original fixture result. All cases are all-idle with all candidates eligible; the tie policy is smallest lexicographic selected index set among source utility optima.',
 'eligibility_diagnostics':eligibility,
 'eligibility_caveat':'The two unequal cases are outside a proved single-fire assigned-location invariant. This diagnostic does not establish their reachability.',
 'retained_status_diagnostic':{'locations':locs,'prior_protecting_1based':[1],'joining_1based':[i+1 for i in joining],'post_delivery_protecting_1based':after,'delivery_assumed':1,'caveat':'Constructed phase-0 state, reachability not proved. Protecting status is not identical to selected ensemble membership; the source also retains prior status. Not evidence of a compiler-only error.'},
 'admission_gaps':['No grid-to-source coordinate mapping or declared alternative abstract priority policy','No proof of the single-fire assigned-location invariant behind sameLocations=true','Whole source has nested ensembles and allDisjoint; single-team reduction needs an explicit fixture contract','No admitted independent application','Actual pinned TCOF runtime and PRISM not executed in this diagnostic'],
 'S5_E1':'NOT_EXECUTED_NO_ADMITTED_CASE','S5_E2':'NOT_EXECUTED_PREFLIGHT_NOT_PASSED',
 'scientific_conclusion':'No unconditional source-to-target priority correspondence established. Do not treat these diagnostics as probability estimates or an ablation study.'}
assert len(eligibility)==9 and sum(not x['equal'] for x in eligibility)==2
assert all(x['selected_set_mismatches']==0 for x in cases if x['N']==3)
assert any(x['selected_set_mismatches']>0 for x in cases if x['N']==4)
(OUT/'preflight.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ('status','map_shortest_paths','priority_diagnostics','S5_E1','S5_E2')},indent=2))
