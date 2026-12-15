from pathlib import Path
import json,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
S=Path(__file__).resolve().parent;r=json.loads((S/'results/thermal_comparison.json').read_text())
fig,axes=plt.subplots(1,2,figsize=(9,3.6),sharey=True)
for ax,n in zip(axes,[2,3]):
 for sigma,c in zip([0,.4,.8],['#6b7280','#2563eb','#d97706']):
  a=[x for x in r if x['N']==n and x['sigma']==sigma];x=[z['DT'] for z in a];y=[z['results']['SH4']['paired_difference'] for z in a];ci=[z['results']['SH4']['difference_ci95'] for z in a]
  ax.errorbar(x,y,yerr=np.array([[v-lo,hi-v] for v,(lo,hi) in zip(y,ci)]).T,label=f'sigma={sigma}',color=c,marker='o',capsize=3)
 ax.axhline(0,color='black',lw=.7);ax.set_title(f'{n} rooms');ax.set_xlabel('Grid spacing (degrees)');ax.set_xticks([.25,.5,1]);ax.invert_xaxis();ax.grid(alpha=.2)
axes[0].set_ylabel('Grid minus continuous comfort probability');axes[1].legend(frameon=False)
fig.suptitle('Gaussian noise is retained; threshold-event error remains',fontsize=12)
fig.text(.5,.01,'20,000 paired runs per configuration; 95% intervals; comfort by period 8',ha='center',fontsize=8)
fig.tight_layout(rect=[0,.04,1,.94]);fig.savefig(S/'results/comfort_error.png',dpi=180);fig.savefig(S/'results/comfort_error.pdf');plt.close(fig)
