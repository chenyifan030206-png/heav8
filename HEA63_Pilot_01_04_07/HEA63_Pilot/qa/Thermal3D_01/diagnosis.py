from field import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm,tri
fm.fontManager.addfont('C:/Windows/Fonts/msyh.ttc')
mpl.rcParams.update({'font.family':fm.FontProperties(fname='C:/Windows/Fonts/msyh.ttc').get_name(),'axes.unicode_minus':False,'font.size':12,'axes.labelcolor':'#1b3850','text.color':'#142e43','axes.edgecolor':'#bccad4','xtick.color':'#243e56','ytick.color':'#243e56'})
fig,axs=plt.subplots(2,2,figsize=(15,9.5))
fig.subplots_adjust(left=.075,bottom=.09,right=.97,top=.846,wspace=.21,hspace=.42)
fig.text(.055,.94,'基板双峰与首层激活区的位置关系',fontsize=24,weight='bold')
fig.text(.055,.895,'S02   /   A02 local     ·     COMSOL 存档解     ·     60 ms     ·     扫描方向 +x     ·     HOLD',fontsize=14,color='#4d667b')
a,b,c,e=axs.flat
for ax,title in zip(axs.flat,['A    基板顶面原网格与 1708 K 等温线','B    同一光斑分配到两个高度','C    基板温度沿扫描中心线的变化','D    两侧能量账推算的累计净传热']):
    ax.set_title(title,loc='left',fontsize=15,pad=12,weight='bold')
    ax.spines[['top','right']].set_visible(False)
    if ax!=a:ax.grid(axis='y',color='#e1e9ee',lw=.8);ax.set_axisbelow(True)
    if ax!=e:ax.set_xlim(-13.3,-10.7);ax.set_xlabel('x  (mm)')
R=tri.Triangulation(xyz[:,0],xyz[:,1],f)
a.tripcolor(R,T[-1],shading='gouraud',cmap='inferno',vmin=1000,vmax=1850)
a.triplot(R,lw=.6,color='#ffffff',alpha=.33)
a.tricontour(R,T[-1],levels=[1708],colors=['#12f9f2'],linewidths=2.2)
a.set_ylim(-7.63,-6.37);a.set_ylabel('y  (mm)')
a.axvline(-12,ls='--',c='white',lw=1.4)
a.plot(-11.7,-7,'+',ms=16,mew=2,c='white')
for k,dy in [(741,.39),(752,.46)]:
    x,y=xyz[k,:2];a.plot(x,y,'o',c='#102439',ms=6)
    a.annotate(f'{T[-1,k]:.1f} K',(x,y),(x,y+dy),ha='center',va='center',color='white',fontsize=11,bbox=dict(fc='#102439',ec='none',pad=3),arrowprops=dict(arrowstyle='-',color='#102439'))
q=pd.read_csv('centerline.csv')
s=q[q.ms==60]
for ax in [b,c]:
    ax.axvspan(-12,-11.5,color='#dfebee')
    ax.axvline(-11.7,c='#466077',ls=':',lw=1.4)
b.plot(s.x_mm,s.q_MW_m2,color='#283e53',lw=2.4,ls='--',label='高斯总量')
b.plot(s.x_mm,s.q0_MW_m2,color='#cb521c',lw=2,label='基板 z = 0')
b.plot(s.x_mm,s.q2_MW_m2,color='#007e8c',lw=2,label='层顶 z = 2 mm')
b.set_ylim(-4,118);b.legend(ncol=3,loc='upper center',fontsize=10,frameon=False)
b.set_ylabel('吸收热流密度 (MW/m²)')
for s,col in zip(q.ms.unique()[-3:],['#abc1cd','#4989ae','#b13316']):
    z=q[q.ms==s];c.plot(z.x_mm,z.T_K,lw=2.5,color=col,label=f'{s:.2f} ms')
c.axhline(1708,ls='--',color='#254554',lw=1.4);c.set_ylim(1000,1980);c.legend(ncol=3,loc='upper center',frameon=False,fontsize=10)
c.text(-13.27,1733,'1708 K',fontsize=10)
c.set_ylabel('y = -7 mm 处的温度 (K)')
r=pd.read_csv('balance.csv')
e.plot(r.ms,r.SS_to_A_by_SS_J,color='#cb521c',lw=2.8,label='基板净输入减储热')
e.plot(r.ms,r.SS_to_A_by_A_J,color='#007e8c',lw=2.2,ls='--',label='A 域储热减净输入')
e.set_xlim(0,60);e.set_ylim(0,1.24);e.legend(loc='upper left',frameon=False,fontsize=11)
e.set_xlabel('时间 (ms)');e.set_ylabel('基板向 A 域净传热 (J)')
e.text(32,.16,'60 ms   /   1.110–1.128 J',fontsize=12,color='#245376')
fig.text(.075,.02,'A 图十字为光斑中心，虚线为起扫边界。B、C 图灰带标出 60 ms 时 g > 0 的范围，点线为光斑中心。D 图对 z = 0 的外载统一归入基板。',fontsize=11,color='#43576b')
fig.savefig('diagnosis.png',dpi=130)

