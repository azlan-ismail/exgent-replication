"""Frozen, bounded adapted-case evaluation. Preserves logs; refuses overwrites."""
from pathlib import Path
import hashlib,json,subprocess,time,re,sys
from reference import tables,build,compare_target

HERE=Path(__file__).resolve().parent; STEP=HERE.parent
TOOLS=STEP.parents[2]/'step5_tools'
OUT=HERE/'evaluation_v2'
# Resume only completed successful command logs; preserve their results.
protocol=json.loads((HERE/'protocol_v3.json').read_text())
for path,h in protocol['input_sha256'].items():
    assert hashlib.sha256((HERE/path).read_bytes()).hexdigest()==h,path
OUT.mkdir(exist_ok=True); selected,resolved=tables(HERE)
results=[]
for name,overrides in protocol['variants'].items():
    folder=OUT/name;folder.mkdir(exist_ok=True)
    spec=json.loads((HERE/'farm.json').read_text());spec['source']='../../BoundedFarm.scala';spec['params'].update(overrides)
    (folder/'spec.json').write_text(json.dumps(spec,indent=2)+'\n')
    def execute(command,label,timeout):
        prior=folder/(label+'_execution.json')
        if prior.exists():
            assert json.loads(prior.read_text())['exit_code']==0
            return
        start=time.monotonic()
        try:
            r=subprocess.run(list(map(str,command)),capture_output=True,text=True,timeout=timeout)
            (folder/(label+'.log')).write_text(r.stdout+r.stderr)
            (folder/(label+'_execution.json')).write_text(json.dumps({'exit_code':r.returncode,'elapsed_seconds':time.monotonic()-start,'command':list(map(str,command))},indent=2)+'\n')
            r.check_returncode()
        except subprocess.TimeoutExpired as e:
            (folder/(label+'_failure.json')).write_text(json.dumps({'status':'timeout','timeout_seconds':timeout},indent=2))
            raise
    execute(['java','-cp',STEP/'compiler/build','exgent2.Main','--spec',folder/'spec.json','--mode','aware','--encoding','product','--target','dtmc','--no-xmi','--out',folder],'generation',60)
    report=json.loads((folder/'report.json').read_text());assert not report['errors']
    start=time.monotonic()
    states,matrix,summary=build(spec['params'],selected,resolved)
    summary['elapsed_seconds']=time.monotonic()-start
    refpath=folder/'reference_summary.json'
    if refpath.exists():
        previous=json.loads(refpath.read_text())
        assert previous['probabilities']==summary['probabilities']
        summary=previous
    else:refpath.write_text(json.dumps(summary,indent=2)+'\n')
    execute([sys.executable,HERE/'measure_process.py',folder/'resources.json',TOOLS/'prism-4.9-linux64-x86/bin/prism',folder/'model.sm',folder/'model.props','-mtbdd','-epsilon','1e-12','-javamaxmem','1g','-cuddmaxmem','1g','-exportstates',folder/'states.sta','-exporttrans',folder/'transitions.tra'],'prism',120)
    log=(folder/'prism.log').read_text()
    values=[float(x) for x in re.findall(r'Result: ([0-9.eE+-]+)',log)]
    assert len(values)==4,log[-2000:]
    comparison=compare_target(folder,states,matrix)
    comparison['probability_errors']=[abs(a-b) for a,b in zip(values,summary['probabilities'])]
    comparison['target_probabilities']=values
    comparison['reference_probabilities']=summary['probabilities']
    comparison['pass']=comparison['rows_above_tolerance']==0 and max(comparison['probability_errors'])<=1e-10
    (folder/'comparison.json').write_text(json.dumps(comparison,indent=2,default=lambda x:x.item())+'\n')
    results.append({'variant':name,**summary,**comparison})
    print(json.dumps(results[-1],default=lambda x:x.item()),flush=True)
    assert comparison['pass']
(OUT/'summary.json').write_text(json.dumps(results,indent=2,default=lambda x:x.item())+'\n')
