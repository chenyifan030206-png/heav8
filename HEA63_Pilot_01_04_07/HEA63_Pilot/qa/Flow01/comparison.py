import numpy as np,pandas as pd,matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm,tri
from pathlib import Path
fm.fontManager.addfont('C:/Windows/Fonts/msyh.ttc')
mpl.rcParams.update({'font.family':fm.FontProperties(fname='C:/Windows/Fonts/msyh.ttc').get_name(),'axes.unicode_minus':False,'font.size':11,'axes.labelcolor':'#1b3850','text.color':'#142e43','axes.edgecolor':'#bccad4','xtick.color':'#243e56','ytick.color':'#243e56'})
fig=plt.figure(figsize=(14.6,9))
fig.text(.06,.942,'马兰戈尼剪应力对熔池温度与流速的影响',fontsize=23,weight='bold')
fig.text(.06,.898,'VC-4  /  316L      ·      同网格、同热源、同时间步      ·      120 ms      ·      对称面镜像      ·      HOLD',fontsize=13,color='#586d80')
axs=[fig.add_axes([l,.49,.374,.325])for l in [.073,.528]]
for ax,job,ttl in zip(axs,['MF08','MF09'],['A    开启剪应力','B    关闭剪应力']):
 data=np.load(job+'.npz')
 d=data['U'][:,-1];tt=data['tet'];xx,yy,z,T,u,v,w,f=d[:8]
 b=tt[np.sum(abs(d[12,tt])<1e-6,axis=1)==3]
 face=b[abs(d[12,b])<1e-6].reshape(-1,3)
 ids,ind=np.unique(face,return_inverse=True);ind=ind.reshape(-1,3)
 M=tri.Triangulation(xx[ids],yy[ids],ind)
 x,y=np.meshgrid(np.linspace(-1.83,2.57,441),np.linspace(-1.35,1.35,271))
 val=lambda a:tri.LinearTriInterpolator(M,a[ids])(x,abs(y)).data
 temp=val(T);fl=val(f)
 im=ax.pcolormesh(x,y,temp,cmap='inferno',vmin=550,vmax=2250,rasterized=True,shading='auto')
 ax.contour(x,y,fl,levels=[.5],colors=['#45e6e8'],linewidths=1.6)
 ax.plot(.6,0,marker='+',c='white',markersize=13,markeredgewidth=2)
 ax.set_title(ttl+'     /     '+f'{T.max():.1f} K',loc='left',weight='bold',fontsize=14,pad=10)
 ax.set_xlabel('x (mm)');ax.set_ylabel('y (mm)');ax.set_aspect('equal')
cb=fig.colorbar(im,cax=fig.add_axes([.925,.492,.013,.321]))
cb.ax.set_title('K')
for left,k,title,unit in [(.08,'Tmax_K','C    各时刻最高温度','K'),(.53,'Umax_ms','D    各时刻最大速度','mm/s')]:
 ax=fig.add_axes([left,.111,.375,.245]);ax.set_title(title,loc='left',fontsize=14,weight='bold',pad=10)
 for j,name,col,style in [('MF09','关闭','#275480','--'),('MF08','开启','#c65022','-')]:
    df=pd.read_csv(j+'.csv');a=df[k]*(1000 if k=='Umax_ms' else 1)
    ax.plot(df.s*1000,a,color=col,lw=2.3,label=name,ls=style)
 ax.spines[['right','top']].set_visible(False)
 ax.set_xlim(0,120);ax.grid(axis='y',color='#dae3e8',linewidth=.8)
 ax.legend(loc='upper left' if k=='Umax_ms' else 'lower right',ncol=2,frameon=False)
 ax.set_xlabel('时间 (ms)');ax.set_ylabel(unit)
fig.text(.06,.019,'上图为同色标表面温度。十字标记光斑中心，青线为节点液相率插值的 0.5 等值线。关闭组仍保留浮力，末时刻最大速度为 0.259 mm/s。',fontsize=11,color='#4a6177')
fig.savefig('comparison.png',dpi=135)

