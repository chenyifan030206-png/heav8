"""Same probability core for synthetic and real contexts."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import cholesky,solve_triangular
from scipy.special import softmax
from .prior_ensemble import Basis,kernel
from .posterior_mixture import Mixture
@dataclass(frozen=True)
class Rows:
    raw:np.ndarray
    physical:np.ndarray
    recipe:np.ndarray
    response:np.ndarray
    y:np.ndarray
    mode:np.ndarray
    def take(self,i):
        return Rows(*(getattr(self,k)[i] for k in self.__dataclass_fields__))
def stacks(a,b):return Rows(*(np.concatenate([getattr(a,k),getattr(b,k)]) for k in a.__dataclass_fields__))
def coefficients(label):
    # Outputs 0,1: auxiliary; 2=log UTS, 3=yield ratio, 4=log EL.
    return {
      "zero": [[0],[0],[0],[0],[0]],
      "fixed": [[.7],[.7],[.7],[.7],[.7]],
      "f2neg": [[.7],[.7],[-.7],[-.7],[-.7]],
      "strength": [[.7],[.7],[.7],[.3],[0]],
      "elongation": [[.7],[.7],[0],[0],[.7]],
      "signed": [[.7],[.7],[.7],[.24],[-.7]],
      "rank2": [[.6,.4],[.6,-.4],[.65,.15],[.2,.3],[-.35,.55]],
      "shrink": [[.4],[.4],[.4],[.12],[-.4]]
    }[label]
def correlation(rows,sharing):
    load=np.asarray(coefficients(sharing),dtype=float)
    # Bound the operator on the fixed five-response basis, never by query rows.
    bound=np.linalg.norm(load[:2]@load[2:].T,ord=2)
    load=load/np.sqrt(max(bound,1.))
    a=load[rows.response]
    return np.where(rows.response[:,None]==rows.response[None,:],1.,a@a.T)
class Model:
    def fit(self,context,observation_contract,config):
        self.obs=context.take(np.isfinite(context.y))
        self.contract=observation_contract;self.cfg=config
        self.latest=None
        return self
    def _allow(self,q,mode):
        o=self.obs
        # Test recipe may supply only registered quality rows at the legal stage.
        held=np.isin(o.recipe,q.recipe)
        allowed=np.zeros(len(o.y),dtype=bool)
        if mode=="POST_TRACK": allowed=o.mode=="POST_TRACK"
        if mode=="POST_BUILD": allowed=np.isin(o.mode,["POST_TRACK","POST_BUILD"])
        return o.take(~held | (held & allowed & (o.response<2)))
    def predict(self,query,prediction_mode):
        obs=self._allow(query,prediction_mode); cfg=self.cfg
        # Fit transforms to historical rows only; query labels are never used.
        if prediction_mode != self.contract:
            raise ValueError("Prediction mode differs from fitted observation contract")
        hist=obs.take(~np.isin(obs.recipe,query.recipe))
        raw,phy=hist.raw,hist.physical
        def sc(z): return z.mean(0),np.where(z.std(0)>1e-10,z.std(0),1.)
        scales=(*sc(raw),*sc(phy),Basis(raw,"P2"),Basis(phy,"P3"))
        if "input_scale" in cfg:
            scales=(*cfg["input_scale"],*scales[4:])
        center=np.array([hist.y[hist.response==t].mean() if np.any(hist.response==t) else 0. for t in range(5)])
        sd=np.array([max(hist.y[hist.response==t].std(),.05) if np.sum(hist.response==t)>1 else 1. for t in range(5)])
        y=(obs.y-center[obs.response])/sd[obs.response] if cfg.get("normalize_y",True) else obs.y
        if not cfg.get("normalize_y",True):center[:]=0.;sd[:]=1.
        allx=stacks(obs,query); n=len(y)
        corr=correlation(allx,cfg["sharing"])
        means=[];covs=[];ev=[]
        for node in cfg["nodes"]:
            k=kernel(allx.raw,allx.physical,node,scales)*corr
            a=k[:n,:n]+np.eye(n)*node.noise**2
            cross=k[n:,:n]
            l=cholesky(a,lower=True)
            v=solve_triangular(l,cross.T,lower=True)
            white=solve_triangular(l,y,lower=True)
            m=v.T@white; c=k[n:,n:]-v.T@v+np.eye(len(query.y))*node.noise**2
            scale=sd[query.response]
            means.append(m*scale+center[query.response]);covs.append((c+c.T)*.5*np.outer(scale,scale))
            ev.append(-.5*(white@white+n*np.log(2*np.pi))-np.log(np.diag(l)).sum())
        w=softmax(ev)
        if cfg.get("ML"):w=np.eye(len(w))[np.argmax(w)]
        self.latest={"weights":w,"log_evidence":np.asarray(ev),"observations":n}
        return Mixture(w,means,covs)
    def sample_joint(self,query,n_draws):
        return self.predict(query,self.contract).sample(n_draws,np.random.default_rng(91))
    def diagnose(self):
        return self.latest
