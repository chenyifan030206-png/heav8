from pathlib import Path
from itertools import combinations
import sys,pandas as pd,numpy as np
def read(name):
    def df(k=''):return pd.read_csv(name+k+'.csv')
    a,b,c,d,e=df(),df('_checks'),df('_inside'),df('_interface'),df('_depth')
    data=np.load(name+'.npz');U=data['U'];tet=data['tet'];t=data['t']
    assert len(t)==61 and np.allclose(t,np.arange(61)*.002)
    for tab in [a,b,c,d,e]:assert np.allclose(tab.s,t)
    E=np.unique(np.sort(np.vstack([tet[:,p] for p in combinations(range(4),2)]),1),axis=0)
    X,Y,Z=U[10:13,0];top=E[(abs(Z[E])<1.e-7).all(axis=1)]
    top=top[((X[top].mean(1)-.3)**2+Y[top].mean(1)**2)<1.25**2]
    h=np.hypot(np.diff(X[top]),np.diff(Y[top]))*1e3
    out=dict(name=name,Ntet=len(tet),h_med_um=np.median(h),dz_um=-1000*Z[Z<-.000001].max(),Tmin=a.Tmin_K.min(),Tpeak=a.Tmax_K.max(),U_peak=1000*a.Umax_ms.max(),U_nodal=1e3*np.linalg.norm(U[4:7],axis=0).max(),Uq=c.sample_mm_s.max(),Uliq=c.liquid_mm_s.max(),Tbase=b.max_T_z_le_0.max(),d1675=b.d1675_um.max(),d1708=b.z1708_depth_um.max(),d1763=b.d1763um.max(),
        thick1708=e.thick_edge_1708_um.max(),height_mm=a.h_mm.max(),minJratio=b.min_vol_ratio.min(),fl_mm3=a.liq_mm3.max(),feed_mm3=a.feed_mm3.iloc[-1],weight_mm3=a.mat_m3.iloc[-1]*1e9,
        solid_mm_s=c.solid_mm_s.max(),near_mm_s=c.near_mm_s.max(),near_node_mm_s=1000*b.max_V_solid.max(),wrongP1=c.wrong_P1_solid_mm_s.max(),ext_mm_s=c.extension_solid_mm_s.max(),solid_samples=c.Nsolid.sum(),mixed=c.Nmixed.max(),
        kin_rms=b.kin_rms_mm_s.max(),flow_net_abs=b.net_flow_mm3_s.abs().max(),kinPowerAbsMax=d.Qkin_W.abs().max(),surfFluxError_J=np.trapezoid(d.Qsurface_net_W,t),
        Eerr_pct=a.balance_pct.abs().max(),end_pct=a.balance_pct.iloc[-1],power_pct=(a.absorbed_W/576-1).abs().max()*100,
        Qin_J=a.Qin_J.iloc[-1],Qout_J=a.Qout_J.iloc[-1],DeltaE_J=a.E_J.iloc[-1]-a.E_J.iloc[0],Eerr_J=a.balance_J.iloc[-1])
    return out,pd.DataFrame(dict(t=t,T=a.Tmax_K,U=1000*a.Umax_ms,Tbase=b.max_T_z_le_0,D=b.z1708_depth_um,D1675=b.d1675_um,thick=e.thick_edge_1708_um.fillna(0),H=a.h_mm,Vliq=a.liq_mm3))
x={j:read(j) for j in sys.argv[1:]}
table=pd.DataFrame([r[0] for r in x.values()])
table.to_csv('summary.csv',index=False)
print(table.set_index('name').T.round(6))
dif=[]
for j in list(x)[1:]:
    base=next(iter(x))
    p,q=x[base][1],x[j][1]
    r=dict(base=base,other=j)
    for col in p.columns[1:]:
        z=(p[col]-q[col]).abs()
        r.update({col+'_peak_diff':abs(p[col].max()-q[col].max()),col+'_trajectory':z.max(),col+'_when_ms':p.t[z.idxmax()]*1000})
    dif.append(r)
if dif:
    dx=pd.DataFrame(dif);dx.to_csv('convergence.csv',index=False)
    print(dx.set_index('other').T)

