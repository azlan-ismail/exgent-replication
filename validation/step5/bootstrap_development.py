"""Fetch checksum-pinned development dependencies and compile the generator."""
from pathlib import Path
import json,hashlib,urllib.request,tarfile,subprocess
S=Path(__file__).resolve().parent; ROOT=S.parents[1]; T=ROOT.parent/'step5_tools'
T.mkdir(exist_ok=True)
for d in json.loads((S/'dependencies.json').read_text())['downloads']:
 if d['file'].startswith('scala-deps/'):continue
 p=T/d['file'];p.parent.mkdir(parents=True,exist_ok=True)
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=d['sha256']:
  data=urllib.request.urlopen(d['url'],timeout=60).read()
  assert hashlib.sha256(data).hexdigest()==d['sha256'],d['file'];p.write_bytes(data)
prism=T/'prism-4.9-linux64-x86'
if not prism.exists():
 with tarfile.open(T/'prism.tar.gz') as t:t.extractall(T,filter='data')
subprocess.run(['sh','install.sh','silent'],cwd=prism,check=True)
cp=':'.join(map(str,(T/'emf').glob('*.jar')))
for base in (S/'compiler',ROOT/'validation/corrected/exgent-v2'):
 (base/'build').mkdir(exist_ok=True)
 r=subprocess.run(['java','-jar',str(T/'ecj.jar'),'-17','-nowarn','-cp',cp,'-d',str(base/'build'),*map(str,(base/'src/exgent2').glob('*.java'))],capture_output=True,text=True)
 (base/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
print('Java generator and PRISM ready. TCOF runtime is not bootstrapped by this script.')
