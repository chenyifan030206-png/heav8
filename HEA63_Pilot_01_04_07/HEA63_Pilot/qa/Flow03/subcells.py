"""Independent cut-cell audit on unmodified P1 velocity. Positions mm and speeds mm/s."""
import numpy as np,pandas as pd,sys
from itertools import combinations
def vol(s):
    a,b,c,d=np.sort(s,axis=1).T
    f=np.zeros_like(a);f[d<=0]=1
    r=(a<0)&(b>=0)
    f[r]=(-a[r])**3/((b[r]-a[r])*(c[r]-a[r])*(d[r]-a[r]))
    r=(b<0)&(c>=0)&(d>0)
    f[r]=((-a[r])*(1-c[r]**2/((c[r]-a[r])*(c[r]-b[r])))+d[r]*b[r]**2/((d[r]-b[r])*(c[r]-b[r])))/(d[r]-a[r])
    r=(c<0)&(d>0)
    f[r]=1-d[r]**3/((d[r]-a[r])*(d[r]-b[r])*(d[r]-c[r]))
    return f
def integ(p):
    v=abs(np.linalg.det(p[:,1:,:3]-p[:,:1,:3]))/6
    u=p[:,:,3:]
    q=v*((u.sum(axis=1)**2).sum(1)+(u*u).sum(axis=(1,2)))/20
    return v,q
def split(s,P):
    # Exact geometric subdivision of clipped tetrahedra. Cold and hot sides complementary.
    V,Q=integ(P)
    vo=np.zeros(len(V));qo=np.zeros(len(V))
    n=(s<0).sum(axis=1)
    vo[n==4]=V[n==4];qo[n==4]=Q[n==4]
    for k in (1,2,3):
        m=n==k
        if not m.any():continue
        idx=np.argsort(s[m],axis=1)
        if k==3:idx=idx[:,::-1]
        t=np.take_along_axis(s[m],idx,axis=1);p=np.take_along_axis(P[m],idx[:,:,None],axis=1)
        def edge(i,j):
            z=-t[:,i]/(t[:,j]-t[:,i])
            return p[:,i]+z[:,None]*(p[:,j]-p[:,i])
        def tet(*a):return np.stack(integ(np.stack(a,axis=1)))
        if k in (1,3):
            a=tet(p[:,0],edge(0,1),edge(0,2),edge(0,3))
            if k==3:a=np.stack((V[m],Q[m]))-a
        else:
            ac,ad,bc,bd=edge(0,2),edge(0,3),edge(1,2),edge(1,3)
            a=tet(p[:,0],p[:,1],ac,ad)+tet(p[:,1],ac,ad,bd)+tet(p[:,1],ac,bc,bd)
        vo[m],qo[m]=a
    err=abs(vo/V-vol(s)).max()
    assert err<1.e-8 and np.all(qo>=-1e-9) and np.all(qo<=Q+1e-9)
    return vo,qo,V,Q,err
def test():
    g=np.random.default_rng(6)
    s=np.vstack([g.normal(size=(4000,4)),[-1,-1,1,1],[-1,1,1,1],[-1,-1,-1,1],[-1,-1,0,2]])
    P=np.concatenate((np.tile(np.eye(4)[:,1:],(len(s),1,1)),g.normal(size=(len(s),4,3))),axis=2)
    a,b,V,Q,err=split(s,P);c,d,*_=split(-s,P)
    assert np.allclose(a+c,V,rtol=0,atol=1e-12) and np.allclose(b+d,Q,rtol=0,atol=1e-12)
    print('patch cases',len(s),'max vol fraction err',err,'max energy complement err',abs(b+d-Q).max())
def run(name):
    z=np.load(name+'.npz');tet=z['tet'];t=z['t'];U=z['U'];out=[]
    for k,tm in enumerate(t):
        P=np.vstack([U[:3,k],1000*U[4:7,k]]).T[tet]
        s=U[3,k,tet]-1675
        vo,qo,V,Q,err=split(s,P)
        m=(s.min(1)<0)&(s.max(1)>0)
        data=dict(s=tm,cut_count=int(m.sum()),tri=int(np.sum(m&((s<0).sum(1)!=2))),quad=int(np.sum((s<0).sum(1)==2)),max_vol_error=err,hot_mm3=2*sum(V-vo),solid_speed2_int=2*sum(qo),total_speed2_int=2*sum(Q),cut_solid_rms=np.sqrt(qo[m].sum()/vo[m].sum()) if m.any() else np.nan,solid_frac_velocity2=qo.sum()/Q.sum() if Q.sum()>0 else np.nan)
        out.append(data)
    df=pd.DataFrame(out);df.to_csv(name+'_subcells.csv',index=False)
    ratio=np.trapezoid(df.solid_speed2_int,t)/np.trapezoid(df.total_speed2_int,t)
    print(name,'max tetrahedra cut',df.cut_count.max(),'peak solid cut rms',df.cut_solid_rms.max(),'total solid speed2 share',ratio,'max fraction err',df.max_vol_error.max())
    return dict(job=name,ncut=df.cut_count.max(),rms_max=df.cut_solid_rms.max(),rms_end=df.cut_solid_rms.iloc[-1],solid_speed2_pct=ratio*100,max_F_err=df.max_vol_error.max(),max_hot_mm3=df.hot_mm3.max())
if __name__=='__main__':
    test()
    pd.DataFrame([run(s) for s in sys.argv[1:]]).to_csv('subcells.csv',index=False)

