from pathlib import Path
import subprocess,json,os
S=Path(__file__).resolve().parent;V=S.parent;cp=json.loads((V/'stage2/runtime_config.json').read_text())['classpath'];b=S/'build';b.mkdir(exist_ok=True)
r=subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(b),*map(str,(S/'runtime').glob('*.scala'))],capture_output=True,text=True)
(S/'results/compile.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr);r.check_returncode()
for mode in ['controlled','closed_loop','grid']:
 with (S/f'results/{mode}_trace.csv').open('w') as o,(S/f'results/{mode}_runtime.log').open('w') as e:
  r=subprocess.run(['java','-Xmx2g','-cp',str(b)+os.pathsep+cp,'smarthome.scenario.HomeProbe',str(S/f'{mode}_inputs.csv'),mode]+(['1'] if mode=='grid' else []),stdout=o,stderr=e,timeout=240)
 r.check_returncode();print(mode,'completed',flush=True)
