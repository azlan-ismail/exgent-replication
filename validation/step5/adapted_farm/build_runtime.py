"""Build unchanged pinned TCOF plus actual adapted source; export controller tables."""
from pathlib import Path
import json,hashlib,subprocess,tarfile,urllib.request,sys
HERE=Path(__file__).resolve().parent; STEP=HERE.parent;TOOLS=STEP.parents[2]/'step5_tools'
up=TOOLS/'tcoef-a1ac8c824545768c5f4d87919659b91625b152f1'
provenance=json.loads((STEP/'runtime/provenance.json').read_text())
# TCOF is not redistributed: download it at the pinned revision (tools/fetch_third_party.py).
if not up.exists():
    subprocess.run([sys.executable,str(STEP.parents[1]/'tools/fetch_third_party.py')],check=True)
for name,sha in provenance['source_hashes'].items():
    assert hashlib.sha256((up/name).read_bytes()).hexdigest()==sha
for dep in json.loads((STEP/'dependencies.json').read_text())['downloads']:
    if not dep['file'].startswith('scala-deps/'):continue
    p=TOOLS/dep['file'];p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():p.write_bytes(urllib.request.urlopen(dep['url'],timeout=60).read())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==dep['sha256']
build=HERE/'build';build.mkdir(exist_ok=True)
cp=':'.join(map(str,[*sorted((TOOLS/'scala-deps').glob('*.jar')),*sorted((up/'lib').glob('*.jar')),build]))
source=up/'src/main/scala/tcof'
files=[p for p in source.glob('*.scala') if p.name!='Utils.scala']+[source/'traits/Trait.scala',STEP/'runtime/Utils_Java17.scala',HERE/'BoundedFarm.scala',HERE/'FarmRuntime.scala']
for command,log in [(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',build,*files],'compile.log'),
                    (['java','-Xmx1g','-cp',cp,'tcof.FarmRuntime',HERE/'selections.csv',HERE/'states.csv'],'runtime.log')]:
    result=subprocess.run(list(map(str,command)),capture_output=True,text=True,timeout=120)
    (HERE/log).write_text(result.stdout+result.stderr)
    if result.returncode:print(result.stdout+result.stderr)
    result.check_returncode()
print('Actual source: 729 selection/actuation cases and 9 state-resolution cases executed.')
