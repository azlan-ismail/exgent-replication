from pathlib import Path
import json,hashlib,numpy as np
from thermal import simulate,gaussian_row
S=Path(__file__).resolve().parent
configs=[(n,sigma) for n in [2,3] for sigma in [0,.4,.8]]
(S/'results/thermal_freeze.json').write_text(json.dumps({'configs':configs,'grids':[1,.5,.25],'seed':20261107,'runs':20000,'thermal_sha256':hashlib.sha256((S/'thermal.py').read_bytes()).hexdigest(),'bounds':[6,36],'policy':'source rounded utility, active first, ID ties'},indent=2))
rows=[]
for n,sigma in configs:
 continuous,cc=simulate(n,20000,20261107,sigma)
 for dt in [1,.5,.25]:
  discrete,dc=simulate(n,20000,20261107,sigma,dt);r={'N':n,'sigma':sigma,'DT':dt,'continuous_clips':cc,'discrete_clips':dc,'results':{}}
  for p in continuous:
   a=continuous[p].astype(float);b=discrete[p].astype(float);d=b-a;mean=float(d.mean());se=float(d.std(ddof=1)/np.sqrt(len(d)))
   r['results'][p]={'continuous':float(a.mean()),'discrete':float(b.mean()),'paired_difference':mean,'difference_ci95':[mean-1.96*se,mean+1.96*se],'discrete_se':float(b.std(ddof=1)/np.sqrt(len(b)))}
  rows.append(r);print(n,sigma,dt,r['results']['SH4'],flush=True)
  (S/'results/thermal_comparison.json').write_text(json.dumps(rows,indent=2))
checks=0;maxerr=0
for dt in [1,.5,.25]:
 for sigma in [0,.4,.8]:
  for t in np.arange(6,36+dt/2,dt):
   for power in [0,.5,1]:
    row=gaussian_row(t,power,dt,sigma);assert row.min()>=0;maxerr=max(maxerr,abs(float(row.sum())-1));checks+=1
assert maxerr<1e-12
(S/'results/gaussian_kernel_checks.json').write_text(json.dumps({'rows_checked':checks,'max_mass_error':maxerr,'negative_probabilities':0},indent=2))
