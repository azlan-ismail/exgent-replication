"""Rebuild pinned TCOF core and reproduce the controlled selection comparison."""
from pathlib import Path
import subprocess,json,hashlib,tarfile,csv,urllib.request,sys
S=Path(__file__).resolve().parent;T=S.parents[1].parent/'step5_tools';R=S/'results'
prov=json.loads((S/'runtime/provenance.json').read_text())
up=T/'tcoef-a1ac8c824545768c5f4d87919659b91625b152f1'
# TCOF is not redistributed: download it at the pinned revision (tools/fetch_third_party.py).
if not up.exists():subprocess.run([sys.executable,str(S.parents[1]/'tools/fetch_third_party.py')],check=True)
for path,h in prov['source_hashes'].items():assert hashlib.sha256((up/path).read_bytes()).hexdigest()==h
for dep in json.loads((S/'dependencies.json').read_text())['downloads']:
 if not dep['file'].startswith('scala-deps/'):continue
 p=T/dep['file'];p.parent.mkdir(exist_ok=True)
 if not p.exists():p.write_bytes(urllib.request.urlopen(dep['url'],timeout=60).read())
 assert hashlib.sha256(p.read_bytes()).hexdigest()==dep['sha256']
build=T/'tcof-core-build';build.mkdir(exist_ok=True)
cp=':'.join(map(str,list((T/'scala-deps').glob('*.jar'))+list((up/'lib').glob('*.jar'))))+':'+str(build)
def run(cmd,name):
 r=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120)
 (R/(name+'.log')).write_text(r.stderr)
 r.check_returncode();return r.stdout
src=up/'src/main/scala/tcof'
files=[p for p in src.glob('*.scala') if p.name!='Utils.scala']+[src/'traits/Trait.scala']+list((S/'runtime').glob('*.scala'))
run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',build,*files],'source_compile')
run(['java','-jar',T/'ecj.jar','-17','-nowarn','-cp',S/'compiler/build','-d',S/'compiler/build',S/'runtime/TargetSelectionProbe.java'],'target_probe_compile')
out=[];total=0
for p in [0,1]:
 cases=S/'runtime'/f'cases_P{p}.csv'
 a=run(['java','-cp',cp,'tcof.FireSelectionProbe',cases],f'source_P{p}');(R/f'source_P{p}.csv').write_text(a)
 b=run(['java','-cp',S/'compiler/build','exgent2.TargetSelectionProbe',S/'generated'/('110' if p==0 else '111')/'model.sm',cases],f'target_P{p}');(R/f'target_P{p}.csv').write_text(b)
 source={x['id']:x['selected'] for x in csv.DictReader(a.splitlines())};target={x['id']:x['joining'] for x in csv.DictReader(b.splitlines())}
 for row in csv.DictReader(cases.open()):
  total+=1;selected={int(i) for i in source[row['id']].split(';') if i};active={i for i,v in enumerate(row['states'].split(';')) if v=='0'};joins={int(i) for i in target[row['id']].split(';') if i}
  if selected-active!=joins:out.append(row['id'])
result={'cases':total,'mismatches':len(out),'mismatch_ids':out,'scope':'controlled single-team projection, selected effects under explicit tie refinement; not full RCRS execution'}
(R/'source_target_selection.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
assert not out
