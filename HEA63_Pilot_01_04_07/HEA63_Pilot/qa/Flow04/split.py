"""Geometrically split the exported P1 mesh and independently integrate the restricted velocity."""
from basis import support
import numpy as np,pandas as pd,sys
from scipy.special import roots_jacobi
from itertools import product

def rule(n):
    indices=np.array(list(product(range(n),repeat=3))).T
    a=np.ones(n**3);w=a.copy();P=[]
    for k,ids in zip((2,1,0),indices):
        r,h=roots_jacobi(n,k,0);b=(1+r[ids])*.5
        P.append(a*b);a=a*(1-b);w*=h[ids]/h.sum()
    P.append(a)
    return np.stack(P),w

def bodies(s):
    # s positive on requested side. Barycentric vertices of hot solid polyhedra.
    for k in range(1,5):
        m=(s>0).sum(1)==k
        if not m.any():continue
        i=np.argsort(-s[m],axis=1);t=np.take_along_axis(s[m],i,axis=1);p=np.eye(4)[i]
        def edge(a,b):
            r=t[:,a]/(t[:,a]-t[:,b])
            return p[:,a]+r[:,None]*(p[:,b]-p[:,a])
        def block(*v):return m,np.stack(v,axis=1)
        if k==4:yield m,p
        if k==1:yield block(p[:,0],edge(0,1),edge(0,2),edge(0,3))
        if k==2:
            u,v,w,z=edge(0,2),edge(0,3),edge(1,2),edge(1,3)
            yield block(p[:,0],p[:,1],u,v)
            yield block(p[:,1],u,v,z)
            yield block(p[:,1],u,w,z)
        if k==3:
            a,b,c=edge(0,3),edge(1,3),edge(2,3)
            yield block(p[:,0],p[:,1],p[:,2],c)
            yield block(p[:,0],p[:,1],b,c)
            yield block(p[:,0],a,b,c)

def patch():
    rng=np.random.default_rng(5)
    s=np.r_[rng.normal(size=(1000,4)),[[-1,1,1e-10,-1e-10],[1,1,1,-1e-8],[-1,-1,-1,1e-8]]]
    P,w=rule(4)
    for power in (0,1,2):
        a=np.zeros(len(s))
        for side in (s,-s):
            for m,C in bodies(side):
                a[m]+=abs(np.linalg.det(C))*(((C.transpose(0,2,1)@P)[:,0,:]**power)@w)
        err=abs(a-[1,.25,.1][power]).max()
        print('complement',len(s),power,err);assert err<1e-12
def run(name):
    z=np.load(name+'.npz');tet=z['tet'];t=z['t'];U=z['U'];out=[]
    rules=[rule(n) for n in (2,4)]
    for k,tm in enumerate(t):
        I=tet[(U[3,k,tet]>1675).any(1)]
        a=U[:,k,I];s=a[3]-1675
        V=abs(np.linalg.det((a[:3,:,1:]-a[:3,:,:1]).transpose(1,2,0)))/3
        h=0.;q=np.zeros(2);maxcold=0.;vol=np.zeros(len(s))
        for sign in (1,-1):
            for m,C in bodies(sign*s):
                frac=abs(np.linalg.det(C));vol[m]+=frac
                W=V[m]*frac
                if sign>0:h+=W.sum()
                for j,(P,w) in enumerate(rules):
                    R=C.transpose(0,2,1)@P
                    def f(i):return np.einsum('ij,ijk->ik',a[i,m],R)
                    assert ((f(3)-1675)*sign>=-1e-8).all() and np.allclose(R.sum(1),1)
                    B=support(name,f(10),f(11),f(2),f(3),tm,f(8))
                    vel2=1e4*B**2*(f(13)**2+f(14)**2+f(15)**2)
                    if sign>0:q[j]+=W@(vel2@w)
                    else:maxcold=max(maxcold,vel2.max(initial=0)**.5)
        er=abs(vol-1).max(initial=0);assert er<1e-9
        out.append(dict(s=tm,hot_mm3=h,int2=q[0],int4=q[1],solid_max=maxcold,partition_err=er))
    d=pd.DataFrame(out)
    inside=pd.read_csv(name+'_inside.csv')
    if 'HOT_M3' in inside:
        d['hot_abs_diff_mm3']=abs(d.hot_mm3-1e9*inside.HOT_M3)
        d['solver_int']=1e15*inside.VELINT3
        d['solver_solid_int']=1e15*inside.VELINT2
    d.to_csv(name+'_subcells.csv',index=False)
    print(name,d.max().to_dict())
    print('integrals',[(x,np.trapezoid(d[x],t))for x in ('int2','int4','solver_int')if x in d])
patch()
for name in sys.argv[1:]:run(name)

