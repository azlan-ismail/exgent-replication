"""Summarise executed evidence; missing runs are reported, never filled from paper CSVs."""
from pathlib import Path
import csv,json,math,datetime
ROOT=Path(__file__).resolve().parents[1];V=ROOT/'validation';R=V/'results/reproduction'
res=json.loads((V/'runtime/resolution_comparison.json').read_text());oracle=json.loads((V/'runtime/oracle_summary.json').read_text());micro=json.loads((V/'results/selection_micro/summary.json').read_text())
enc=list(csv.DictReader((R/'encodings.csv').open()))
base=list(csv.DictReader((ROOT/'exgent-v2/experiments/results/dtmc.csv').open()))
rows=list(csv.DictReader((R/'resumed_dtmc.csv').open())) if (R/'resumed_dtmc.csv').exists() else []
retry=json.loads((R/'sparse_retry.json').read_text()) if (R/'sparse_retry.json').exists() else {'status':'not completed'}
# Completed individual property results remain valid even if a later property timed out.
for i,val in enumerate(retry.get('results',[]),1):
 rows.append({'case':'fire','regime':'free-flow','N':'3','mode':'aware','property':f'FB{i}','model':val,'states':retry['states']})
remaining=json.loads((R/'remaining_retry.json').read_text()) if (R/'remaining_retry.json').exists() else {}
if len(retry.get('results',[]))==2:
 for pid,val in zip(remaining.get('property_ids',[]),remaining.get('results',[])):
  rows.append({'case':'fire','regime':'free-flow','N':'3','mode':'aware','property':pid,'model':val,'states':remaining['states']})
key=lambda r:(r['case'],r['regime'],str(r['N']),r['mode'],r['property'])
lookup={key(r):r for r in base};matches=[]
for r in rows:
 old=lookup[key(r)];matches.append({'key':key(r),'original_value':float(old['ctmc']),'rerun_value':float(r['model']),'abs_delta':abs(float(old['ctmc'])-float(r['model'])),'states_match':int(old['states'])==int(r['states'])})
summary={'date':'2026-11-03','runtime_selection_cases':oracle['runtime_cases'],'runtime_selection_pass':oracle['runtime_oracle_pass'],'top_M_counterexamples':oracle['top_M_nonoptimal_cases'],'state_cases':res['cases'],'original_state_match':res['original_state_matches'],'corrected_state_match':res['corrected_state_matches'],'original_writeback_match':res['original_writeback_matches'],'corrected_writeback_match':res['corrected_writeback_matches'],'one_step_configurations':micro['configurations'],'one_step_all_pass':micro['all_pass'],'product_counting_max_difference':max(float(x['max_abs_diff']) for x in enc),'dtmc_values_reproduced':len(matches),'expected_dtmc_values':len(base),'max_delta_from_committed_values':max((x['abs_delta'] for x in matches),default=None),'all_reproduced_state_counts_match':all(x['states_match'] for x in matches),'large_model_retry_status':retry.get('status'),'remaining_retry_status':remaining.get('status'),'large_model_all_properties_completed':len(retry.get('results',[]))==5 or (len(retry.get('results',[]))==2 and len(remaining.get('results',[]))==3 and remaining.get('status')=='ok'),'comparisons':matches}
ce=list(csv.DictReader((V/'results/corrected/encodings.csv').open())) if (V/'results/corrected/encodings.csv').exists() else []
summary['corrected_product_counting_max_difference']=max((float(x['max_abs_diff']) for x in ce),default=None)
(V/'summary.json').write_text(json.dumps(summary,indent=2));print({k:v for k,v in summary.items() if k!='comparisons'})
