from pathlib import Path
import numpy as np, pandas as pd, sys, json,hashlib
D=Path('../../jobs')
R=[]
for k in sys.argv[1:]:
    a=np.load(k+'.npz')
    x=a['U'];t=a['t']; f=pd.read_csv(k+'.csv')
    m=pd.read_csv(k+'_checks.csv')
    assert abs(t[-1]-.12)<1e-8 and len(t)==61 and x.shape[:2]==(13,61)
    assert np.max(abs(x[3].max(1)-f.Tmax_K))<1e-6
    assert np.max(abs(x[3].min(1)-f.Tmin_K))<1e-6
    assert np.max(abs(np.linalg.norm(x[4:7],axis=0).max(1)-f.Umax_ms))<1e-6
    if k=='MF08':base=x[:3].copy();mesh=a['tet'];ref=f.copy()
    if k!='MF10':
        assert np.array_equal(a['tet'],mesh)
        assert abs(x[:3]-base).max()<1.e-6
    if k=='MF09':
        assert (D/k/'Build.java').read_bytes()==(D/'MF08/Build.java').read_bytes().replace(b'-0.00043[N/(m*K)]',b'0[N/(m*K)]')
    R.append(dict(job=k,mesh_tets=len(a['tet']),steps=len(t),Tmin_K=f.Tmin_K.min(),Tpeak_K=f.Tmax_K.max(),peak_ms=1000*t[f.Tmax_K.idxmax()],Upeak_mm_s=f.Umax_ms.max()*1e3,Tend_K=f.Tmax_K.iloc[-1],Uend_mm_s=f.Umax_ms.iloc[-1]*1000,V_L_end_mm3=f.liq_mm3.iloc[-1],Usolid_peak_mm_s=m.max_V_solid.max()*1e3,Ucold_peak_mm_s=m.max_V_cold_1000K.max()*1e3,Un_peak_mm_s=m.max_abs_Un.max()*1e3,SSpeak_K=m.max_T_z_le_0.max(),d1708_um=abs(m.z1708_depth_um.max()),energy_end_pct=f.balance_pct.iloc[-1],max_energy_error_pct=f.balance_pct.abs().max(),power_error_pct=(abs(f.absorbed_W-576)/5.76).max(),Vgrow_end_mm3=f.feed_mm3.iloc[-1],radial_end_mm_s=1000*m.mean_radial_ms.iloc[-1],outward_end=m.outward_area_fraction.iloc[-1],max_delta_Tmax_K=abs(f.Tmax_K-ref.Tmax_K).max()))
df=pd.DataFrame(R);df.to_csv('sensitivity.csv',index=False);print(df.set_index('job').T.round(5).to_string())

