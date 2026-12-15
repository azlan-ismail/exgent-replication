from pathlib import Path
import json,hashlib,math,py_compile
S=Path(__file__).resolve().parent;V=S.parent;ROOT=V.parent
load=lambda p:json.loads((S/'results'/p).read_text())
k=load('kernel/summary.json');r=load('runtime_summary.json');obs=load('observations.json');home=load('home_diagnosis.json');held=load('heldout.json');retry=load('n4_explicit_retry.json')
assert k['mismatch_count']==0 and not r['failures']
assert load('source_provenance.json')['original_application_matches_repository_ignoring_trailing_whitespace']
freeze=load('heldout_freeze.json');assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==sha for p,sha in freeze['files'].items())
# Stage 1 baseline source fingerprints remain unchanged.
manifest=json.loads((V/'package_manifest.json').read_text());baseline=[p for p in manifest if p.startswith(('exgent-v2/','scenarios/'))]
assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==manifest[p] for p in baseline)
for p in S.glob('*.py'):py_compile.compile(str(p),doraise=True)
comparison=[]
for x in held:
 pr=retry if x['N']==4 and x['DT']==1.5 else x['prism']
 for prop,val in zip(['SH1','SH2','SH3','SH4'],pr['results']):
  mc=x['monte_carlo'][prop];comparison.append({'N':x['N'],'DT':x['DT'],'property':prop,'model':val,**mc,'inside_nominal_95ci':mc['ci_low']<=val<=mc['ci_high']})
summary={'stage':'2','date':'2026-11-03','discrete_kernel':k,'runtime':{key:r[key] for key in ['application_cases','periods','assertions','failures','wire_roundtrips']},'heldout_configurations':len(held),'heldout_property_comparisons':len(comparison),'inside_nominal_95ci':sum(c['inside_nominal_95ci'] for c in comparison),'observations':obs,'baseline_files_unchanged':len(baseline),'heldout_implementation_hashes_unchanged':True,'source_runtime_gate':'partial: controlled ProtectScenario passes; SmartHome source is not executable unchanged; full physical equivalence unproved'}
(S/'summary.json').write_text(json.dumps(summary,indent=2));(S/'results/heldout_comparison.json').write_text(json.dumps(comparison,indent=2));print(json.dumps(summary,indent=2))
export_hashes={str(p.relative_to(S)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (S/'results').rglob('*') if p.suffix in ['.sta','.tra']}
(S/'results/kernel_export_hashes.json').write_text(json.dumps(export_hashes,indent=2))
# Package manifest deliberately excludes tool downloads and machine-local configuration.
files=[p for p in S.rglob('*') if p.is_file() and not any(x in ['tools','__pycache__'] for x in p.relative_to(S).parts) and p.name not in ['runtime_config.json','manifest.json'] and p.suffix not in ['.sta','.tra']]
(S/'manifest.json').write_text(json.dumps({str(p.relative_to(S)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},indent=2))
