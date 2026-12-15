"""Execute an unchanged external TCOF example with controlled deterministic inputs."""
from pathlib import Path
import subprocess,json,os,csv,itertools,hashlib
S=Path(__file__).resolve().parent;V=S.parent
def main():
    cp=json.loads((V/'stage2/runtime_config.json').read_text())['classpath'];build=S/'external_build';build.mkdir(exist_ok=True)
    src=V/'tools/tcof/src/main/scala/example/TestScenario.scala'
    r=subprocess.run(['java','-cp',cp,'scala.tools.nsc.Main','-usejavacp','-d',str(build),str(src),str(S/'runtime/ExternalProbe.scala')],capture_output=True,text=True)
    (S/'results/external_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    with (S/'results/external_trace.csv').open('w') as o,(S/'results/external_runtime.log').open('w') as e:
        r=subprocess.run(['java','-Xmx2g','-cp',str(build)+os.pathsep+cp,'example.ExternalProbe'],stdout=o,stderr=e,timeout=180)
    r.check_returncode();rows=list(csv.DictReader((S/'results/external_trace.csv').open()));checks=[]
    for row in rows:
        nf=int(row['nfire']);na=int(row['nambulance']);good=row['history']=='success'
        costs=[list(map(int,x.split(':'))) for x in row['costs'].split(';')]
        actual=tuple(map(int,row['assignments'].split(';')))
        def feasible(a):
            if not good and any(x>=0 for x in a):return False
            if any(b>=0 and costs[i][b]<0 for i,b in enumerate(a)):return False
            return all(not any(b==j for b in a) or 1<=sum(b==j for b in a[:nf])<=3 for j in [0,1])
        score=lambda a:sum(100-costs[i][b] for i,b in enumerate(a) if b>=0)
        candidates=[a for a in itertools.product([-1,0,1],repeat=nf+na) if feasible(a)]
        best=max(map(score,candidates));ok=feasible(actual) and score(actual)==best and int(row['utility'])==best
        checks.append({'case':row['case'],'history':row['history'],'feasible_assignments':len(candidates),'optimal_utility':best,'actual_utility':int(row['utility']),'passed':ok})
    result={'subject':'upstream example.TestScenario','source_commit':'a1ac8c824545768c5f4d87919659b91625b152f1','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_modified':False,'cases':len(rows),'failed':sum(not c['passed'] for c in checks),'checks':checks,'scope':'actual multi-role multi-team solver with allDisjoint; controlled directed graph, deterministic high/low message histories, zero burnout equilibrium','translation_admitted':False,'admission_reasons':['two roles with shared utility','multiple team instances with nonvacuous allDisjoint','confidence predicate and predictive path eligibility need supplied abstractions'],'limitation':'External runtime evidence and supported-fragment boundary test; not a successful third automatically translated case or full stochastic environmental validation.'}
    (S/'results/external_checks.json').write_text(json.dumps(result,indent=2));print(result);assert len(rows)==36 and not result['failed']
if __name__=='__main__':main()
