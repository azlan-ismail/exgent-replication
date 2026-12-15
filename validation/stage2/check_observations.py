from pathlib import Path
import json,subprocess,re
S=Path(__file__).resolve().parent;V=S.parent;prism=json.loads((V/'toolchain.json').read_text())['prism'];rows=[]
for n in [2,3]:
 model=V/f'results/corrected/raw/home_N{n}/model.sm';p=S/f'results/home_N{n}_observations.props'
 p.write_text('P=? [ F<=72 "over_budget" ]\nP=? [ F<=72 (ph=2 & "over_budget") ]\nR{"energy"}=? [ C<=72 ]\nR{"discomfort"}=? [ C<=72 ]\nP=? [ F<=24 (ph=0 & "all_comfortable") ]\n')
 r=subprocess.run([prism,str(model),str(p),'-explicit'],capture_output=True,text=True,timeout=180);(S/f'results/home_N{n}_observations.log').write_text(r.stdout+r.stderr);r.check_returncode()
 vals=[float(x) for x in re.findall(r'Result: ([0-9.eE+-]+)',r.stdout)];assert len(vals)==5
 rows.append({'N':n,'properties':['SH1_all_phases','SH1_after_resolution','SH2','SH3','SH4_after_environment'],'values':vals});print(rows[-1],flush=True)
(S/'results/observations.json').write_text(json.dumps(rows,indent=2))
