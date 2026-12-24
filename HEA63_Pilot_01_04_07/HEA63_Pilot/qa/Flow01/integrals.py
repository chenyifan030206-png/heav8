"""Secondary quadrature on COMSOL Eval straight tetrahedra; not a new thermal solve."""
import numpy as np,pandas as pd,sys
from scipy.special import erf
from pathlib import Path
m=Path('../../materials')
def func(file):
    tab=np.loadtxt(m/(file+'.txt'))
    return lambda T:np.interp(T,*tab.T)
ha,hs,fa,fs=[func(k+l) for l in ('hRel','fL') for k in ('A/nominal/A_','SS316L/SS316L_prior_')]
def wts(n):
    x,w=np.polynomial.legendre.leggauss(n)
    u,v,r=np.meshgrid(*([(x+1)/2]*3),indexing='ij')
    f=np.stack([1-u,u*(1-v),u*v*(1-r),u*v*r],axis=-1).reshape(-1,4)
    weights=(6/8*np.einsum('i,j,k->ijk',w,w,w)*u*u*v).ravel()
    assert abs(weights.sum()-1)<1e-9
    return f,weights
def fields(x,y,z,T,s):
    h=20/np.sqrt(2*np.pi)/10*np.exp(-y*y/2)*(erf(x/np.sqrt(2))-erf((x-5*s)/np.sqrt(2)))
    r=z/.08
    f=np.where(r>=1,1,np.where(r<=-1,0,.5+15*r/16-5*r**3/8+3*r**5/16))
    g=f*(1-np.exp(-h/.04))
    E=(7904*(1-g)+7868.878612*g)*(hs(T)*(1-g)+ha(T)*g)
    fl=fs(T)*(1-g)+fa(T)*g
    return E,fl,g
rows=[]
for name in sys.argv[1:]:
    data=np.load(name+'.npz');U=data['U'][:,-1];s=data['t'][-1];tet=data['tet']
    a=pd.read_csv(name+'.csv').iloc[-1]
    _,fl,g=fields(*U[:4],s)
    err=max(abs(fl-U[7]).max(),abs(g-U[8]).max())
    assert err<1e-5,err
    for n in (3,6):
        mat,w=wts(n)
        E,L,V,M=np.zeros(4)
        for ids in np.array_split(tet,20):
            p=U[:4,ids].transpose(1,2,0)
            vol=np.abs(np.linalg.det(p[:,1:,:3]-p[:,:1,:3]))/3
            q=np.einsum('ij,kjl->lki',mat,p)
            e,l,g=fields(*q,s)
            E+=vol@(e@w)*1e-9;L+=vol@(l@w);V+=vol.sum();M+=vol@(g@w)
        rows.append(dict(name=name,order=n,node_check=err,E_J=E,liq_mm3=L,mat_mm3=M,feed_mm3=V-216,E_rel_pct=100*(E-a.E_J)/a.E_J,liq_rel_pct=100*(L-a.liq_mm3)/a.liq_mm3,balance_pct=100*(E+a.Qout_J-a.Qin_J)/a.Qin_J))
r=pd.DataFrame(rows);print(r.round(6).to_string(index=False));r.to_csv('integrals.csv',index=False)

