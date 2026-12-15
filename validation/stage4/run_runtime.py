from pathlib import Path
import subprocess,json,os
S=Path(__file__).resolve().parent;V=S.parent

def main():
 cp=json.loads((V/'stage2/runtime_config.json').read_text())['classpath'];b=S/'build';b.mkdir(exist_ok=True)
 sources=[S/'runtime'/n for n in ['SmartHomeScenario.scala','SmartHomePorts.scala','HomeProbe.scala']]
 r=subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(b),*map(str,sources)],capture_output=True,text=True)
 (S/'results/compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 for mode in ['controlled','closed_loop','grid']:
  r=subprocess.run(['java','-Xmx2g','-cp',str(b)+os.pathsep+cp,'smarthome.scenario.HomeProbe',str(S/f'{mode}_inputs.csv'),mode]+(['1'] if mode=='grid' else []),capture_output=True,text=True,timeout=240)
  (S/f'results/{mode}_runtime.log').write_text(r.stderr);r.check_returncode()
  assert r.stdout.startswith('case,period,window,') and len(r.stdout.splitlines())==len((S/f'{mode}_inputs.csv').read_text().splitlines()),'Incomplete runtime output: '+mode
  (S/f'results/{mode}_trace.csv').write_text(r.stdout)
  print(mode,'completed',flush=True)
if __name__=='__main__':main()
