from field import *
from scipy.optimize import brentq
src=Path('../../jobs/R02_A02_local/Build.java').read_text()
l=next(z for z in src.splitlines() if 'pTable(m,' in z and 'a_fL' in z)
arr=[(float(x),float(y))for x,y in re.findall(r'(\d+\.\d+),([0-9.e+-]+)',l)]
print('A solidus / liquidus',max(x for x,y in arr if y==0),min(x for x,y in arr if y==1))
E=tet[aa]
cent=xyz[E].mean(1)
E=E[(cent[:,1]<-6)&(cent[:,2]<2)&(xyz[E,0].min(1)<-11.49)]
assert xyz[E,1].max()<=-6+1e-10 and xyz[E,2].max()<=2+1e-10 and xyz[E,0].min()>=-12-1e-10
edges=np.unique(np.sort(E[:,np.triu_indices(4,1)].transpose(0,2,1).reshape(-1,2),axis=1),axis=0)
N=np.unique(E);rows=[]
for i,s in enumerate(t):
    u=T[i];rec=dict(ms=1000*s,archived_K=hist.MaxdomA[i])
    if g(-12,s)>.01:
        xf=brentq(lambda x:g(x,s)-.01,-12,-11.49)
        a,b=edges[(xyz[edges[:,0],0]<xf)!=(xyz[edges[:,1],0]<xf)].T
        frac=(xf-xyz[a,0])/(xyz[b,0]-xyz[a,0])
        ids=N[xyz[N,0]<xf]
        P=np.vstack([xyz[ids],xyz[a]+frac[:,None]*(xyz[b]-xyz[a])])
        r=np.r_[u[ids],u[a]+frac*(u[b]-u[a])]
        k=r.argmax()
        rec.update(front_x=xf,closure_sup_K=r[k],x=P[k,0],y=P[k,1],z=P[k,2],top_sup_K=r[P[:,2]>=2-1e-9].max(),diff_K=r[k]-hist.MaxdomA[i])
    rows.append(rec)
res=pd.DataFrame(rows)
res.to_csv('activation.csv',index=False)
print(res.loc[[res.closure_sup_K.idxmax(),res.top_sup_K.idxmax(),res.diff_K.idxmax(),92,len(t)-1]].T)

