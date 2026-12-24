import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd, numpy as np
from pathlib import Path
import sys
base,out=map(Path,sys.argv[1:] or ['results','analysis'])
S=pd.read_csv(out/'R02_A02_summary.csv').set_index('run')
D=pd.read_csv(out/'runs.csv',dtype={'schedule':str})
a=pd.read_csv('reference/R02_A02_local/history.csv')
navy='#173455';green='#008478';gold='#cc592a'
plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','text.color':navy,'axes.labelcolor':navy,'font.size':10})
fig,ax=plt.subplots(2,2,figsize=(11,7.5),layout='constrained')
def title(n,s,x,y):
    q=ax.flat[n];q.set_title(s,loc='left',pad=10);q.set_xlabel(x);q.set_ylabel(y);q.grid(axis='y',alpha=.2);return q
q=title(0,'A   Steel probe at (-12, -7, -0.25) mm','Time (ms)','Temperature (K)')
for d,label,c in [(a,'A02 COMSOL',navy),(pd.read_csv(base/'local_24/history.csv'),'FV2 local 0.083 mm',green),(pd.read_csv(base/'bulk_2/history.csv'),'FV2 bulk 1 mm',gold)]:
    q.plot(d.TIMES*1000,d.entry2,label=label,color=c,lw=2)
q.legend(frameon=False)
q=title(1,'B   Four steel probes vs A02','Local cell size (mm)','Time-weighted MAE (K)')
for prefix,name,c in [('old','V1 core',gold),('local','FV2',green)]:
    d=S.loc[[prefix+'_'+str(i) for i in [4,8,12,16,24]]]
    q.plot(d.h_mm,d.ss_mae,'o-',label=name,color=c,lw=2)
q.legend(frameon=False)
q=title(2,'C   Before layer 3  /  1800 W, 5 mm/s','Bottom transfer coefficient (W m$^{-2}$ K$^{-1}$)','Central temperature rise (K)')
for b,c in zip(['04','01','07'],[green,navy,gold]):
    d=D[(D.schedule==b)&D.key.isin(['h250','n2','h1000'])].sort_values('hfix')
    q.plot(d.hfix,d.rise3_proxy_K,'o-',color=c,label=b,lw=2)
q.legend(frameon=False,ncol=3)
q=title(3,'D   Peak ranking reversal  /  1800 W, 6 mm/s','Cell size (mm)','Peak A, 07 minus 04 (K)')
for ix,k in enumerate(['fast','fast_3']):
    d=D[D.key==k].set_index('schedule')
    diff=d.peakA_K['07']-d.peakA_K['04']
    q.bar(ix,diff,color=[gold,navy][ix],width=.45);q.text(ix,diff+np.sign(diff)*1.15,f'{diff:+.2f}',ha='center')
q.axhline(0,color=navy,lw=1);q.set_xticks([0,1],['1.000','0.667']);q.set_ylim(-15,6)
fig.suptitle('HEA63    /    What transfers across grids?',fontsize=17,weight='bold')
fig.savefig(out/'diagnostics.png',dpi=160)
