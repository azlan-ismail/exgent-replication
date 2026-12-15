"""Generator and one-phase PRISM checks, not a whole-application evaluation."""
from pathlib import Path
import subprocess,json,itertools,re,math,collections,time,hashlib
S=Path(__file__).resolve().parent; ROOT=S.parents[1]; TOOLS=ROOT.parent/'step5_tools'
CP=':'.join(map(str,(TOOLS/'emf').glob('*.jar')))+':'+str(S/'compiler/build')
PRISM=TOOLS/'prism-4.9-linux64-x86/bin/prism'
R=S/'results'; R.mkdir(exist_ok=True)
def run(cmd,log):
 t=time.monotonic()
 try:p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=60)
 except subprocess.TimeoutExpired as exc:
  log.write_text(str(exc.stdout)+str(exc.stderr)+'\nTIMEOUT after 60 seconds')
  with (R/'failed_attempts.jsonl').open('a') as f:f.write(json.dumps({'command':list(map(str,cmd)),'status':'timeout','limit_seconds':60})+'\n')
  raise
 log.write_text(p.stdout+p.stderr)
 if p.returncode or 'Error:' in p.stdout:raise RuntimeError(str(log))
 return time.monotonic()-t
def generate(spec,out):
 out.mkdir(parents=True,exist_ok=True)
 run(['java','-cp',CP,'exgent2.Main','--spec',spec,'--mode','aware','--encoding','product','--target','dtmc','--no-xmi','--out',out],out/'generation.log')
 report=json.loads((out/'report.json').read_text());assert not report['errors']
 return (out/'model.sm').read_text()
def phase_probe(text,out,phase=0,positions=(0,2,3,1),progress=0):
 # Explicit development adapter: fixed initial state; absorb after one phase.
 # No probabilities or guards of the inspected phase are edited.
 out.mkdir(parents=True,exist_ok=True)
 text=text.replace('ph : [0..2] init 0;',f'ph : [0..3] init {phase};')
 text=text.replace("(ph'=(ph = 2 ? 0 : ph + 1))","(ph'=3)")
 for i,loc in enumerate(positions,1):
  text=re.sub(rf'(loc_{i} : \[[^\]]+\] init )\d+;',rf'\g<1>{loc};',text)
  if phase==2:
   text=re.sub(rf'(brigadeState_{i} : \[[^\]]+\] init )\d+;',r'\g<1>0;',text)
   if i==1:text=re.sub(rf'(prog_{i} : \[[^\]]+\] init )\d+;',rf'\g<1>{progress};',text)
 (out/'probe.sm').write_text(text)
 secs=run([PRISM,out/'probe.sm','-explicit','-exportstates',out/'states.sta','-exporttrans',out/'transitions.tra','-exportlabels',out/'labels.lab'],out/'prism.log')
 lines=(out/'states.sta').read_text().splitlines();names=lines[0].strip('()').split(',')
 states={int(a):dict(zip(names,map(int,b.strip('()').split(',')))) for a,b in (line.split(':') for line in lines[1:])}
 labs=(out/'labels.lab').read_text().splitlines();init_label=re.search(r'(\d+)="init"',labs[0]).group(1)
 initial=next(int(l.split(':')[0]) for l in labs[1:] if init_label in l.split(':')[1].split())
 transitions=[(int(a),int(b),float(p)) for a,b,p,*_ in (l.split() for l in (out/'transitions.tra').read_text().splitlines()[1:])]
 dist=collections.defaultdict(float)
 for a,b,p in transitions:
  if a==initial:
   key=tuple(states[b][f'brigadeState_{i}'] for i in range(1,5)) if phase==0 else (states[b]['loc_1'],states[b]['prog_1'])
   dist[key]+=p
 assert abs(sum(dist.values())-1)<1e-12
 return dict(dist),{'seconds':secs,'states':len(states),'transitions':len(transitions)}
def expected_assignment(priority,delivery):
 selected=(1,2,3) if priority else (0,1,2)
 d={}
 for bits in itertools.product((0,1),repeat=3):
  p=math.prod(delivery if b else 1-delivery for b in bits)
  if not p:continue
  state=[2]*4
  for i,b in zip(selected,bits):
   if b:state[i]=0
  d[tuple(state)]=p
 return d
def error(a,b):return max(abs(a.get(k,0)-b.get(k,0)) for k in a.keys()|b.keys())
models={};checks=[]
for spec in sorted((S/'specs').glob('[01][01][01].json')):
 key=spec.stem;model=generate(spec,S/'generated'/key);models[key]=model
 obs,cost=phase_probe(model,S/'probes'/key)
 err=error(obs,expected_assignment(key[2]=='1',0.5 if key[1]=='1' else 1))
 assert err<1e-12,(key,err)
 checks.append({'variant':key,'assignment_kernel_max_error':err,**cost})
# Paired syntactic isolation: changing each factor only changes its expected lines.
isolation=[]
for a,b in itertools.combinations(models,2):
 dif=[i for i in range(3) if a[i]!=b[i]]
 if len(dif)!=1:continue
 la=models[a].splitlines();lb=models[b].splitlines();assert len(la)==len(lb)
 changed=[x for x,y in zip(la,lb) if x!=y];factor='TDP'[dif[0]]
 assert changed
 if factor=='T':assert all('// moveTo' in x or '// idle' in x for x in changed)
 if factor=='D':assert all('// join_ProtectionTeam' in x for x in changed)
 if factor=='P':assert all(x.startswith('formula prio_ProtectionTeam_') for x in changed)
 isolation.append({'pair':[a,b],'factor':factor,'changed_lines':len(changed),'pass':True})
# Explicit one-phase travel counterfactual: Station->Fire is 11 moves; common is 9.
travel=[]
for key,required in [('011',9),('111',11)]:
 obs,cost=phase_probe(models[key],S/'probes'/('travel_'+key),phase=2,progress=8)
 exp={(0,8):0.2,((1,0) if required==9 else (0,9)):0.8}
 err=error(obs,exp);assert err<1e-12,(key,obs,exp)
 travel.append({'variant':key,'travel_kernel_max_error':err,**cost})
# Negative controls are matched against their own intended counterfactuals.
negative=[]
base=json.loads((S/'specs/111.json').read_text())
for factor in 'TDP':
 import copy
 b=copy.deepcopy(base)
 if factor=='D':b['params']['PMSG']=1
 if factor=='P':b['sourceGeometry']['positions']={k:[0,0] for k in b['map']['places']}
 if factor=='T':
  b['map']={'width':3,'height':3,'blocked':[],'places':dict(zip(b['map']['places'],[[1,0],[0,1],[2,1],[1,2]]))}
 ds=[]
 for on in (False,True):
  b['step5Factors'][factor]=on
  sp=S/'specs'/f'control_{factor}_{int(on)}.json';sp.write_text(json.dumps(b,indent=2)+'\n')
  m=generate(sp,S/'generated'/sp.stem)
  dist,cost=phase_probe(m,S/'probes'/sp.stem,phase=2 if factor=='T' else 0)
  ds.append(dist)
 err=error(*ds);assert err<1e-12,(factor,ds)
 negative.append({'factor':factor,'matched_kernel_max_error':err,'scope':'one declared phase and initial state'})
result={'status':'DEVELOPMENT_CHECKS_PASS','scope':'generated target one-phase kernels and syntactic factor isolation; no TCOF runtime or whole-application equivalence claim',
 'numeric_tolerance':1e-12,'assignment_kernels':checks,'factor_isolation':isolation,'travel_kernels':travel,'negative_controls':negative,
 'limitations':['author-defined controlled coordinate map','initial-state and absorbing-phase probe adapter','no independent supported case','no whole-horizon factorial probability results','no source runtime comparison','no XMI validation in this run']}
(R/'development_checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
