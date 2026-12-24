import numpy as np,pandas as pd,sys
from itertools import combinations
from pathlib import Path
from scipy.special import erf
def metrics(job):
 data=np.load(job+'.npz');U=data['U'];tet=data['tet'];t=data['t']
 E=np.unique(np.sort(np.vstack([tet[:,p] for p in combinations(range(4),2)]),1),axis=0)
 b=tet[np.sum(abs(U[12,0,tet])<1e-7,axis=1)==3]
 f=b[abs(U[12,0,b])<1e-7].reshape(-1,3);idtop=np.unique(f)
 rows=[]
 for j,s in enumerate(t):
    x,y,z,T,u,v,w,fl,A,p,X,Y,Z=U[:,j,:];V=np.sqrt(u*u+v*v+w*w)
    h=20/np.sqrt(2*np.pi)/10*np.exp(-y*y/2)*(erf(x/np.sqrt(2))-erf((x-5*s)/np.sqrt(2)))
    assert max(abs(z[idtop]-h[idtop]))<1.e-5
    dhx=2/np.pi*(np.exp(-.5*(x*x+y*y))-np.exp(-.5*((x-5*s)**2+y*y)))
    dhy=-h*y
    un=(w-u*dhx-v*dhy)/np.sqrt(1+dhx**2+dhy**2)
    i,jj=E.T
    def cuts(val):
        a,b=E[(val[i]>=0)!=(val[jj]>=0)].T
        return a,b,-val[a]/(val[b]-val[a])
    a,b,r=cuts(z);T0=np.r_[T[z<=0],T[a]+r*(T[b]-T[a])]
    a,b,r=cuts(T-1708)
    dep=-min(np.r_[0,z[T>=1708],z[a]+r*(z[b]-z[a])])
    P=np.stack([x,y,z],1)[f];e=P[:,1:]-P[:,:1]
    B=np.cross(e[:,0],e[:,1]);da=np.linalg.norm(B,axis=1)/2
    NN=B/np.linalg.norm(B,axis=1)[:,None]
    grad=np.linalg.solve(np.concatenate([e,NN[:,None,:]],axis=1),np.column_stack([T[f[:,1]]-T[f[:,0]],T[f[:,2]]-T[f[:,0]],np.zeros(len(f))])[:,:,None])[:,:,0]
    vel=np.stack([u,v,w],1)[f].mean(1);liq=fl[f].mean(1)
    shear=(0 if job=="MF09" else -.00043)*1000*grad*liq[:,None]
    power=2.e-6*np.sum(da*np.sum(vel*shear,axis=1))
    c=P.mean(1)[:,:2]-[5*s,0];c=c/np.maximum(np.linalg.norm(c,axis=1)[:,None],1e-12)
    rad=np.sum(vel[:,:2]*c,axis=1);weight=da*(liq>=.5)
    radial=np.sum(rad*weight)/weight.sum() if weight.sum()>0 else np.nan
    outbound=np.sum((rad>0)*weight)/weight.sum() if weight.sum()>0 else np.nan
    vmax=V.argmax();peak=T.argmax()
    rows.append(dict(s=s,mean_radial_ms=radial,outward_area_fraction=outbound,max_V_cold_1000K=V[T<1000].max(initial=0),max_T_z_le_0=T0.max(),z1708_depth_um=1000*dep,max_V_solid=V[fl<1e-5].max(initial=0),max_V_hot=V[fl>.01].max(initial=0),max_abs_Un=max(abs(un[idtop])),speed_peak_x=x[vmax],speed_peak_y=y[vmax],speed_peak_z=z[vmax],T_peak_x=x[peak],T_peak_y=y[peak],T_peak_z=z[peak],speed_peak_liq=fl[vmax],mushy_plus_liquid_nodes=sum(fl>.01),liquid_nodes=sum(fl>=.99),surface_work_proxy_W=power,pressure_min=p.min(),pressure_max=p.max()))
 a=pd.DataFrame(rows)
 a.to_csv(job+'_checks.csv',index=False);print(job,a.iloc[-1].round(7).to_dict())
if __name__=='__main__':
 for j in sys.argv[1:]:metrics(j)

