"""Experimental Gaussian thermal backend layered on the tested ExGenT control target.
Not a general automatic translation of arbitrary continuous Scala programs.
"""
from pathlib import Path
import json,subprocess,os,re,sys,math
import numpy as np
from thermal import gaussian_row
S=Path(__file__).resolve().parent;V=S.parent;R=V.parent;out=S/'results/gaussian_model';out.mkdir(exist_ok=True)
cp=str(R/'lib/*')+os.pathsep+str(V/'corrected/exgent-v2/build')
cmd=['java','-cp',cp,'exgent2.Main','--spec',str(V/'corrected/exgent-v2/specs/smarthome.json'),'--target','dtmc','--out',str(out)]
for k,v in {'N':2,'TMIN':6,'DT':1,'LT':30,'SIGMA':.4}.items():cmd+=['--set',f'{k}={v}']
r=subprocess.run(cmd,capture_output=True,text=True);(out/'exgent.log').write_text(r.stdout+r.stderr);r.check_returncode()
p=out/'model.sm';p.rename(out/'exgent_control_baseline.sm');text=(out/'exgent_control_baseline.sm').read_text()
# Predicates must use grid POINTS, not the previous interval upper bound.
for i in [1,2]:
 text=re.sub(r'formula tooCold_'+str(i)+r' = .*?;',f'formula tooCold_{i} = (6 + temp_{i} < 18);',text)
 parts=[f'module Heater_{i}_temp',f'  temp_{i} : [0..30] init 10;']
 for q in range(31):
  for mode,power in enumerate([1,.5,0]):
   row=gaussian_row(6+q,power,1,.4);row[int(np.argmax(row))]+=1-float(row.sum())
   terms=[f'{prob:.17g} : (temp_{i}\'={j})' for j,prob in enumerate(row) if prob>0]
   parts.append(f'  [step] ph=2 & temp_{i}={q} & heaterState_{i}={mode} -> '+ ' + '.join(terms)+';')
 parts+=['  [step] ph!=2 -> 1 : true;','endmodule']
 text=re.sub(r'module Heater_'+str(i)+r'_temp\b.*?endmodule','\n'.join(parts),text,flags=re.S)
text='// Stage 3 experimental point-grid Gaussian thermal backend; explicit stable-ID policy.\n'+text
p.write_text(text)
(out/'model.props').write_text('P=? [ F<=72 (ph=2 & "over_budget") ]\nR{"energy"}=? [ C<=72 ]\nR{"discomfort"}=? [ C<=72 ]\nP=? [ F<=24 (ph=0 & "all_comfortable") ]\n')
(out/'backend_contract.json').write_text(json.dumps({'N':2,'DT':1,'sigma':.4,'bounds':[6,36],'thermal':'integrated Gaussian mass over nearest-point cells with clipped tails','control':'ExGenT Stage1 corrected StateOr target, original SmartHome extraction/specification','predicate_change':'point-temperature tooCold <18','traceability':'Original ExGenT report/XMI describes control baseline BEFORE Gaussian backend; it is not a validated XMI representation of this replacement','claims_general_automatic_translation':False},indent=2))
P=json.loads((V/'toolchain.json').read_text())['prism']
import time
start=time.monotonic()
try:
 r=subprocess.run([P,'-javamaxmem','3g',str(p),str(out/'model.props'),'-explicit'],capture_output=True,text=True,timeout=180)
 log=r.stdout+r.stderr;status='ok' if r.returncode==0 and len(re.findall(r'Result:',log))==4 else 'error'
except subprocess.TimeoutExpired as e:
 log=(e.stdout or b'').decode() if isinstance(e.stdout,bytes) else e.stdout or '';status='timeout'
(out/'prism.log').write_text(log);vals=[float(x) for x in re.findall(r'Result: ([\d.eE+-]+)',log)]
(S/'results/gaussian_prism.json').write_text(json.dumps({'status':status,'wall_s':time.monotonic()-start,'values':vals,'states':re.findall(r'States:\s+(\d+)',log),'transitions':re.findall(r'Transitions:\s+(\d+)',log)},indent=2));print(status,vals,flush=True)
