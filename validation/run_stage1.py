"""Execute reproducible Stage 1 checks. Requires bootstrap.py and numpy."""
from pathlib import Path
import os,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];V=ROOT/'validation';cfg=json.loads((V/'toolchain.json').read_text());env=dict(os.environ,PRISM=cfg['prism'],OPENBLAS_NUM_THREADS='1')
def run(script):subprocess.run([sys.executable,str(V/script)],cwd=ROOT,env=env,check=True)
cp=cfg['runtime_classpath']
with (V/'runtime/observed.csv').open('w') as f:subprocess.run(['java','-cp',cp,'tcof.CoreProbe',str(V/'runtime/inputs.csv')],stdout=f,check=True)
with (V/'runtime/states.csv').open('w') as f, (V/'runtime/order.log').open('w') as e:subprocess.run(['java','-cp',cp,'tcof.StateProbe',str(V/'runtime/heater_states.csv')],stdout=f,stderr=e,check=True)
run('runtime/check_oracle.py')
run('run_baseline_bounded.py')
run('run_selection_micro.py')
run('run_corrected.py')
# Report-only original home extraction, needed for the state comparison.
subprocess.run(['java','-cp',str(ROOT/'lib/*')+os.pathsep+str(ROOT/'exgent-v2/build'),'exgent2.Main','--spec',str(ROOT/'exgent-v2/specs/smarthome.json'),'--target','dtmc','--set','N=2','--out',str(V/'results/original_home_resolution')],check=True)
run('runtime/compare_resolution.py')

run('summarise.py')
