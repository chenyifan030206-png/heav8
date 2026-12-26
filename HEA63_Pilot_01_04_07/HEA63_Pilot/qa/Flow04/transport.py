"""Check material diffusion and pressure stabilisation separately from physical fluid velocity."""
import sys,numpy as np,pandas as pd
from basis import evaluate,support
from pathlib import Path
def calc(name):
    d=np.load(name+'.npz');U=d['U'];t=d['t'];tet=d['tet'];out=[]
    src=Path('../../jobs/'+name+'/Build.java').read_text()
    wet='1e-8[m^3*s/kg]*Bliq^2' in src
    mesh=np.gradient(U[:3]*1.e-3,t,axis=1,edge_order=2)
    for i,s in enumerate(t):
        x,y,z,T,u,v,w,fl,C,p=U[:10,i]
        P=(U[:3,i].T[tet])*1e-3
        D=P[:,1:]-P[:,:1];V=abs(np.linalg.det(D))*1e9/3
        G=np.linalg.inv(D)
        F=np.concatenate([-G.sum(axis=2)[:,:,None],G],axis=2)
        grad=lambda a:np.einsum('ijk,ik->ij',F,a[tet])
        avg=lambda a:a[tet].mean(axis=1)
        def magnitude(a):return np.linalg.norm(a,axis=1)
        B=support(name,avg(U[10,i]),avg(U[11,i]),avg(z),avg(T),s,avg(C))
        corr=-1.e-8*grad(p)*(B[:,None]**2 if wet else 1.)
        sink=(1.e-6 if wet else 1.e-9)*(1-B)**4*avg(p)*avg(C)
        phys=evaluate(name,U,i,s,avg)
        mm=mesh[:,i].T[tet].mean(1)
        C0=avg(C)
        full=T[tet].max(axis=1)<=1675;hot=~full
        dry=T[tet].max(axis=1)<1000
        c=magnitude(corr); gc=grad(C)
        def rate(v):return np.sum(V*abs(np.sum(v*gc,axis=1)))
        # Volumes are doubled for symmetry. Mixed volume is an indicator, not metallurgical dilution.
        row=dict(s=s,Cmin=C.min(),Cmax=C.max(),vol=V.sum(),Cvol=V@C0,intermediate_vol=V@((C0>.1)&(C0<.9)),
                 solid_correction_mm_s=1e3*c[full].max(initial=0),cold_correction_mm_s=1e3*c[dry].max(initial=0),
                 hot_correction_mm_s=1e3*c[hot].max(initial=0),gauge_rate=V@sink,gauge_abs=V@abs(sink),adv_rate=rate(phys),mesh_rate=rate(mm),corr_rate=rate(corr),
                 solid_corr_rate=np.sum(V[full]*abs((corr[full]*gc[full]).sum(1))),
                 norm_ratio=magnitude(corr)[hot].max(initial=0)/max(1e-20,magnitude(phys).max()) if np.any(hot) else np.nan)
        out.append(row)
    df=pd.DataFrame(out);df.to_csv(name+'_transport.csv',index=False)
    return dict(job=name,min=df.Cmin.min(),max=df.Cmax.max(),vol=df.vol.iloc[-1]-df.vol.iloc[0],mat=df.Cvol.iloc[-1],mixed=df.intermediate_vol.iloc[-1],
        solid=df.solid_correction_mm_s.max(),cold=df.cold_correction_mm_s.max(),hot=df.hot_correction_mm_s.max(),
        **{k:np.trapezoid(df[k],t) for k in ('gauge_rate','gauge_abs','adv_rate','mesh_rate','corr_rate','solid_corr_rate')})
a=pd.DataFrame([calc(name) for name in sys.argv[1:]])
a.to_csv('transport_summary.csv',index=False)
print(a.set_index('job').T.round(7))
