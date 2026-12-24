from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv
plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'font.size':10})
fig,axes=plt.subplots(2,2,figsize=(11.5,7))
fig.subplots_adjust(left=.095,right=.97,bottom=.105,top=.82,wspace=.24,hspace=.49)
fig.text(.09,.922,'S02   |   积分阶次调整后的温度响应',fontsize=17,weight='bold')
fig.text(.09,.87,'上排为开光时整个 A 域的极值，下排为关光进冷料时的最高温升。虚线表示验收界限。',color='#455969')
for p,label,col in [('A01','A01  默认阶次 4','#a04035'),('A02','A02  匹配阶次 2','#087970')]:
    for ax,case,key,end in zip(axes.flat,['local','local','cold','cold'],['MinrawA','MaxrawA','MaxdomSS','MaxrawA'],[4,60,60,60]):
        with Path(f'qa/R02_{p}_{case}/history.csv').open() as f:rows=list(csv.DictReader(f))
        data=[(1000*float(r['TIMES']),float(r[key])-(500 if case=='cold' else 0)) for r in rows]
        ax.plot(*zip(*data),lw=1.8,label=label,color=col)
        ax.set_xlim(0,end)
        ax.set_xlabel('时间 (ms)')
        ax.set_ylabel('超出 500 K 的温差 (K)' if case=='cold' else '温度 (K)')
        if case=='cold':
            bad=[t for t,y in data if y>.01]
            print(p,key,len(bad),len(data),min(bad),max(bad))
for ax,title,limit in zip(axes.flat,['A 全域最低温','A 全域最高温','基板最高温升','A 全域最高温升'],[293.14,None,.01,.01]):
    ax.set_title(title,loc='left',weight='bold',fontsize=11)
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',color='#e1e6e9')
    if limit is not None:ax.axhline(limit,color='#263544',ls='--',lw=1)
axes[0,0].legend(frameon=False,loc='lower right',fontsize=9)
fig.savefig('reports/S02_A02.png',dpi=130)
