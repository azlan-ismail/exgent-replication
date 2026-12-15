"""Summarise completed evaluation; exploratory phase-boundary diagnostics."""
from pathlib import Path
import csv,json,math,subprocess,sys,hashlib
import numpy as np
from reference import tables,build
HERE=Path(__file__).resolve().parent;OUT=HERE/'evaluation_v2'
rows=json.loads((OUT/'summary.json').read_text())
selected,resolved=tables(HERE)
assert all(len(v)<=1 for v in selected.values())
for (m0,m1,l0,l1,b0,b1),chosen in selected.items():
    for i in chosen:assert (m0,m1)[i]!=1 and (b0,b1)[i]>0
disabled=next(r for r in rows if r['variant']=='delivery_disabled')
analytic=1-sum(math.comb(20,k)*.25**k*.75**(20-k) for k in range(3))
control={'formula':'1 - sum(k=0..2, choose(20,k)*0.25^k*0.75^(20-k))',
         'analytic_probability':analytic,'target_probability':disabled['target_probabilities'][0],
         'absolute_error':abs(analytic-disabled['target_probabilities'][0]),
         'other_three_properties_zero':disabled['target_probabilities'][1:]==[0.,0.,0.]}
assert control['absolute_error']<1e-12 and control['other_three_properties_zero']
(OUT/'analytic_negative_control.json').write_text(json.dumps(control,indent=2)+'\n')
with (OUT/'results.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['variant','crop_loss_by_20','birds_cleared_by_10','charging_by_20','two_active_any_phase_by_20','states','transitions','max_transition_error','max_property_error','prism_wall_seconds','max_child_RSS_KiB'])
    for r in rows:
        cost=json.loads((OUT/r['variant']/'resources.json').read_text())
        w.writerow([r['variant'],*r['target_probabilities'],r['states'],r['transitions'],r['maximum_transition_probability_error'],max(r['probability_errors']),cost['elapsed_seconds'],cost['maximum_child_RSS_KiB']])
# F4 is an any-phase logical observation. Clarify its meaning with separate,
# explicitly post-hoc physical/period-boundary observations of the nominal model.
diag=HERE/'posthoc_diagnostics';diag.mkdir(exist_ok=True)
spec=json.loads((HERE/'farm.json').read_text())
states,matrix,_=build(spec['params'],selected,resolved);a=np.array(states)
goals=[(a[:,0]==0)&(a[:,1]==0)&(a[:,5]==0),
       (a[:,1]==0)&(a[:,2]==1)&(a[:,4]>0)&(a[:,5]==0)&(a[:,6]==1)&(a[:,8]>0)]
ref=[]
for goal in goals:
    v=goal.astype(float)
    for _ in range(60):v=np.where(goal,1.,matrix@v)
    ref.append(float(v[0]))
props='P=? [ F<=60 (ph=0 & mode_1=PatrolMirror & mode_2=PatrolMirror) ]\nP=? [ F<=60 (onGuard_1 & onGuard_2) ]\n'
(diag/'properties.props').write_text(props)
(diag/'scope.json').write_text(json.dumps({'classification':'post-hoc exploratory clarification of F4, not predeclared confirmatory outcomes','nominal_reference_diagnostic_already_observed':True,'model_sha256':hashlib.sha256((OUT/'nominal/model.sm').read_bytes()).hexdigest(),'model_modified':False,'horizon_steps':60},indent=2)+'\n')
tools=HERE.parent.parents[2]/'step5_tools'
cmd=[tools/'prism-4.9-linux64-x86/bin/prism',OUT/'nominal/model.sm',diag/'properties.props','-mtbdd','-epsilon','1e-12','-javamaxmem','1g','-cuddmaxmem','1g']
r=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120)
(diag/'prism.log').write_text(r.stdout+r.stderr);r.check_returncode()
import re
target=[float(v) for v in re.findall(r'Result: ([0-9.eE+-]+)',r.stdout)]
assert len(target)==2 and max(abs(x-y) for x,y in zip(ref,target))<1e-10
(diag/'results.json').write_text(json.dumps({'observations':['two Patrol modes at a period boundary','two physically guarding drones'],'reference':ref,'target':target,'absolute_errors':[abs(x-y) for x,y in zip(ref,target)]},indent=2)+'\n')
print(json.dumps({'analytic_negative_control':control,'posthoc_diagnostics':target,
                 'all_variants_pass':all(r['pass'] for r in rows)},indent=2))
