"""Generate N=3 deterministic point-grid target and check its entire reachable kernel."""
from pathlib import Path
import json,subprocess,re,os,ast,collections,math,itertools
S=Path(__file__).resolve().parent;V=S.parent;R=V.parent

def main():
    out=S/'results/target';out.mkdir(exist_ok=True)
    cp=str(R/'lib/*')+os.pathsep+str(V/'corrected/exgent-v2/build')
    cmd=['java','-cp',cp,'exgent2.Main','--spec',str(V/'corrected/exgent-v2/specs/smarthome.json'),'--target','dtmc','--out',str(out)]
    for k,v in {'N':3,'TMIN':6,'DT':1,'LT':30,'SIGMA':0}.items():cmd+=['--set',f'{k}={v}']
    r=subprocess.run(cmd,capture_output=True,text=True);(out/'exgent.log').write_text(r.stdout+r.stderr);r.check_returncode()
    p=out/'model.sm';text=p.read_text();(out/'control_baseline.sm').write_text(text)
    for i in [1,2,3]:
        text=re.sub(r'formula tooCold_'+str(i)+r' = .*?;',f'formula tooCold_{i} = (6 + temp_{i} < 18);',text)
        lines=[f'module Heater_{i}_temp',f' temp_{i} : [0..30] init 10;']
        for q in range(31):
            for mode,power in enumerate([1,.5,0]):
                successor=max(0,min(30,math.floor((6+q)-.08*((6+q)-5)+2.5*power-6+.5)))
                lines.append(f" [step] ph=2 & temp_{i}={q} & heaterState_{i}={mode} -> (temp_{i}'={successor});")
        lines+=[' [step] ph!=2 -> true;','endmodule']
        text=re.sub(r'module Heater_'+str(i)+r'_temp\b.*?endmodule','\n'.join(lines),text,flags=re.S)
    p.write_text('// Stage4: ExGenT control plus experimental point-grid sigma=0 backend.\n'+text)
    props=out/'model.props';props.write_text('P=? [ F<=24 (ph=0 & "all_comfortable") ]\nP=? [ F<=24 (ph=2 & "over_budget") ]\nR{"energy"}=? [ C<=24 ]\nR{"discomfort"}=? [ C<=24 ]\n')
    prism=json.loads((V/'toolchain.json').read_text())['prism']
    r=subprocess.run([prism,'-javamaxmem','3g',str(p),str(props),'-explicit','-exportstates',str(out/'states.sta'),'-exporttrans',str(out/'transitions.tra')],capture_output=True,text=True,timeout=180)
    log=r.stdout+r.stderr;(out/'prism.log').write_text(log);r.check_returncode();vals=[float(v) for v in re.findall(r'Result: ([\d.eE+-]+)',log)];assert len(vals)==4
    lines=(out/'states.sta').read_text().splitlines();names=lines[0].strip('()').split(',');states={}
    for line in lines[1:]:
        i,v=line.split(':');states[int(i)]=ast.literal_eval(v.replace('true','True').replace('false','False'))
    idx={n:i for i,n in enumerate(names)};lookup={v:k for k,v in states.items()};actual=collections.defaultdict(lambda:collections.defaultdict(float))
    for line in (out/'transitions.tra').read_text().splitlines()[1:]:
        a,b,p,*_=line.split();actual[int(a)][int(b)]+=float(p)
    errors=[];maxerr=0.;counts=collections.Counter()
    for key,st in states.items():
        ph=st[idx['ph']];counts[ph]+=1;temp=[6+st[idx[f'temp_{i}']] for i in [1,2,3]];occ=[st[idx[f'occ_{i}']] for i in [1,2,3]];mode=[st[idx[f'heaterState_{i}']] for i in [1,2,3]]
        base=list(st);base[idx['ph']]=(ph+1)%3;expected=collections.defaultdict(float)
        if ph==0:
            eligible=[i for i in range(3) if occ[i] and temp[i]<21]
            # Exhaustive objective, then lexicographic preference for current effects and IDs.
            choices=[()]+[ss for n in [1,2] for ss in itertools.combinations(eligible,n)]
            priority=sorted(eligible,key=lambda i:(-math.floor(100-4*temp[i]+.5),mode[i]!=0,i))
            chosen=max(choices,key=lambda ss:(sum(math.floor(100-4*temp[i]+.5) for i in ss),tuple(int(i in ss) for i in priority)))
            for i in chosen:base[idx[f'heaterState_{i+1}']]=0
            expected[lookup[tuple(base)]]=1.
        elif ph==1:
            for i in range(3):base[idx[f'heaterState_{i+1}']]=1 if not occ[i] and temp[i]<18 else (0 if mode[i]==0 and temp[i]<21 else 2)
            expected[lookup[tuple(base)]]=1.
        else:
            for i in range(3):base[idx[f'temp_{i+1}']]=max(6,min(36,math.floor(.92*temp[i]+.4+2.5*[1,.5,0][mode[i]]+.5)))-6
            for os_ in itertools.product([False,True],repeat=3):
                v=base.copy();prob=1.
                for i,o in enumerate(os_):v[idx[f'occ_{i+1}']]=o;prob*=((.92 if occ[i] else .25) if o else (.08 if occ[i] else .75))
                expected[lookup[tuple(v)]]+=prob
        error=max(abs(expected.get(j,0)-actual[key].get(j,0)) for j in set(expected)|set(actual[key]));maxerr=max(maxerr,error)
        if error>1e-12:errors.append({'state':key,'error':error})
    mdp=json.loads((S/'results/tie_mdp.json').read_text());bounds=mdp['backward_induction'];inside=[bounds[2*i]-1e-10<=v<=bounds[2*i+1]+1e-10 for i,v in enumerate(vals)]
    result={'states':len(states),'transitions':sum(map(len,actual.values())),'phase_counts':dict(counts),'max_kernel_difference':maxerr,'failures':errors,'prism_values_comfort_budget_energy_discomfort':vals,'inside_mdp_bounds':inside,'scope':'ExGenT control, modified thermal backend; N3 h1 sigma0 full reachable kernel; XMI describes pre-backend control'}
    (S/'results/target_checks.json').write_text(json.dumps(result,indent=2));print(result);assert not errors and all(inside)
if __name__=='__main__':main()
