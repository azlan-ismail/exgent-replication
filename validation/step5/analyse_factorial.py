from pathlib import Path
import json,csv,itertools,hashlib
S=Path(__file__).resolve().parent;D=S/'factorial'
attempts=json.loads((D/'results.json').read_text());rows={r['variant']:r for r in attempts}
retry=D/'110/retry_1.json'
if retry.exists():
 r=json.loads(retry.read_text())
 if r['status']=='completed':rows['110']=r
complete=len(rows)==8 and all(r['status']=='completed' and len(r['values'])==3 for r in rows.values())
with (D/'table.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['TDP','status','P_fire_out_30','P_burned_down_30','P_team_formed_2','states','wall_seconds_successful_attempt'])
 for k,r in sorted(rows.items()):w.writerow([k,r['status'],*(r['values'] if r['values'] else ['','','']),r['states'][0] if r['states'] else '',r['wall_seconds']])
contrasts=[];interactions=[]
if complete:
 for i,factor in enumerate('TDP'):
  for lo in sorted(k for k in rows if k[i]=='0'):
   hi=lo[:i]+'1'+lo[i+1:]
   contrasts.append({'factor':factor,'off':lo,'on':hi,'on_minus_off':[a-b for a,b in zip(rows[hi]['values'],rows[lo]['values'])]})
 # Inclusion-exclusion coefficients about the all-off corner, for each property.
 for size in [2,3]:
  for subset in itertools.combinations(range(3),size):
   value=[0.,0.,0.]
   for bits in itertools.product([0,1],repeat=size):
    key=['0']*3
    for i,v in zip(subset,bits):key[i]=str(v)
    sign=(-1)**(size-sum(bits))
    value=[a+sign*b for a,b in zip(value,rows[''.join(key)]['values'])]
   interactions.append({'factors':''.join('TDP'[i] for i in subset),'definition':'inclusion-exclusion about all-off corner; other factors held off','values':value})
summary={'complete_bounded_target_matrix':complete,'reference_selection_check':json.loads((S/'results/source_target_selection.json').read_text()),'paired_contrasts':contrasts,'interactions':interactions,
 'scope':'bounded target sensitivity, N4 L3 W1 SPEED16, explicitly declared geometry and initial states',
 'failures_retained':[r for r in attempts if r['status']!='completed'],
 'not_established':['whole RCRS source execution correspondence','full stochastic source/reference comparison over the horizon','independent whole-application transfer','superiority over calibrated/manual models','general soundness']}
(D/'analysis.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({'complete':complete,'rows':rows,'full_model_removal_contrasts':[c for c in contrasts if c['on']=='111']},indent=2))
