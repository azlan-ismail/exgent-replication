from pathlib import Path
import json,subprocess,hashlib
S=Path(__file__).resolve().parent;V=S.parent;R=V.parent;cp=json.loads((S/'runtime_config.json').read_text())['classpath']
r=subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(S/'tools/classes'),str(R/'scenarios/SmartHomeScenario.scala')],capture_output=True,text=True,timeout=120)
(S/'results/smarthome_source_compile.log').write_text(r.stdout+r.stderr)
(S/'results/smarthome_source_compile.json').write_text(json.dumps({'returncode':r.returncode,'claim':'Unmodified study-authored SmartHome compilation against pinned TCOF; no missing APIs silently substituted.'},indent=2))
p=V/'tools/tcof/src/main/scala/rcrs/scenario/ProtectScenario.scala';assert p.read_bytes().rstrip()==(R/'scenarios/ProtectScenario.scala').read_bytes().rstrip()
(S/'results/source_provenance.json').write_text(json.dumps({'tcof_commit':'a1ac8c824545768c5f4d87919659b91625b152f1','original_application_matches_repository_ignoring_trailing_whitespace':True,'upstream_application_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'adapter_sha256':hashlib.sha256((S/'runtime/ApplicationProbe.scala').read_bytes()).hexdigest(),'compatibility':'Scala 2.12.20, Java17; Stage1 Utils String.lines disambiguation only; original scenario/solver/codec unmodified'},indent=2))
print('SmartHome source compile return code:',r.returncode,'(recorded, not treated as a passing source-runtime gate)')
