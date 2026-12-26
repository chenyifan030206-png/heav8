from pathlib import Path
import numpy as np, pandas as pd,sys
from itertools import combinations
def get(job):
    d=np.load(job+'.npz');U=d['U'];t=d['t'];tet=d['tet']
    df=pd.read_csv(job+'.csv');q=pd.read_csv(job+'_checks.csv')
    assert abs(t[-1]-.12)<1e-9 and len(t)==61
    f=tet[(abs(U[12,0,tet])<1e-7).sum(axis=1)==3]
    faces=f[(abs(U[12,0,f])<1e-7)].reshape(-1,3)
    e=np.unique(np.sort(np.vstack([faces[:,p] for p in combinations(range(3),2)]),1),axis=0)
    pts=U[10:13,0].T
    mask=np.linalg.norm(pts[e].mean(1)-[.3,0,0],axis=1)<1.25
    h=np.linalg.norm(pts[e[:,0]]-pts[e[:,1]],axis=1)[mask]
    ii=np.unique(faces)
    vel=np.linalg.norm(U[4:7],axis=0)*1e3
    fl=U[7]
    i,k=np.unravel_index(np.where(fl<1.e-5,vel,-1).argmax(),vel.shape)
    pair=fl[i,tet[(tet==k).any(1)]]
    peak_v=vel.max()
    a=dict(job=job,n=len(pts),tet=len(tet),edges=len(h),med_h=np.median(h),p90_h=np.percentile(h,90),max_h=max(h),Tmax=df.Tmax_K.max(),Tmin=df.Tmin_K.min(),Tend=df.Tmax_K.iloc[-1],Tbase=q.max_T_z_le_0.max(),Vmax=peak_v,Vmelt=q.max_V_hot.max()*1.e3,Vs=q.max_V_solid.max()*1.e3,Vs_pct=q.max_V_solid.max()*1e5/peak_v,Vs_ms=t[i]*1e3,Vs_K=U[3,i,k],Vs_x=U[0,i,k],Vs_y=U[1,i,k],Vs_z=U[2,i,k],neighbor=pair.max(),Vbulk=q.solid_core_ms.max()*1.e3,Vcold=q.max_V_cold_1000K.max()*1.e3,max_cold_pre=vel[df.fl_max.values<1e-5].max(),melt_ms=t[(fl>=.01).any(1)][0]*1e3 if (fl>=.01).any() else np.nan,max_n_liq=(fl>=.99).sum(1).max(),max_liq_below_top=(fl[:,pts[:,2]<-1e-6]>=.99).sum(1).max(),liq_vol=df.liq_mm3.max(),mass_geom=df.feed_mm3.iloc[-1],mass_err=100*(df.feed_mm3.iloc[-1]/2.4-1),mat_vol=df.mat_m3.iloc[-1]*1e9,h_mm=df.h_mm.max(),h_dev=q.max_deviation_mm.max(),D1708=q.z1708_depth_um.max(),D1675=q.d1675_um.max(),Perr_pct=(df.absorbed_W/576-1).abs().max()*100,Emax_pct=df.balance_pct.abs().max(),Eend_pct=df.balance_pct.iloc[-1],min_J=q.min_vol_ratio.min(),kinRMS=q.kin_rms_mm_s.max(),kinMax=q.kin_max_mm_s.max(),netQ=q.net_flow_mm3_s.abs().max(),Qin=df.Qin_J.iloc[-1],Qout=df.Qout_J.iloc[-1],Estored=df.E_J.iloc[-1])
    return a,df,q
r=[get(j) for j in sys.argv[1:]]
pd.DataFrame([x[0] for x in r]).to_csv('summary.csv',index=False)
print(pd.DataFrame([x[0] for x in r]).set_index('job').T.round(6).to_string())
pairs=[]
for (a,d,q),(b,e,h) in combinations(r,2):
    assert np.allclose(d.s,e.s,rtol=0,atol=1e-9)
    dif=abs(d.Tmax_K-e.Tmax_K);depth=abs(a['D1708']-b['D1708'])
    pairs.append(dict(A=a['job'],B=b['job'],dTpeak=abs(a['Tmax']-b['Tmax']),dTtrace=dif.max(),dT_at_ms=d.s[dif.idxmax()]*1000,dTbase=abs(q.max_T_z_le_0-h.max_T_z_le_0).max(),dUpeak=abs(a['Vmax']-b['Vmax']),dUpeak_pct_of_B=100*abs(a['Vmax']/b['Vmax']-1),dUtrace=abs(d.Umax_ms-e.Umax_ms).max()*1e3,dDpeak_um=depth,dDtrace_um=abs(q.z1708_depth_um-h.z1708_depth_um).max(),dh_um=1000*abs(d.h_mm-e.h_mm).max(),dliq_mm3=abs(d.liq_mm3-e.liq_mm3).max(),dliq_pct=100*(a['liq_vol']/b['liq_vol']-1) if b['liq_vol'] else None))
if pairs:
    pd.DataFrame(pairs).to_csv('differences.csv',index=False)
    print(pd.DataFrame(pairs).round(4).to_string(index=False))

