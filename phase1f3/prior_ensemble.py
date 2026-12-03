"""Train-only transforms, complete bases and fixed globally consistent kernels."""
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.preprocessing import PolynomialFeatures
class Basis:
    def __init__(self,x,kind,d=None,match_df=None):
        self.mean=x.mean(0);self.sd=x.std(0)
        self.sd=np.where(self.sd>1e-10,self.sd,1.)
        self.poly=kind in ("P2","P3")
        a=self.expand(x)
        self.center=a.mean(0)
        _,s,v=np.linalg.svd(a-self.center,full_matrices=False)
        self.vec=v[s>max(1e-10,s[0]*1e-10)] if len(s) else v
        if d is not None:self.vec=self.vec[:d]
        z=(a-self.center)@self.vec.T
        self.var=max(np.mean(np.sum(z*z,axis=1)),1e-12)
        self.spec=np.linalg.svd(z,compute_uv=False)**2/self.var
        self.scale=1.
        if match_df is not None and self.spec.sum()>0:
            low,high=0.,1.
            def df(t):return np.sum(t*self.spec/(t*self.spec+.15**2))
            while df(high)<match_df and high<1e8:high*=2
            for _ in range(60):
                mid=(low+high)/2
                if df(mid)<match_df:low=mid
                else:high=mid
            self.scale=(low+high)/2
    def expand(self,x):
        z=(x-self.mean)/self.sd
        return PolynomialFeatures(2,include_bias=False).fit_transform(z) if self.poly else z
    def features(self,x):
        return ((self.expand(x)-self.center)@self.vec.T)/np.sqrt(self.var)*np.sqrt(self.scale)
    def df(self):
        s=self.spec*self.scale
        return np.sum(s/(s+.15**2))
def matern(a,b,l,nu):
    t=np.sqrt(2*nu)*cdist(a,b)/l
    return (1+t+(t*t/3 if nu==2.5 else 0))*np.exp(-t)
def kernel(raw,phy,node,scalers):
    raw=(raw-scalers[0])/scalers[1]
    phy=(phy-scalers[2])/scalers[3]
    n=node
    if n.family=="P0": return matern(raw,raw,n.length,n.nu)*n.variance
    if n.family=="P1": return matern(phy,phy,n.length,n.nu)*n.variance
    if n.family=="P4": return n.variance*((1-n.weight)*matern(raw,raw,n.length,n.nu)+n.weight*matern(phy,phy,n.length,n.nu))
    b=scalers[4] if n.family=="P2" else scalers[5]
    z=b.features((raw if n.family=="P2" else phy)*scalers[1 if n.family=="P2" else 3]+scalers[0 if n.family=="P2" else 2])
    return n.variance*(.2+z@z.T)
