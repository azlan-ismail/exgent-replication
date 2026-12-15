"""Generate the restricted experimental home target with explicit observation boundaries.
Run from repository root; baseline and Stage 1 code remain unchanged.
"""
from pathlib import Path
import argparse,subprocess,json,sys,os
from contract import validate
S=Path(__file__).resolve().parent;V=S.parent;ROOT=V.parent
PROPERTIES='''// Stage 2 observation contract: one source period = three target steps.
// SH1: activity AFTER component resolution, before environmental actuation.
P=? [ F<=72 (ph=2 & "over_budget") ]
R{"energy"}=? [ C<=72 ]
R{"discomfort"}=? [ C<=72 ]
// SH4: comfort at completed environmental updates.
P=? [ F<=24 (ph=0 & "all_comfortable") ]
'''
def generate(out,n=3,dt=1.5):
 c=json.loads((S/'contract.json').read_text());errors=validate(c)
 if errors:raise ValueError(errors)
 if n<1 or dt not in [3.,1.5,.75]:raise ValueError('Admitted grid: N>=1 and DT in {3,1.5,0.75}; timeout/resource limits still apply')
 out=Path(out).resolve();cp=str(ROOT/'lib/*')+os.pathsep+str(V/'corrected/exgent-v2/build')
 cmd=['java','-cp',cp,'exgent2.Main','--spec',str(V/'corrected/exgent-v2/specs/smarthome.json'),'--target','dtmc','--out',str(out)]
 for k,v in {'N':n,'TMIN':12,'DT':dt,'LT':round(15/dt)}.items():cmd+=['--set',f'{k}={v}']
 subprocess.run(cmd,cwd=ROOT,check=True)
 (out/'model.props').write_text(PROPERTIES);(out/'stage2_contract.json').write_text(json.dumps(c,indent=2))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--out',required=True);a.add_argument('--N',type=int,default=3);a.add_argument('--DT',type=float,default=1.5);o=a.parse_args();generate(o.out,o.N,o.DT)
