from pathlib import Path
import json,subprocess
S=Path(__file__).resolve().parent;cp=json.loads((S/'runtime_config.json').read_text())['classpath'];b=S/'tools/classes'
r=subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(b),str(S/'runtime/ApplicationProbe.scala')],capture_output=True,text=True);(S/'results/adapter_compile.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr);r.check_returncode()
with (S/'results/application_trace.csv').open('w') as o,(S/'results/application_wire.log').open('w') as e:
 r=subprocess.run(['java','-cp',cp,'tcof.ApplicationProbe'],stdout=o,stderr=e,timeout=180)
print('runtime exit',r.returncode);r.check_returncode()
