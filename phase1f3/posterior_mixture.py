import numpy as np
from scipy.special import logsumexp
from scipy.stats import norm
from phase1f2.structured_inference.likelihood import logpdf
class Mixture:
    def __init__(self,weights,means,covs):
        self.w=np.asarray(weights); self.m=np.asarray(means);self.c=np.asarray(covs)
    def mean(self): return self.w@self.m
    def marginal(self,i):
        return Mixture(self.w,self.m[:,i],self.c[:,i,:][:,:,i])
    def sample(self,n,rng):
        ids=rng.choice(len(self.w),size=n,p=self.w)
        result=np.empty((n,self.m.shape[1]))
        for i in np.unique(ids):
            result[ids==i]=rng.multivariate_normal(self.m[i],self.c[i],sum(ids==i))
        return result
    def log_density(self,y):
        return float(logsumexp([logpdf(y,m,c) for m,c in zip(self.m,self.c)],b=self.w))
    def scores(self,y):
        s=np.sqrt(np.diagonal(self.c,axis1=1,axis2=2)); m=self.m; w=self.w
        def aa(a,b):
            z=a/b
            return 2*b*norm.pdf(z)+a*(2*norm.cdf(z)-1)
        crps=w@aa(y-m,s)-.5*np.einsum("i,j,ijk->k",w,w,aa(m[:,None]-m[None,:],np.hypot(s[:,None],s[None,:])))
        limits=[]
        for prob in (.05,.95):
            lo=np.min(m-9*s,axis=0);hi=np.max(m+9*s,axis=0)
            for _ in range(26):
                mid=(lo+hi)*.5; bb=w@norm.cdf((mid-m)/s)<prob
                lo,hi=np.where(bb,mid,lo),np.where(bb,hi,mid)
            limits.append((lo+hi)*.5)
        l,u=limits;e=self.mean()-y
        return dict(MAE=np.mean(abs(e)),RMSE=np.mean(e*e)**.5,NLL=-self.log_density(y)/len(y),
                    CRPS=crps.mean(),coverage90=np.mean((y>=l)&(y<=u)),width90=np.mean(u-l),
                    R2=1-(e@e)/np.sum((y-y.mean())**2) if np.std(y)>0 else None)
