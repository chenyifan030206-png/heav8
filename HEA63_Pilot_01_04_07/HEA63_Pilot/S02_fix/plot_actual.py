"""Plot actual R02 time histories. No clipping of recorded temperatures."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import csv
font_manager.fontManager.addfont('C:/Windows/Fonts/msyh.ttc')
plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'font.size':10})
fig,axes=plt.subplots(2,2,figsize=(11.5,7))
fig.subplots_adjust(left=.09,right=.967,bottom=.11,top=.80,wspace=.24,hspace=.49)
fig.text(.088,.925,'S02   |   首道入口的温度下冲与峰温变化',fontsize=17,weight='bold')
fig.text(.09,.868,'相同网格、材料和激光参数。前 4 ms 看下冲，完整 60 ms 看热响应。',fontsize=11,color='#455969')
styles=[('time','时间对照','#9d4038','-'),('local','局部修正','#087970','-'),('full','全量修正','#4356a0','--')]
for tag,label,color,ls in styles:
    with Path('qa/R02_A01_'+tag+'/history.csv').open() as f:rows=list(csv.DictReader(f))
    for ax,key,end in zip(axes.flat,['MindomSS','MinrawA','MaxdomSS','MaxdomA'],[4,4,60,60]):
        a=[(float(r['TIMES'])*1000,float(r[key])) for r in rows if float(r['TIMES'])*1000<=end+1e-8]
        ax.plot(*zip(*a),color=color,ls=ls,lw=1.9,label=label)
for ax,title,end in zip(axes.flat,['基板最低温','A 全域最低温（含未激活区）','基板最高温','已激活 A 区最高温'],[4,4,60,60]):
    ax.set_title(title,loc='left',weight='bold',fontsize=11)
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',color='#e1e6e9')
    ax.set_xlabel('时间 (ms)');ax.set_ylabel('温度 (K)');ax.set_xlim(0,end)
    if end==4:ax.axhline(293.14,color='#242d31',ls=':',lw=1.3)
axes[1,0].axhline(1708,color='#242d31',ls=':',lw=1.3)
axes[1,0].text(2,1710,'1708 K',fontsize=9,va='bottom')
axes[0,0].legend(frameon=False,loc='lower right',fontsize=9)
axes[0,1].text(3.06,292.12,'下限 293.14 K',fontsize=9)
fig.savefig('reports/S02_A01.png',dpi=130)
