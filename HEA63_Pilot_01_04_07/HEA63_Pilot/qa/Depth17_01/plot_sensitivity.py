import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'Microsoft YaHei','font.size':10,'axes.unicode_minus':False})
z=pd.read_csv('refined_gaps.csv')
fig,axs=plt.subplots(3,2,figsize=(12,8),sharex=True)
fig.subplots_adjust(left=.095,right=.978,top=.824,bottom=.118,wspace=.14,hspace=.22)
fig.text(.092,.937,'三层热历史  |  等待换序效应对网格与步长的敏感性',weight='bold',fontsize=18)
fig.text(.094,.892,'每项取 60/10 s 减 10/60 s。S0 为交付的名义复核，S1–16 为本机新增角点。',color='#41566c',fontsize=11)
for j,p in enumerate([1,2]):
 for i,key in enumerate(['I973_d','I973_m','band_d']):
    ax=axs[i,j];r=z[(z.p==p)&(z.feature==key)].sort_values('s')
    for name,label,col,marker in [('base_gap','1 mm  /  6 ms','#be632c','o'),('fine_gap','2/3 mm  /  3.8 ms','#006f7a','s')]:
        ax.plot(r.s,r[name],lw=1.6,marker=marker,ms=4.2,label=label,c=col)
    if i==0:ax.set_title(['V08 − V07    1620 W · 4.5 mm/s','V10 − V09    1800 W · 6 mm/s'][j],fontsize=12,loc='left',weight='bold')
    ax.axhline(0,color='#606977',ls=':',lw=1)
    ax.set_xticks(range(17));ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',lw=.6,color='#e0e5e7')
    if not j:ax.set_ylabel(['G  (K·s)','平均 I700 差  (K·s)','band_d 差  (s)'][i])
    if i==2:ax.set_xlabel('情景编号')
    ax.margins(y=.09,x=.02)
fig.legend(*axs[0,0].get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False)
fig.savefig('../sensitivity.png',dpi=145)
