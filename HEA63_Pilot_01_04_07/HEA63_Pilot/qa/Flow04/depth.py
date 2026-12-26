from basis import evaluate,phase,support
"""Diagnostics along edges of affine tetrahedra. Edge maxima use the solved vector field."""
from pathlib import Path
import numpy as np,pandas as pd,sys
from itertools import combinations
import matplotlib.tri as tri
def run(name):
    data=np.load(name+'.npz');tet=data['tet'];t=data['t'];U=data['U']
    E=np.unique(np.sort(np.vstack([tet[:,p] for p in combinations(range(4),2)]),1),axis=0)
    i,j=E.T
    Z=U[12,0];f=tet[(abs(Z[tet])<1e-7).sum(axis=1)==3]
    f=f[abs(Z[f])<1e-7].reshape(-1,3)
    nodes,I=np.unique(f,return_inverse=True);I=I.reshape(-1,3)
    curves=[]
    for k,s in enumerate(t):
        x,y,z,T,u,v,w,L,A,p,X,Y,Z=U[:13,k]
        pts=np.stack((x,y,z),1);V=np.stack((u,v,w),1)*1000
        neg=np.linalg.det(pts[nodes][I][:,1:,:2]-pts[nodes][I][:,:1,:2])<0
        I[neg]=I[neg][:,[0,2,1]]
        surf=tri.LinearTriInterpolator(tri.Triangulation(x[nodes],y[nodes],I),z[nodes])
        row=dict(s=s)
        for lev in (1550,1650,1675,1708,1763.25):
            a,b=E[(T[i]>=lev)!=(T[j]>=lev)].T
            if not len(a):continue
            r=((lev-T[a])/(T[b]-T[a]))[:,None]
            vel=1000*evaluate(name,U,k,s,lambda v:v[a]+r[:,0]*(v[b]-v[a]));pc=pts[a]+r*(pts[b]-pts[a])
            im=np.linalg.norm(vel,axis=1).argmax()
            if lev==1650:
                dd=(pts[b[im]]-pts[a[im]])
                row.update(dx=dd[0],dy=dd[1],dz=dd[2],edge_mm=np.linalg.norm(dd),nodeA=a[im],nodeB=b[im],Ta=T[a[im]],Tb=T[b[im]],Ua=np.linalg.norm(V[a[im]]),Ub=np.linalg.norm(V[b[im]]),interp=r[im,0],U1650=np.linalg.norm(vel[im]),ux=vel[im,0],uy=vel[im,1],uz=vel[im,2],x=pc[im,0],y=pc[im,1],z=pc[im,2])
            if lev>=1675:
                near=surf(pc[:,0],np.maximum(0,pc[:,1]))
                row['thick_edge_'+str(int(lev))+'_um']=np.ma.max((near-pc[:,2])*1000)
                row['low_'+str(int(lev))+'_um']=pc[:,2].min()*1000
        curves.append(row)
    d=pd.DataFrame(curves);d.to_csv(name+'_depth.csv',index=False)
    chk=pd.read_csv(name+'_interface.csv')
    assert np.allclose(d.U1650.fillna(0),chk.v1650)
    mx=d.loc[d.U1650.idxmax()].to_dict()
    for key in d.columns:
        if key.startswith('thick'):mx['max_'+key]=d[key].max()
        if key.startswith('low'):mx['min_'+key]=d[key].min()
    return dict(job=name,**mx)
out=pd.DataFrame([run(s) for s in sys.argv[1:]])
out.to_csv('witness.csv',index=False)
print(out.set_index('job').T.round(5).to_string())

