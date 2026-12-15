from pathlib import Path
import json,csv
ROOT=Path(__file__).resolve().parents[2]
CASES=[('fire','FireBrigade','states.csv','results/reproduction/raw/dtmc_fire_free-flow_N2_aware/report.json','results/corrected/raw/fire_N2/report.json'),('home','Heater','heater_states.csv','results/original_home_resolution/report.json','results/corrected/raw/home_N2/report.json')]
rows=[]
for case,ct,observed,old,new in CASES:
 for runtime in csv.DictReader((ROOT/'validation/runtime'/observed).open()):
  b={k:v=='true' for k,v in runtime.items()}
  mapping={'(brigadeState == ProtectingMirror)':b['mirror'],'refillingAtRefuge':b.get('refuge'),'tankEmpty':b.get('empty')} if case=='fire' else {'(heaterState == HeatingMirror)':b['mirror'],'comfortable':b['comfortable'],'occupied':b['occupied'],'tooCold':b['cold']}
  target=set(runtime['states'].split(';'))
  row={'case':case,'valuation':mapping,'runtime_selected':sorted(target),'runtime_writeback':runtime['writeback']}
  for label,file in [('original',old),('corrected',new)]:
   table=json.loads((ROOT/'validation'/file).read_text())['resolution'][ct]['rows']
   match=[r for r in table if r['atoms']==mapping];assert len(match)==1
   r=match[0];var='brigadeState' if case=='fire' else 'heaterState'
   row[label+'_selected']=r['selected'];row[label+'_state_match']=set(r['selected'])==target
   row[label+'_writeback_match']=r[var]==runtime['writeback']+'Mirror'
  rows.append(row)
summary={'cases':len(rows),'original_state_matches':sum(r['original_state_match'] for r in rows),'corrected_state_matches':sum(r['corrected_state_match'] for r in rows),'original_writeback_matches':sum(r['original_writeback_match'] for r in rows),'corrected_writeback_matches':sum(r['corrected_writeback_match'] for r in rows),'rows':rows}
(ROOT/'validation/runtime/resolution_comparison.json').write_text(json.dumps(summary,indent=2))
print({k:v for k,v in summary.items() if k!='rows'})
assert summary['corrected_state_matches']==len(rows)
assert summary['corrected_writeback_matches']==len(rows)
