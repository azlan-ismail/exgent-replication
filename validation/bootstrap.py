"""Pinned, local-only toolchain bootstrap; no system package installation required."""
from pathlib import Path
import json,urllib.request,hashlib,subprocess,tarfile,os
ROOT=Path(__file__).resolve().parents[1];TOOLS=ROOT/'validation/tools';TOOLS.mkdir(exist_ok=True)
lock=json.loads((ROOT/'validation/dependencies.json').read_text())
for dep in lock['downloads']:
 dest=TOOLS/dep['file'];dest.parent.mkdir(parents=True,exist_ok=True)
 if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest()!=dep['sha256']:
  with urllib.request.urlopen(dep['url'],timeout=120) as r:dest.write_bytes(r.read())
 assert hashlib.sha256(dest.read_bytes()).hexdigest()==dep['sha256'],dest
prism=TOOLS/'prism-4.9-linux64-x86'
if not prism.exists():
 with tarfile.open(TOOLS/'prism.tar.gz') as t:t.extractall(TOOLS,filter='data')
subprocess.run(['sh','install.sh','silent'],cwd=prism,check=True)
tcof=TOOLS/'tcof'
if not tcof.exists():subprocess.run(['git','clone',lock['tcof_url'],str(tcof)],check=True)
subprocess.run(['git','checkout','--detach',lock['tcof_commit']],cwd=tcof,check=True)
# Recreate the TCOF-derived files this package does not redistribute.
import sys;subprocess.run([sys.executable,str(ROOT/'tools/fetch_third_party.py')],check=True)
lib=ROOT/'lib';lib.mkdir(exist_ok=True)
for p in (TOOLS/'emf').glob('*.jar'):
 dest=lib/p.name
 if not dest.exists():dest.write_bytes(p.read_bytes())
cp=os.pathsep.join(map(str,lib.glob('*.jar')))
for base in [ROOT/'exgent-v2',ROOT/'validation/corrected/exgent-v2']:
 (base/'build').mkdir(exist_ok=True)
 subprocess.run(['java','-jar',str(TOOLS/'ecj.jar'),'-17','-nowarn','-cp',cp,'-d',str(base/'build'),*map(str,(base/'src/exgent2').glob('*.java'))],check=True)
clib=ROOT/'validation/corrected/lib'
if not clib.exists():clib.symlink_to(lib,target_is_directory=True)
classes=TOOLS/'tcof-core-build';classes.mkdir(exist_ok=True)
cp=os.pathsep.join(map(str,list((TOOLS/'scala-deps').glob('*.jar'))+list((tcof/'lib').glob('*.jar'))))
sources=[p for p in (tcof/'src/main/scala/tcof').glob('*.scala') if p.name!='Utils.scala']+[tcof/'src/main/scala/tcof/traits/Trait.scala']+list((ROOT/'validation/runtime').glob('*.scala'))
subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(classes),*map(str,sources)],check=True)
config={'prism':str(prism/'bin/prism'),'runtime_classpath':cp+os.pathsep+str(classes)}
(ROOT/'validation/toolchain.json').write_text(json.dumps(config,indent=2))
print('Ready. Run python validation/run_stage1.py')
