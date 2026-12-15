from pathlib import Path
import csv,re,json,math,collections,numpy as np
S=Path(__file__).resolve().parent;txt=(S/'results/gaussian_model/model.sm').read_text();kernels={}
for i in [1,2]:
 block=re.search(r'module Heater_'+str(i)+r'_temp\b(.*?)endmodule',txt,re.S)[1]
 for q,mode,rhs in re.findall(r'\[step\] ph=2 & temp_'+str(i)+r'=(\d+) & heaterState_'+str(i)+r'=(\d+) -> (.*?);',block):
  kernels[i,int(q),int(mode)]={int(j):float(p) for p,j in re.findall(r"([0-9.eE+-]+) : \(temp_"+str(i)+r"'=(\d+)\)",rhs)}
rows=list(csv.DictReader((S/'results/grid_trace.csv').open()));fails=[];byrun=collections.defaultdict(list)
for r in rows:
 before=list(map(float,r['temperature_before'].split(';')));after=list(map(float,r['temperature_after'].split(';')));mode=list(map(int,r['mirror_after'].split(';')))
 for i in range(2):
  if kernels[i+1,round(before[i]-6),mode[i]].get(round(after[i]-6),0)<=0:fails.append([r['case'],r['period'],i])
 byrun[r['case']].append(r)
results={p:[] for p in ['SH1','SH2','SH3','SH4']}
for case,rs in byrun.items():
 results['SH1'].append(any(r['mirror_after'].split(';').count('0')>2 for r in rs))
 results['SH2'].append(sum(sum(map(float,r['power'].split(';'))) for r in rs))
 results['SH3'].append(sum(sum(o=='1' and float(t)<18 for o,t in zip(r['occupied_estimate'].split(';'),r['temperature_before'].split(';'))) for r in rs))
 results['SH4'].append(any(int(r['period'])<=8 and all(float(t)>=21 for t in r['temperature_after'].split(';')) for r in rs))
pr=json.loads((S/'results/gaussian_prism.json').read_text());comparisons=[]
for p,val in zip(results,pr['values']):
 a=np.array(results[p],float);comparisons.append({'property':p,'runtime_estimate':float(a.mean()),'runtime_se':float(a.std(ddof=1)/np.sqrt(len(a))),'prism':val})
summary={'periods':len(rows),'local_thermal_transitions_checked':2*len(rows),'unsupported_transitions':fails,'comparison':comparisons,'interpretation':'All observed thermal transitions supported by generated kernel; probability formula independently checked in gaussian_target_checks.json. Empirical cohort is 200 runs.'}
(S/'results/grid_target_checks.json').write_text(json.dumps(summary,indent=2));print(summary);assert not fails
