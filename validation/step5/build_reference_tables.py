"""Build exhaustive TCOF lookup tables; existing completed files are verified/reused.
Requires bootstrap_development.py and run_source_checks.py first.
"""
from pathlib import Path
import subprocess,itertools,csv,json,math,hashlib,time
S=Path(__file__).resolve().parent;D=S/'reference';D.mkdir(exist_ok=True);T=S.parents[1].parent/'step5_tools'
up=T/'tcoef-a1ac8c824545768c5f4d87919659b91625b152f1';build=T/'tcof-core-build'
cp=':'.join(map(str,list((T/'scala-deps').glob('*.jar'))+list((up/'lib').glob('*.jar'))))+':'+str(build)
r=subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(build),str(S/'runtime/StateProbe.scala')],capture_output=True,text=True,timeout=120)
(D/'state_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
with (D/'state_truth.csv').open('w') as out,(D/'state_run.log').open('w') as err:
 subprocess.run(['java','-Xmx1g','-cp',cp,'tcof.StateProbe',str(D/'heater_unused.csv')],stdout=out,stderr=err,check=True,timeout=60)
sp=json.loads((S/'factorial/111/spec.json').read_text());names=sp['components']['FireBrigade']['knowledge']['loc']['values'];xy=sp['sourceGeometry']['positions'];scores=[100-math.floor(math.dist(xy[n],xy['Fire'])/10000+0.5) for n in names]
for p in [0,1]:
 inputs=D/f'all_cases_P{p}.csv'
 if not inputs.exists():
  with inputs.open('w') as f:
   w=csv.writer(f);w.writerow(['id','scores','states','locations'])
   for li,locs in enumerate(itertools.product(range(4),repeat=4)):
    for si,states in enumerate(itertools.product(range(3),repeat=4)):
     w.writerow([li*81+si,';'.join(str(scores[l] if p else 0) for l in locs),';'.join(map(str,states)),';'.join(map(str,locs))])
 output=D/f'selections_P{p}.csv'
 if output.exists():
  rows=list(csv.DictReader(output.open()))
  if len(rows)==20736 and [int(x['id']) for x in rows]==list(range(20736)):continue
  raise RuntimeError('Incomplete existing table: preserve and inspect '+str(output))
 with output.open('w') as out,(D/f'selections_P{p}.log').open('w') as err:
  subprocess.run(['java','-Xmx1g','-cp',cp,'tcof.FireSelectionProbe',str(inputs)],stdout=out,stderr=err,check=True,timeout=600)
manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in D.glob('*.csv')}
(D/'table_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
