"""Assert scientific gates and prior evidence integrity, then fingerprint this release."""
from pathlib import Path
import json,hashlib,py_compile,difflib
S=Path(__file__).resolve().parent;V=S.parent;R=V.parent
def read(name):return json.loads((S/name).read_text())
def main():
    rt=read('results/runtime_checks.json');policy=read('results/policy_comparison.json');mdp=read('results/tie_mdp.json');target=read('results/target_checks.json');external=read('results/external_checks.json');sensitivity=read('results/sensitivity_summary.json');independent=read('results/sensitivity_checks.json');freeze=read('results/sensitivity_freeze.json')
    assert not rt['failures'] and rt['membership_identity_differences_from_stable_policy']==0
    assert policy['identical_full_paths']==policy['runs']==200
    assert mdp['prism_status']=='ok' and mdp['max_prism_difference']<1e-8
    assert not target['failures'] and all(target['inside_mdp_bounds'])
    assert external['cases']==36 and external['failed']==0 and not external['translation_admitted']
    assert sensitivity['grid_configurations']==243 and independent['configurations']==324 and independent['max_difference']==0
    assert hashlib.sha256((S/'run_sensitivity.py').read_bytes()).hexdigest()==freeze['script_sha256']
    assert hashlib.sha256((S/'PROTOCOL.json').read_bytes()).hexdigest()==freeze['protocol_sha256']
    integrity={}
    for stage in ['stage2','stage3']:
        manifest=json.loads((V/stage/'manifest.json').read_text())
        for name,sha in manifest.items():assert hashlib.sha256((V/stage/name).read_bytes()).hexdigest()==sha,(stage,name)
        integrity[stage]=len(manifest)
    old=json.loads((V/'package_manifest.json').read_text());source=[p for p in old if p.startswith(('exgent-v2/','scenarios/'))]
    for name in source:assert hashlib.sha256((R/name).read_bytes()).hexdigest()==old[name],name
    integrity['original_source_files']=len(source)
    for p in S.glob('*.py'):py_compile.compile(str(p),doraise=True)
    original=(V/'stage3/runtime/SmartHomeScenario.scala').read_text();modified=(S/'runtime/SmartHomeScenario.scala').read_text()
    (S/'SmartHome_policy.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),modified.splitlines(True),fromfile='stage3/runtime/SmartHomeScenario.scala',tofile='stage4/runtime/SmartHomeScenario.scala')))
    summary={'version':'4.0.0','base_commit':'71cc64fda85c9ee4cfd97dce6f9a04ff2eedaa56','runtime_checks':sum(rt['checks'].values()),'runtime_periods':10016,'policy_identical_paths':200,'nonunique_primary_optima_checked':rt['nonunique_optima'],'mdp':mdp,'target':target,'external_cases':36,'external_translation_admitted':False,'sensitivity':{k:v for k,v in sensitivity.items() if k!='worst_SH4'},'independent_simulation_checks':independent,'prior_integrity':integrity,'closed_gates':['explicit policy refinement in tested runtime','bounded optimal-tie reference and target inclusion','frozen approximation sensitivity with independent implementation check','external controlled runtime and documented scope boundary'],'open_gates':['third independently developed successfully translated application','sound static source admission and verified extractor','general ExGenT MDP backend','continuous feedback threshold-property error guarantee']}
    (S/'summary.json').write_text(json.dumps(summary,indent=2))
    excludes={'build','external_build','__pycache__'}
    files=[p for p in S.rglob('*') if p.is_file() and not any(part in excludes for part in p.relative_to(S).parts) and p.name!='manifest.json']
    (S/'manifest.json').write_text(json.dumps({str(p.relative_to(S)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},indent=2))
    print('Stage4 evidence gates passed; broader claims remain open. Files:',len(files))
if __name__=='__main__':main()
