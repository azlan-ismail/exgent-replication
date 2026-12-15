from pathlib import Path
import json,hashlib,py_compile,difflib
S=Path(__file__).resolve().parent;V=S.parent;R=V.parent
read=lambda p:json.loads((S/p).read_text())
checks=read('results/runtime_checks.json');policy=read('results/policy_comparison.json');prism=read('results/gaussian_prism.json');kernel=read('results/gaussian_kernel_checks.json');target=read('results/gaussian_target_checks.json');grid=read('results/grid_target_checks.json');thermal=read('results/thermal_comparison.json');freeze=read('results/thermal_freeze.json')
assert not checks['failures'] and not grid['unsupported_transitions'];assert prism['status']=='ok' and len(prism['values'])==4
assert hashlib.sha256((S/'thermal.py').read_bytes()).hexdigest()==freeze['thermal_sha256']
for p in S.glob('*.py'):py_compile.compile(str(p),doraise=True)
prior=json.loads((V/'stage2/manifest.json').read_text());assert all(hashlib.sha256((V/'stage2'/p).read_bytes()).hexdigest()==sha for p,sha in prior.items())
baseline=json.loads((V/'package_manifest.json').read_text());base=[p for p in baseline if p.startswith(('exgent-v2/','scenarios/'))];assert all(hashlib.sha256((R/p).read_bytes()).hexdigest()==baseline[p] for p in base)
a=(R/'scenarios/SmartHomeScenario.scala').read_text();b=(S/'runtime/SmartHomeScenario.scala').read_text();diff=''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='scenarios/SmartHomeScenario.scala',tofile='validation/stage3/runtime/SmartHomeScenario.scala'));assert diff==(S/'SmartHome_integration.patch').read_text()
x=next(x for x in thermal if x['N']==2 and x['sigma']==.4 and x['DT']==1)
comparison=[]
for p,val in zip(['SH1','SH2','SH3','SH4'],prism['values']):
 mc=x['results'][p];comparison.append({'property':p,'prism':val,'simulation':mc['discrete'],'inside_nominal95_interval':abs(val-mc['discrete'])<=1.96*mc['discrete_se']+1e-12})
assert all(x['inside_nominal95_interval'] for x in comparison)
summary={'date':'2026-11-03','stage':3,'runtime_periods':checks['controlled_periods']+checks['closed_loop_periods']+checks['followup_grid_periods'],'runtime_oracle_checks':sum(checks['checks'].values()),'runtime_failures':0,'continuous_runs_with_identical_canonical_paths':policy['identical_full_paths'],'continuous_runs_total':policy['runs'],'gaussian_kernel':kernel,'generated_target':target,'prism':prism,'prism_simulation_comparison':comparison,'thermal_configurations':len(thermal),'baseline_files_unchanged':len(base),'stage2_files_unchanged':len(prior),'gate_status':'Executable integration and restricted discrete checks pass; general policy preservation and continuous threshold-property error bounds remain open'}
(S/'summary.json').write_text(json.dumps(summary,indent=2))
provenance={'repo_baseline':'cb99d5f1f4f67fc77ae5473cb2dfc8559108c045','tcof_commit':'a1ac8c824545768c5f4d87919659b91625b152f1','original_source_sha256':hashlib.sha256((R/'scenarios/SmartHomeScenario.scala').read_bytes()).hexdigest(),'repaired_source_sha256':hashlib.sha256((S/'runtime/SmartHomeScenario.scala').read_bytes()).hexdigest(),'ports_window_primary':1,'ports_window_sensitivity':3,'compatibility':'Stage1 Scala2.12.20/Java17 build with Utils String.lines pretty-printing disambiguation; source solver unmodified','gaussian_backend_general_translation':False}
(S/'provenance.json').write_text(json.dumps(provenance,indent=2))
files=[p for p in S.rglob('*') if p.is_file() and not any(x in ['build','__pycache__'] for x in p.relative_to(S).parts) and p.name!='manifest.json']
(S/'manifest.json').write_text(json.dumps({str(p.relative_to(S)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},indent=2));print(json.dumps(summary,indent=2))
