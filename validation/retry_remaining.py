from pathlib import Path
import sys,json,shutil,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'exgent-v2/experiments'))
import run_all as h
r=ROOT/'validation/results/reproduction';source=r/'raw/dtmc_fire_free-flow_N3_aware';out=r/'raw/large_remaining';out.mkdir(exist_ok=True)
shutil.copy2(source/'model.sm',out/'model.sm')
props=[x for x in (source/'model.props').read_text().splitlines() if x.strip() and not x.lstrip().startswith('//')]
assert len(props)==5
(out/'model.props').write_text('\n'.join(props[2:])+'\n')
result=h.prism(str(out),600,engine='-sparse');result['property_ids']=['FB3','FB4','FB5'];result['model_sha256']=hashlib.sha256((out/'model.sm').read_bytes()).hexdigest();(r/'remaining_retry.json').write_text(json.dumps(result,indent=2));print(result)
