"""Verify full variance, including changing component probabilities after Q."""
import numpy as np
from scipy.special import softmax
from scipy.stats import norm
from .common import CFG,write
from .information import moments
from phase1f3.posterior_mixture import Mixture

def run():
    r=np.random.default_rng(CFG["mixture_seed"])
    records=[]
    for label,p,mQ,sQ,mT,sT,c in [
        ("within_only",[.5,.5],[0,0],[1,1],[0,0],[1,1],[.7,.7]),
        ("mechanism_only",[.5,.5],[-1.4,1.4],[.7,.7],[-2,2],[1,1],[0,0]),
        ("both",[.6,.4],[-1,1],[.8,1.2],[-1.4,2],[1.1,.8],[.35,-.4]),
        ("zero",[.4,.6],[0,0],[1,1],[-1,1],[1,1],[0,0])]:
        p,mQ,sQ,mT,sT,c=map(np.asarray,(p,mQ,sQ,mT,sT,c))
        mix=Mixture(p,mT[:,None],sT[:,None,None]**2)
        a,wi,be,var=moments(mix)
        ids=r.choice(len(p),CFG["mixture_outer_draws"],p=p)
        q=r.normal(mQ[ids],sQ[ids])
        ww=softmax(norm.logpdf(q[:,None],mQ,sQ)+np.log(p),axis=1)
        means=mT+(q[:,None]-mQ)*c/sQ**2
        fixed=sT**2-c*c/sQ**2
        mm=np.sum(ww*means,axis=1)
        pv=np.sum(ww*(fixed+(means-mm[:,None])**2),axis=1)
        # Independent Monte Carlo joint samples, not reused Q draws.
        ii=r.choice(len(p),len(q),p=p);t=r.normal(mT[ii],sT[ii])
        total=var[0,0];identity=mm.var()+pv.mean()
        entry=dict(case=label,analytic_initial_total=total,within=wi[0,0],between=be[0,0],
                   fixed_node_expected_reduction=p@(sT**2-fixed),expected_mixture_reduction=total-pv.mean(),
                   variance_of_posterior_mean=mm.var(),expected_posterior_variance=pv.mean(),
                   total_variance_identity_error=identity-total,separate_mc_prior_variance=t.var(),
                   mc_absolute_error=abs(t.var()-total),outer_draws=len(q))
        assert abs(identity-total)<.08 and abs(t.var()-total)<.1
        records.append(entry)
    write("mixture_variance_verification.csv",records)
if __name__=="__main__":run()
