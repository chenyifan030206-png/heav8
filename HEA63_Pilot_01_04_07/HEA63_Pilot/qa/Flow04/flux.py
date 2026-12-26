import numpy as np,pandas as pd,sys
from basis import evaluate
from scipy.special import roots_jacobi
def triangle(n):
    r,w=roots_jacobi(n,1,0);s,h=roots_jacobi(n,0,0)
    r,s=np.meshgrid((r+1)/2,(s+1)/2)
    return np.stack((r,(1-r)*s,(1-r)*(1-s))).reshape(3,-1),np.outer(h,w).ravel()/4
def check(job):
    d=np.load(job+'.npz'); U=d['U'];t=d['t'];tet=d['tet']; Z=U[12,0]
    f=tet[(abs(Z[tet])<1.e-7).sum(axis=1)==3]
    f=f[abs(Z[f])<1.e-7].reshape(-1,3)
    mesh=np.gradient(U[:3],t,axis=1,edge_order=2)
    frame=[]
    g,w=triangle(8)
    for i,s in enumerate(t):
        x,y,z,T,u,v,zv,fl,A,p=U[:10,i]
        pts=U[:3,i].T[f]
        a=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
        a*=np.sign(a[:,2:3])
        area=np.linalg.norm(a,axis=1); normal=a/area[:,None]
        def op(v):return v[f]@g
        V=evaluate(job,U,i,s,op)*1000
        M=np.stack([op(q) for q in mesh[:,i]],axis=-1)
        def norm(v):return np.einsum('ijk,ik->ij',v,normal)
        vn=norm(V); vt=np.linalg.norm(V-vn[:,:,None]*normal[:,None,:],axis=-1)
        cold=op(T)<=1675
        feed=20/(2*np.pi)*np.exp(-.5*((op(x)-5*s)**2+op(y)**2))*normal[:,2:3]
        R=norm(M)-vn-feed
        def quad(z):return area@(z@w)
        frame.append(dict(s=s,cold_normal=abs(vn[cold]).max(initial=0),cold_tangent=vt[cold].max(initial=0),
                     normal_peak=abs(vn).max(),tangent_peak=vt.max(),pressure_min_Pa=p.min(),pressure_max_Pa=p.max(),mesh_rate=quad(norm(M)),liquid_rate=quad(vn),feed_rate=quad(feed),residual=quad(R),rms=np.sqrt(quad(R**2)/area.sum())))
    df=pd.DataFrame(frame)
    out=dict(name=job)
    for k in ['mesh_rate','liquid_rate','feed_rate','residual']:out[k+'_mm3']=np.trapezoid(df[k],t)
    for k in ['rms','cold_normal','cold_tangent','normal_peak','tangent_peak']:out[k+'_mm_s']=df[k].max()
    out['min_Pa']=df.pressure_min_Pa.min();out['max_Pa']=df.pressure_max_Pa.max()
    df.to_csv(job+'_flux.csv',index=False)
    return out
out=pd.DataFrame([check(job) for job in sys.argv[1:]])
out.to_csv('flux.csv',index=False);print(out.set_index('name').T.round(6))
