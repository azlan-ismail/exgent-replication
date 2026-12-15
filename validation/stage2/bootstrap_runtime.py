from pathlib import Path
import urllib.request,hashlib,json,subprocess,os
V=Path(__file__).resolve().parents[1];S=V/'stage2';T=V/'tools';D=S/'tools';D.mkdir(exist_ok=True)
coords=[('de.ummels','scala-prioritymap_2.12','1.0.0'),('org.apache.commons','commons-math3','3.6.1'),('org.apache.logging.log4j','log4j-api','2.7'),('org.apache.logging.log4j','log4j-core','2.7'),('org.apache.logging.log4j','log4j-1.2-api','2.7'),('org.uncommons.maths','uncommons-maths','1.2.2a'),('trove','trove','1.0.2'),('org.scodec','scodec-core_2.12','1.10.3'),('org.scodec','scodec-bits_2.12','1.1.2'),('com.chuusai','shapeless_2.12','2.3.2')]
old_lock={x["file"]:x["sha256"] for x in json.loads((S/"dependencies.json").read_text())} if (S/"dependencies.json").exists() else {}
lock=[]
for g,a,v in coords:
 url=f'https://repo.maven.apache.org/maven2/{g.replace(".","/")}/{a}/{v}/{a}-{v}.jar';p=D/f'{a}-{v}.jar'
 if not p.exists():p.write_bytes(urllib.request.urlopen(url).read())
 if p.name in old_lock:assert hashlib.sha256(p.read_bytes()).hexdigest()==old_lock[p.name], 'Dependency checksum mismatch: '+p.name
 lock.append({'url':url,'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(S/'dependencies.json').write_text(json.dumps(lock,indent=2))
cp=json.loads((V/'toolchain.json').read_text())['runtime_classpath']+':'+':'.join(map(str,D.glob('*.jar')))
b=D/'classes';b.mkdir(exist_ok=True)
src=T/'tcof/src/main'
# Compile original dependency closure, excluding unrelated example applications.
sources=list((src/'scala/tcof/traits').rglob('*.scala'))+list((src/'scala/rcrs').rglob('*.scala'))
sources=[p for p in sources if p.name!='Main.scala']
java=list((src/'java').rglob('*.java'))
# Scala joint compilation resolves Java symbols; ECJ emits the Java classes afterwards.
cmd=['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(b),*map(str,sources+java)]
r=subprocess.run(cmd,text=True,capture_output=True);(S/'results/runtime_compile.log').write_text(r.stdout+r.stderr)
print(r.stdout+r.stderr);r.check_returncode()
if java:
 r=subprocess.run(['java','-jar',str(T/'ecj.jar'),'-8','-nowarn','-cp',cp+':'+str(b),'-d',str(b),*map(str,java)],text=True,capture_output=True);(S/'results/runtime_java_compile.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr);r.check_returncode()
(S/'runtime_config.json').write_text(json.dumps({'classpath':str(b)+':'+cp},indent=2))
