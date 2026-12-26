import sys,pandas as pd,numpy as np
a=[]
for name in sys.argv[1:]:
    d=np.load(name+'.npz');U=d['U'];t=d['t'];tet=d['tet'];q=pd.read_csv(name+'.csv')
    m=U[8]
    x=dict(name=name,steps=len(t),min=m.min(),max=m.max(),Tmin=U[3].min(),Tmax=U[3].max(),peak_mm_s=1000*np.linalg.norm(U[4:7],axis=0).max(),target=20*t[-1],geometry=q.feed_mm3.iloc[-1],material=q.mat_m3.iloc[-1]*1e9,max_dev=abs(q.mat_m3*1e9-20*t).max(),min_liquid=U[7].min(),max_liquid=U[7].max(),energy_abs_pct=q.balance_pct.abs().max(),n_below=int((m< -1e-10).sum()),n_above=int((m>1+1e-10).sum()))
    a.append(x)
print(pd.DataFrame(a).set_index('name').T.round(8))
pd.DataFrame(a).to_csv('material_check.csv',index=False)
