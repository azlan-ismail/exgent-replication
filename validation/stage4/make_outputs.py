from pathlib import Path
import json,collections
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
S=Path(__file__).resolve().parent
def main():
    d=json.loads((S/'results/sensitivity.json').read_text());rows=d['results'];groups=collections.defaultdict(list)
    for r in rows:groups[(r['N'],r['sigma'],r['cold'],r['comfortable'],r['policy'])].append(r)
    nonmonotone=0
    for group in groups.values():
        vals=[abs(r['properties']['SH4']['grid_minus_continuous']) for r in sorted(group,key=lambda r:-r['h'])]
        nonmonotone+=any(b>a for a,b in zip(vals,vals[1:]))
    worst=max(rows,key=lambda r:abs(r['properties']['SH4']['grid_minus_continuous']))
    excludes=sum(not(v['properties']['SH4']['simultaneous95_bonferroni_normal'][0]<=0<=v['properties']['SH4']['simultaneous95_bonferroni_normal'][1]) for v in rows)
    result={'grid_configurations':len(rows),'continuous_configurations':d['continuous_configurations'],'simulated_paths':(len(rows)+d['continuous_configurations'])*20000,'paired_property_comparisons':len(rows)*4,'nonmonotone_SH4_groups':nonmonotone,'SH4_groups':len(groups),'simultaneous_SH4_intervals_excluding_zero':excludes,'worst_SH4':worst,'grid_clips':sum(r['grid_clips'] for r in rows),'continuous_clips_unique':sum(g[0]['continuous_clips'] for g in groups.values())}
    (S/'results/sensitivity_summary.json').write_text(json.dumps(result,indent=2))
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),layout='constrained')
    for ax,(noise,cold,comfy,title) in zip(axes,[(.4,18,21,'Default thresholds; noise SD = 0.4'),(0,17.5,20.5,'Shifted thresholds; no thermal noise')]):
        for policy,label in [('stable','Retain, then ID'),('reverse_id','Retain, reverse ID'),('switch_first','Switch first, then ID')]:
            rr=sorted([r for r in rows if r['N']==3 and r['sigma']==noise and r['cold']==cold and r['comfortable']==comfy and r['policy']==policy],key=lambda r:r['h'])
            xs=[r['h'] for r in rr];ys=[r['properties']['SH4']['grid_minus_continuous'] for r in rr];err=[1.96*r['properties']['SH4']['se'] for r in rr]
            ax.errorbar(xs,ys,yerr=err,marker='o',capsize=3,label=label,linewidth=1.5)
        ax.axhline(0,color='.6',linewidth=.8);ax.set_xticks([.25,.5,1]);ax.set_xlabel('Grid spacing h (degrees C)');ax.set_title(title,fontsize=10);ax.grid(alpha=.2)
    axes[0].set_ylabel('Comfort probability: grid minus continuous');axes[1].legend(fontsize=8,loc='best')
    fig.suptitle('Three rooms: refinement and tie policy affect threshold-event error',fontsize=12)
    for ext in ['pdf','png']:fig.savefig(S/f'results/sensitivity.{ext}',dpi=180)
    plt.close(fig);print({k:v for k,v in result.items() if k!='worst_SH4'})
if __name__=='__main__':main()
