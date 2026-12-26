from basis import evaluate,phase,support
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
    x,y,z,T,u,v,w,fl,A,p,X,Y,Z=U[:13,j,:];V=np.sqrt(u*u+v*v+w*w)
    h=20/np.sqrt(2*np.pi)/10*np.exp(-y*y/2)*(erf(x/np.sqrt(2))-erf((x-5*s)/np.sqrt(2)))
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
    NN*=np.sign(NN[:,2,None])
    rhs=(20/(2*np.pi)*np.exp(-.5*((P[:,:,0]-5*s)**2+P[:,:,1]**2))).mean(1)*NN[:,2]
    im=max(0,j-1);ip=min(len(t)-1,j+1)
    mvel=(U[:3,ip]-U[:3,im]).T/(t[ip]-t[im])*.001
    vctr=evaluate(job,U,j,s,lambda a:a[f].mean(1))
    kerr=1000*((mvel[f].mean(1)-vctr)*NN).sum(1)-rhs
    kin=np.sqrt(np.sum(da*kerr**2)/da.sum())
    veln=(vctr*NN).sum(1)
    surfnet=2*1000*np.sum(da*veln)
    bulk=np.ones(len(x),bool);bulk[tet[(fl[tet]>=1.e-5).any(1)]]=False
    pts=np.stack((x,y,z),1)[tet];J=np.linalg.det(pts[:,1:]-pts[:,:1])
    if j==0:J0=J.copy()
    assert (J/J0>0).all()
    act=fl>.01
    det=abs(J)
    vt=V[tet]
    solid=tet[bulk[tet].all(1)]
    uvol=(vt**2).mean(1)
    solidke=(uvol*det*(fl[tet]<1e-5).all(1)).sum()/max(1e-30,(uvol*det).sum())
    dp=[]
    for lev in (1675,1708,1763.25):
        ia,ib,mix=cuts(T-lev)
        dp.append(-1000*min(np.r_[0,z[T>=lev],z[ia]+mix*(z[ib]-z[ia])]))
    grad=np.linalg.solve(np.concatenate([e,NN[:,None,:]],axis=1),np.column_stack([T[f[:,1]]-T[f[:,0]],T[f[:,2]]-T[f[:,0]],np.zeros(len(f))])[:,:,None])[:,:,0]
    vel=vctr;liq=fl[f].mean(1)
    shear=(0 if job.endswith("off") else -.00043)*1000*grad*np.mean(np.minimum(1,np.maximum(0,(T[f]-1675)/70)),1)[:,None]
    power=2.e-6*np.sum(da*np.sum(vel*shear,axis=1))
    c=P.mean(1)[:,:2]-[5*s,0];c=c/np.maximum(np.linalg.norm(c,axis=1)[:,None],1e-12)
    rad=np.sum(vel[:,:2]*c,axis=1);weight=da*(liq>=.5)
    radial=np.sum(rad*weight)/weight.sum() if weight.sum()>0 else np.nan
    outbound=np.sum((rad>0)*weight)/weight.sum() if weight.sum()>0 else np.nan
    vmax=V.argmax();peak=T.argmax()
    rows.append(dict(s=s,mean_radial_ms=radial,outward_area_fraction=outbound,max_V_cold_1000K=V[T<1000].max(initial=0),max_T_z_le_0=T0.max(),z1708_depth_um=1000*dep,max_V_solid=V[fl<1e-5].max(initial=0),max_V_hot=V[fl>.01].max(initial=0),normal_vel_ms=abs(veln).max(),kin_rms_mm_s=kin,kin_max_mm_s=abs(kerr).max(),net_flow_mm3_s=surfnet,solid_core_ms=V[bulk].max(initial=0),cold_Tmax500_ms=V[T<500].max(initial=0),nodal_solid_ke_proxy=solidke,min_vol_ratio=(J/J0).min(),max_deviation_mm=abs(z[idtop]-h[idtop]).max(),d1675_um=dp[0],d1763um=dp[2],speed_peak_x=x[vmax],speed_peak_y=y[vmax],speed_peak_z=z[vmax],T_peak_x=x[peak],T_peak_y=y[peak],T_peak_z=z[peak],speed_peak_liq=fl[vmax],mushy_plus_liquid_nodes=sum(fl>.01),liquid_nodes=sum(fl>=.99),surface_work_proxy_W=power,pressure_min=p.min(),pressure_max=p.max()))
 a=pd.DataFrame(rows)
 a.to_csv(job+'_checks.csv',index=False);print(job,a[['max_V_solid','solid_core_ms','max_V_cold_1000K','max_V_hot','kin_rms_mm_s','max_deviation_mm','max_T_z_le_0','d1675_um','z1708_depth_um']].max().round(8).to_dict())
if __name__=='__main__':
 for j in sys.argv[1:]:metrics(j)
