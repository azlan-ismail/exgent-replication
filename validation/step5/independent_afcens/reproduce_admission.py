#!/usr/bin/env python3
"""Reproduce the rejected AFCEns admission diagnostic; never validate its target."""
import hashlib, json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
STEP = HERE.parent
protocol = json.loads((HERE / 'admission_protocol.json').read_text())
for name, expected in protocol['compiler_sha256'].items():
    assert hashlib.sha256((STEP / 'compiler/src/exgent2' / name).read_bytes()).hexdigest() == expected, name
# AFCEns is not redistributed: download it at the pinned revision (tools/fetch_third_party.py).
UPSTREAM = STEP.parents[2] / 'step5_tools/afcens-44ec32c8b30bb7144edad1f1e90cc01b194459af'
if not UPSTREAM.exists():
    subprocess.run([sys.executable, str(STEP.parents[1] / 'tools/fetch_third_party.py')], check=True)
# bootstrap_development.py supplies compiled classes. This test deliberately has
# no environment dynamics: source-language incompatibility precedes abstraction.
with tempfile.TemporaryDirectory(prefix='afcens-admission-') as tmp:
    tmp = pathlib.Path(tmp)
    source = UPSTREAM / 'simulator/src/main/scala/afcens/afccase/Scenario.scala'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == protocol['source_sha256']
    spec = json.loads((HERE / 'diagnostic_spec.json').read_text())
    spec['source'] = str(source)
    (tmp / 'spec.json').write_text(json.dumps(spec))
    result = subprocess.run(['java', '-cp', str(STEP / 'compiler/build'), 'exgent2.Main',
        '--spec', str(tmp / 'spec.json'), '--mode', 'aware', '--encoding', 'product',
        '--target', 'dtmc', '--no-xmi', '--out', str(tmp / 'out')],
        capture_output=True, text=True, timeout=30)
    report = json.loads((tmp / 'out/report.json').read_text())
    assert result.returncode == 2, result
    assert 'no `extends Model` class found' in report['errors']
    components = [c for c in report['coverage'] if c['construct'] == 'Component']
    ensembles = [c for c in report['coverage'] if c['construct'] == 'Ensemble']
    assert len(components) == 4 and all(c['status'] == 'initiator' for c in components)
    assert len(ensembles) == 5 and all(c['status'] == 'no-behaviour' for c in ensembles)
    assert report['targetSize']['traceLinks'] == 0
    print(json.dumps({'admission':'REJECTED', 'exit_code':result.returncode,
        'stateful_components_extracted':0, 'behavioural_ensembles_extracted':0,
        'reference_or_property_evaluation_performed':False}, indent=2))
