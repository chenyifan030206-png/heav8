"""Query-invariant conditioning, exact Matérn margins, fixed directional factors."""
import numpy as np
from scipy.linalg import cholesky,solve_triangular
from scipy.special import softmax,logsumexp
from phase1f3.posterior_mixture import Mixture
from phase1f3.prior_ensemble import matern
from phase1f3.hyperparameter_quadrature import nodes
from phase1f2.structured_inference.covariance_reference import condition
from phase1f2.structured_inference.likelihood import logpdf
from .contracts import concat
from .common import CFG

def marginal_correlation(t):
    m=np.eye(5)
    m[:2,:2]=[[1,.15],[.15,1]]
    if t:
        m[2:,2:]=[[1,.2,-.15],[.2,1,.10],[-.15,.10,1]]
    return m

def physical_directions():
    # Raw normalized log order: P, v, q. E, M and equal-line-input speed.
    return np.array([[1,0,0],[0,0,1],[1,1,1]],float)

class Model:
    def fit(self,context,contract,config):
        q=context.query
        sel=np.isfinite(context.y)
        self.h=q.take(sel);self.y=context.y[sel]
        self.cfg=config.copy();self.mode=contract
        n=q.x.shape[1]
        idx=np.unique(self.h.recipe,return_index=True)[1]
        self.center=self.h.x[idx].mean(0) if len(idx) else np.zeros(n)
        d=self.h.x[idx].std(0) if len(idx) else np.ones(n)
        self.scale=np.where(d>1e-9,d,1)
        self.mu=np.zeros(5);self.sd=np.ones(5)
        for i in range(5):
            yes=self.h.response==i
            avg=[self.y[yes&(self.h.recipe==k)].mean() for k in np.unique(self.h.recipe[yes])]
            if avg:
                self.mu[i]=np.mean(avg);self.sd[i]=max(np.std(avg),1e-6) if len(avg)>1 else 1.
        self.r=marginal_correlation(config.get("joint_t",False))
        direction=np.asarray(config.get("direction",np.eye(n)[0]),float)
        u=direction/self.scale;u=u/max(np.linalg.norm(u),1e-12)
        step=config.get("step",.5)
        self.anchors=np.stack([-step*u/2,step*u/2])
        self.pairs=config.get("pairs",[(0,2)])
        self.nodes=tuple(config.get("nodes",nodes(("P0",))))
        self.rhos=tuple(config.get("rhos",[0.]))
        self.prior=np.asarray(config.get("rho_prob",np.repeat(1/len(self.rhos),len(self.rhos))))
        self.fitted_evidence,self.conditional=self._log_weights(self.h,self.y)
        return self
    def _kernel(self,q,a,node,rho,pair):
        x=(q.x-self.center)/self.scale;z=(a.x-self.center)/self.scale
        go=matern(x,z,node.length,node.nu)
        c=self.r[np.ix_(q.response,a.response)]*go
        if rho==0:return c*node.variance
        cross=(q.response[:,None]<2)!=(a.response[None,:]<2)
        if self.cfg.get("global",False):
            qidx,tidx=pair
            left=np.where(q.response<2,self.r[q.response,qidx],self.r[q.response,tidx])
            right=np.where(a.response<2,self.r[a.response,qidx],self.r[a.response,tidx])
            return node.variance*(c+rho*cross*go*np.outer(left,right))
        anchor=matern(self.anchors,self.anchors,node.length,node.nu)
        v=max(anchor[0,0]+anchor[1,1]-2*anchor[0,1],1e-12)**.5
        f=np.diff(matern(x,self.anchors,node.length,node.nu),axis=1)[:,0]/v
        g=np.diff(matern(z,self.anchors,node.length,node.nu),axis=1)[:,0]/v
        qidx,tidx=pair
        left=np.where(q.response<2,self.r[q.response,qidx],self.r[q.response,tidx])
        right=np.where(a.response<2,self.r[a.response,qidx],self.r[a.response,tidx])
        return node.variance*(c+rho*cross*np.outer(f*left,g*right))
    def _log_weights(self,h,y):
        z=(y-self.mu[h.response])/self.sd[h.response]
        ix=h.response<2
        result=[];cond=[]
        for node in self.nodes:
            for k,rho in enumerate(self.rhos):
                for pair in self.pairs:
                    a=self._kernel(h,h,node,rho,pair)+np.eye(len(z))*node.noise**2
                    # Same standardized labels, hypernode, means, and observation noise for both terms.
                    low=logpdf(z[ix],np.zeros(ix.sum()),a[np.ix_(ix,ix)])
                    full=logpdf(z,np.zeros(len(z)),a)
                    cond.append(full-low)
                    result.append(low+cond[-1]+np.log(self.prior[k]/len(self.pairs)/len(self.nodes)))
        return np.asarray(result),np.asarray(cond)
    def posterior(self,query_x,query_evidence=None):
        q=query_x;h=self.h;y=self.y
        weights=self.fitted_evidence.copy()
        if np.intersect1d(h.recipe,q.recipe).size:
            raise ValueError("Query contains a fitted recipe")
        if query_evidence is not None:
            ev=query_evidence.admitted(self.mode)
            if np.intersect1d(h.recipe,ev.query.recipe).size:
                raise ValueError("Duplicate historical and conditional recipe")
            h=concat(h,ev.query);y=np.r_[y,ev.y]
            if len(ev.y):weights,_=self._log_weights(h,y)
        w=softmax(weights)
        if self.cfg.get("maximum_likelihood"): w=np.eye(len(w))[np.argmax(w)]
        m=[];latent=[];future=[]
        z=(y-self.mu[h.response])/self.sd[h.response]
        mu=self.mu[q.response];sd=self.sd[q.response]
        for node in self.nodes:
            for rho in self.rhos:
                for pair in self.pairs:
                    k=self._kernel(h,h,node,rho,pair)+np.eye(len(z))*node.noise**2
                    a,b=condition(z,np.zeros(len(z)),np.zeros(len(q.response)),k,
                                  self._kernel(q,h,node,rho,pair),self._kernel(q,q,node,rho,pair))
                    m.append(mu+sd*a);latent.append(b*np.outer(sd,sd))
                    future.append(latent[-1]+np.diag((sd*node.noise)**2))
        return Mixture(w,m,latent),Mixture(w,m,future)
    def predict_latent(self,q,e=None):return self.posterior(q,e)[0]
    def predict_observation(self,q,e=None):return self.posterior(q,e)[1]
    def sample_joint(self,q,n_draws,seed=19,e=None):return self.predict_observation(q,e).sample(n_draws,np.random.default_rng(seed))
    def contrast_posterior(self,q,d,e=None):
        a=self.predict_latent(q,e)
        return Mixture(a.w,a.m@d.T,np.einsum("ij,kjl,ml->kim",d,a.c,d))
    def diagnose(self):
        w=softmax(self.fitted_evidence)
        return dict(weights=w,conditional_log_evidence=self.conditional,scale=self.scale)
    def serialize_manifest(self):
        return {"historical_recipes":np.unique(self.h.recipe).tolist(),"mode":self.mode,
                "nodes":[repr(n) for n in self.nodes],"rhos":self.rhos}
