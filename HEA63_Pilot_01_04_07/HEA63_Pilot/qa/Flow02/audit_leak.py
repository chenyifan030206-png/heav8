import numpy as np,pandas as pd
from pathlib import Path
rows=[]
for j in ['MF08','MF09','MF10','MF11','MF12read']:
 a=np.load('../Flow01/'+j+'.npz');U=a['U'];tet=a['tet'];v=np.linalg.norm(U[4:7],axis=0)
 for k,t in enumerate(a['t']):
    if k==0:continue
    x,y,z,T,u,vy,w,fl=U[:8,k];solid=fl<1e-5
    i=np.argmax(np.where(solid,v[k],-1))
    adjacent=tet[(tet==i).any(1)]
    isbulk=np.ones_like(solid);isbulk[tet[(fl[tet]>=1.e-5).any(1)]]=False
    rows.append(dict(job=j,t=t,peak=v[k].max(),leakage=v[k,i],bulk_speed=v[k,isbulk].max(initial=0),cold_speed=v[k,T<1000].max(initial=0),T=T[i],adjacent_max_fl=fl[adjacent].max(),node=i,x=x[i],y=y[i],z=z[i]))
a=pd.DataFrame(rows);a.to_csv('old_diagnostics.csv',index=False)
print(a.loc[a.groupby('job').leakage.idxmax()].round(6).to_string(index=False))
