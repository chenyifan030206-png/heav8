"""y=0 half-domain face, linear FEM interpolation of components, no smoothing."""
import sys, numpy as np,pandas as pd,matplotlib as mpl,json,hashlib
from pathlib import Path
mpl.use("Agg")
import matplotlib.pyplot as plt,matplotlib.tri as tri
from matplotlib import font_manager
from PIL import Image
font_manager.fontManager.addfont("C:/Windows/Fonts/msyh.ttc")
mpl.rcParams.update({"font.family":"Microsoft YaHei","font.size":10,"axes.unicode_minus":False,"axes.spines.top":False,"axes.spines.right":False,"axes.titlelocation":"left","text.color":"#142e47","axes.labelcolor":"#142e47","xtick.color":"#435870","ytick.color":"#435870"})
names=sys.argv[1:]
N=len(names);fig=plt.figure(figsize=(13.2,2.04*N+1.55),facecolor="white")
gs=fig.add_gridspec(N+1,2,top=1-.98/fig.get_figheight(),left=.064,right=.972,bottom=.42/fig.get_figheight(),height_ratios=[1]*N+[.06],wspace=.17,hspace=.48)
fig.text(.063,1-.34/fig.get_figheight(),'单道起扫  /  中心截面的温度、速度与网格',fontsize=17,weight='bold')
fig.text(.063,1-.65/fig.get_figheight(),'VC-4 / 316L     •     y = 0 mm     •     t = 120 ms     •     白线  1650 K     •     橙色虚线  初始板面     •     灰线  有限元网格',fontsize=10)
fig.text(.97,1-.34/fig.get_figheight(),'HOLD    /    COMSOL 6.3',fontsize=12,ha='right',color='#99501b')
xx,zz=np.meshgrid(np.linspace(-1.45,2.05,1050),np.linspace(-.41,.46,261))
tab=pd.read_csv('summary.csv').set_index('job').loc[names]
maxima=[100*np.ceil(tab.Tmax.max()/100),10*np.ceil(tab.Vmax.max()/10)]
for k,name in enumerate(names):
    d=np.load(name+'.npz');tet=d['tet'];U=d['U'];assert abs(d['t'][-1]-.12)<1e-8
    x,y,z,T,u,v,w,L,A,p,X,Y,Z=U[:,-1]
    a=tet[(abs(Y[tet])<1e-7).sum(1)==3]
    f=a[abs(Y[a])<1e-7].reshape(-1,3)
    nodes,I=np.unique(f,return_inverse=True);I=I.reshape(-1,3)
    P=np.c_[x,z][nodes][I]
    ng=np.linalg.det(P[:,1:]-P[:,:1])<0;I[ng]=I[ng][:,[0,2,1]]
    grid=tri.Triangulation(x[nodes],z[nodes],I)
    te,ux,uy,uz=[tri.LinearTriInterpolator(grid,b[nodes])(xx,zz) for b in (T,u,v,w)]
    for j,img in enumerate([te,1000*np.sqrt(ux**2+uy**2+uz**2)]):
        ax=fig.add_subplot(gs[k,j])
        art=ax.pcolormesh(xx,zz,img,shading='nearest',vmin=0,vmax=maxima[j],cmap=['inferno','viridis'][j],rasterized=True)
        ax.triplot(grid,lw=.42,color='#acbfd1',alpha=.65)
        ax.axhline(0,ls='--',lw=1.1,color='#ff9f45')
        if T[nodes].max()>1650:
            ax.tricontour(grid,T[nodes],levels=[1650],colors=['#0a1a2b'],linewidths=2.1)
            ax.tricontour(grid,T[nodes],levels=[1650],colors=['#ffffff'],linewidths=1.1)
        ax.set(xlim=(-1.45,2.05),ylim=(-.41,.46),aspect='equal',ylabel='z  (mm)',yticks=[-.4,-.2,0,.2,.4])
        ax.set_title(f'{name}     '+['温度  (K)','速度模  (mm/s)'][j],fontsize=11,pad=5,weight='bold')
        ax.text(.995,1.04,'x  (mm)',transform=ax.transAxes,ha='right',va='bottom',fontsize=9)
        if k==N-1:fig.colorbar(art,cax=fig.add_subplot(gs[-1,j]),orientation='horizontal')
out='sections.png' if '--' not in names else 'test.png'
fig.savefig(out,dpi=210)
with Image.open(out) as im:
    info={"data":{n:hashlib.sha256(Path(n+'.npz').read_bytes()).hexdigest() for n in names},"shape":im.size,"DPI":im.info.get("dpi"),"mode":im.mode,"matplotlib":mpl.__version__,"np":np.__version__,"limits":maxima,"method":__doc__}
    Path("sections.json").write_text(json.dumps(info,indent=2))
    im.thumbnail((1000,1050));im.save('preview_sec.png')

