from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import csv
root=Path(__file__).resolve().parents[1]
font_manager.fontManager.addfont('C:/Windows/Fonts/msyh.ttc')
plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'font.size':10})
fig,axes=plt.subplots(2,1,figsize=(9,5.8),sharex=True)
fig.subplots_adjust(top=.80,bottom=.13,left=.11,right=.96,hspace=.36)
fig.text(.105,.932,'01 首道起点  |  0–60 ms 最低温度诊断',fontsize=16,weight='bold')
fig.text(.105,.873,'短窗数值排错，未通过验收。虚线表示温度下限 293.14 K。',color='#546078')
for ax,mat,title in zip(axes,['SS','A'],['316L 基板','沉积区  g > 0.01']):
    for tag,label,color in [('ref1','局部加密','#c74337'),('diag60','储热与焓离散修正','#207ba7'),('diagRef','修正并局部加密','#12805b')]:
        f=root/f'qa/S02_{tag}/history.csv'
        if not f.exists():continue
        a=list(csv.DictReader(f.open()))
        ax.plot([float(r['TIMES'])*1000 for r in a],[float(r['Mindom'+mat]) for r in a],color=color,label=label,lw=1.8)
    ax.axhline(293.14,c='#182532',ls='--',lw=.9)
    ax.set_title(title,loc='left',fontsize=11)
    ax.set_ylabel('最低温度 (K)')
    ax.grid(axis='y',color='#dee4eb')
    ax.spines[['right','top']].set_visible(False)
    ax.set_xlim(0,60)
axes[0].legend(ncol=3,frameon=False,loc='lower right',fontsize=9)
axes[-1].set_xlabel('开光后时间 (ms)')
fig.savefig(root/'reports/S02_minima.png',dpi=155)
