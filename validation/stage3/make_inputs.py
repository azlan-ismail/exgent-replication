from pathlib import Path
import csv,numpy as np
S=Path(__file__).resolve().parent;rng=np.random.default_rng(20261106)
with (S/'controlled_inputs.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['case','period','N','window','temperatures','occupancy','initial_mirrors'])
 for k in range(400):
  n=1+k%4;temp=rng.choice([15.9,16,17.99,18,18.01,20.99,21,21.01,25],n);occ=rng.integers(0,2,n);m=rng.integers(0,3,n)
  w.writerow([f'boundary{k}',1,n,1,';'.join(map(str,temp)),';'.join(map(str,occ)),';'.join(map(str,m))])
 for window in [1,3]:
  for t in range(1,9):w.writerow([f'history{window}',t,3,window,'17;19;20',';'.join(map(str,[t%2,(t//2)%2,1])),'2;2;2' if t==1 else ''])
with (S/'closed_loop_inputs.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['case','period','N','window','gaussian_innovations','occupancy_uniforms'])
 for run in range(200):
  for t in range(1,25):w.writerow([f'run{run}',t,3,1,';'.join(map(str,rng.normal(0,.4,3))),';'.join(map(str,rng.random(3)))])

# Follow-up actual-runtime test of the same discrete N=2 environment as the Gaussian target.
with (S/'closed_loop_inputs.csv').open() as f,(S/'grid_inputs.csv').open('w') as out:
 rows=list(csv.reader(f));w=csv.writer(out);w.writerow(rows[0])
 for row in rows[1:]:
  row[2]='2';row[4]=';'.join(row[4].split(';')[:2]);row[5]=';'.join(row[5].split(';')[:2]);w.writerow(row)
