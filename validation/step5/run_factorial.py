"""Predeclared bounded target evaluation; not an independent-case evaluation."""
from pathlib import Path
import json,subprocess,re,time,hashlib,os,signal,resource
S=Path(__file__).resolve().parent;T=S.parents[1].parent/'step5_tools';D=S/'factorial';D.mkdir(exist_ok=True)
CP=':'.join(map(str,(T/'emf').glob('*.jar')))+':'+str(S/'compiler/build')
inputs=[]
for key in ['000','001','010','011','100','101','110','111']:
 sp=json.loads((S/'specs'/f'{key}.json').read_text())
 sp['source']='../../../../scenarios/ProtectScenario.scala'
 sp['abstraction'].update(L=3,W=1);sp['params']['SPEED']=16
 folder=D/key;folder.mkdir(exist_ok=True);spec=folder/'spec.json';spec.write_text(json.dumps(sp,indent=2)+'\n')
 inputs.append((key,spec))
protocol={'status':'frozen before target measurement','configuration':'N4_L3_W1_SPEED16','origin':'author-defined development case; finite target evaluation',
 'changes_from_development':'L=3,W=1,SPEED=16; all eight variants share these values and initial locations',
 'initial_locations':['Station','Refuge','Outpost','Fire'],'initial_states':'all idle; water full; fire=1; phase=0',
 'primary_property':'P=? [ F<=90 "fire_out" ] (30 periods)',
 'secondary_properties':['P=? [ F<=90 "burned_down" ]','P=? [ F<=6 "team_formed" ]'],
 'interpretation':'target-model sensitivity under specified abstractions; no empirical accuracy/superiority inference',
 'limits':{'wall_seconds_per_variant':90,'java_heap':'1g','CUDD':'1g','process_address_space_GiB':5},
 'numeric_epsilon':1e-10,'failure_policy':'record timeouts/nonzero exits; no replacement by reduced successful case',
 'input_sha256':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in inputs}}
pf=D/'protocol.json'
if pf.exists():raise RuntimeError('Existing evaluation: preserve outputs; do not overwrite a frozen run')
pf.write_text(json.dumps(protocol,indent=2)+'\n')
rows=[]
for key,spec in inputs:
 folder=spec.parent
 r=subprocess.run(['java','-cp',CP,'exgent2.Main','--spec',str(spec),'--mode','aware','--encoding','product','--target','dtmc','--no-xmi','--out',str(folder)],capture_output=True,text=True,timeout=60)
 (folder/'generation.log').write_text(r.stdout+r.stderr);r.check_returncode()
 model=(folder/'model.sm').read_text()
 for i,loc in enumerate([0,2,3,1],1):model=re.sub(rf'(loc_{i} : \[[^\]]+\] init )\d+;',rf'\g<1>{loc};',model)
 (folder/'evaluation.sm').write_text(model)
 props='P=? [ F<=90 "fire_out" ]\nP=? [ F<=90 "burned_down" ]\nP=? [ F<=6 "team_formed" ]\n'
 (folder/'evaluation.props').write_text(props)
 cmd=[str(T/'prism-4.9-linux64-x86/bin/prism'),str(folder/'evaluation.sm'),str(folder/'evaluation.props'),'-mtbdd','-epsilon','1e-10','-javamaxmem','1g','-cuddmaxmem','1g']
 def limit():resource.setrlimit(resource.RLIMIT_AS,(5*1024**3,5*1024**3))
 start=time.monotonic()
 with (folder/'prism.log').open('w') as log:
  p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=limit)
  try:rc=p.wait(timeout=90);status='completed' if rc==0 else 'failed'
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait();rc=None;status='timeout'
 elapsed=time.monotonic()-start;text=(folder/'prism.log').read_text()
 vals=re.findall(r'^Result: ([0-9.eE+-]+)',text,re.M)
 if status=='completed' and len(vals)!=3:status='failed_missing_results'
 rows.append({'variant':key,'status':status,'returncode':rc,'wall_seconds':elapsed,'values':list(map(float,vals)),
              'states':re.findall(r'^States:\s+(\d+)',text,re.M),'model_sha256':hashlib.sha256(model.encode()).hexdigest()})
 (D/'results.json').write_text(json.dumps(rows,indent=2)+'\n');print(rows[-1],flush=True)
