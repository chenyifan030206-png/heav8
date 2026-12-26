from basis import evaluate,phase
import numpy as np,pandas as pd,sys,json
from pathlib import Path
from itertools import product
Q=np.array([q for q in product(range(7),repeat=4) if sum(q)==6],float).T
Q=(Q+.25)/7
def audit(job):
    data=np.load(job+'.npz');U=data['U'];tet=data['tet'];t=data['t']
    rows=[]
    for i,s in enumerate(t):
        x,y,z,T,u,v,w,f,A,p,X,Y,Z=U[:13,i]
        lerr=abs(phase(job,X,Y,z,T,s,A)-f).max()
        verr=abs(evaluate(job,U,i,s,lambda a:a)-U[4:7,i].T).max()
        assert lerr<1e-7 and verr<1e-7,(i,lerr,verr)
        idx=tet[(T[tet].max(1)>1675)]
        cut=T[idx].min(1)<1675
        def at(a):return a[idx]@Q
        temp=at(T);S=temp<=1675
        fl=phase(job,at(X),at(Y),at(z),temp,s,at(A))
        vel=evaluate(job,U,i,s,at)*1000
        speed=np.linalg.norm(vel,axis=-1)
        ext=100*np.linalg.norm(np.stack([at(a) for a in U[13:16,i]]),axis=0)
        naive=1000*np.linalg.norm(np.stack([at(a) for a in (u,v,w)]),axis=0)
        P=np.stack([x,y,z],axis=1)[idx];V=abs(np.linalg.det(P[:,1:]-P[:,:1]))/3
        rms=np.sqrt((V@(speed**2*S).mean(1))/max(1.e-24,V@S.mean(1)))
        rows.append(dict(s=s,Nmixed=sum(cut),Nsolid=S.sum(),Nsample=S.size,phase_error=lerr,nodal_v_error_ms=verr,
            solid_mm_s=speed[S].max(initial=0),solid_rms_mm_s=rms,f0_mm_s=speed[fl==0].max(initial=0),near_mm_s=speed[fl<1.e-5].max(initial=0),
            liquid_mm_s=speed[fl>=.99].max(initial=0),hot_mm_s=speed[fl>.01].max(initial=0),sample_mm_s=speed.max(initial=0),
            extension_solid_mm_s=ext[S].max(initial=0),wrong_P1_solid_mm_s=naive[S].max(initial=0)))
    d=pd.DataFrame(rows)
    path=Path('../../jobs')/(job+'re')/'console.log'
    if path.exists():
        for ln in path.read_text().splitlines():
            if ln.startswith(('HOT_M3','MIX_M3','VELINT')):
                k,v=ln.split(' ',1);d[k]=json.loads(v)
    d.to_csv(job+'_inside.csv',index=False)
    print(job,d.max().to_dict())
for j in sys.argv[1:]:audit(j)
