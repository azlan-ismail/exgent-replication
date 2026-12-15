"""Independent formula check of generated Gaussian commands, without rerunning PRISM."""
from pathlib import Path
import re,json,math
S=Path(__file__).resolve().parent;txt=(S/'results/gaussian_model/model.sm').read_text();rows=0;maxerr=0.;maxmass=0.
for i in [1,2]:
 block=re.search(r'module Heater_'+str(i)+r'_temp\b(.*?)endmodule',txt,re.S)[1]
 for q,mode,rhs in re.findall(r'\[step\] ph=2 & temp_'+str(i)+r'=(\d+) & heaterState_'+str(i)+r'=(\d+) -> (.*?);',block):
  q=int(q);mode=int(mode);probs={int(j):float(p) for p,j in re.findall(r"([0-9.eE+-]+) : \(temp_"+str(i)+r"'=(\d+)\)",rhs)};mean=6+q-.08*(6+q-5)+2.5*[1,.5,0][mode]
  for j in range(31):
   a=-math.inf if j==0 else 6+j-.5;b=math.inf if j==30 else 6+j+.5
   expected=.5*(math.erf((b-mean)/(.4*math.sqrt(2)))-math.erf((a-mean)/(.4*math.sqrt(2))))
   maxerr=max(maxerr,abs(probs.get(j,0)-expected))
  maxmass=max(maxmass,abs(sum(probs.values())-1));rows+=1
assert rows==186 and maxerr<1e-12 and maxmass<1e-12
out={'generated_rows':rows,'max_cdf_difference':maxerr,'max_mass_error':maxmass,'scope':'Every Gaussian thermal command; not exhaustive global reachability checking'}
(S/'results/gaussian_target_checks.json').write_text(json.dumps(out,indent=2));print(out)
