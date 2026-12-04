"""One-factor counterfactual diagnostics; metadata remains evaluator only."""
import numpy as np
from phase1f4.synthetic import CASES,make,DIRECTIONS,NODE
from phase1f4.common import CFG as OLD
from phase1f4.contracts import Context,QueryEvidence
from phase1f4.models import Model
from .oracle import make_task
from .information import information
from .common import write

def run():
    drows=[];erows=[]
    for j,case in enumerate(CASES):
        for i in range(OLD["development_per_mechanism"]):
            seed=(OLD["held_family_seed"] if case=="held_function" else OLD["seed_families"][i%3])+j*1009+i
            q,y,k,sd,d,pair,rho,world=make_task(seed,case,"frozen")
            low=q.response<2
            for shot in OLD["shots"]:
                h=np.flatnonzero(q.recipe<shot)
                target=np.flatnonzero((q.recipe>=8)&~low&((q.response!=2) if case=="held_function" else True))
                a=np.flatnonzero(low&((q.recipe<shot)|(q.recipe>=8)))
                aux=np.flatnonzero(low&(q.recipe>=8))
                history=Context(q.take(h),y[h]);test=q.take(target)
                e=QueryEvidence(Context(q.take(aux),y[aux]),np.where(q.response[aux]==0,"POST_TRACK","POST_BUILD"),np.ones(len(aux),bool))
                for name,dd in zip(("E","M","S","generic"),[*DIRECTIONS,np.eye(3)[1]]):
                    # Counterfactual direction only: keep the fixed original design coordinates and full marginals.
                    oldanchors=world.anchors.copy()
                    u=dd/world.scale;u/=np.linalg.norm(u)
                    world.anchors=np.stack([-.25*u,.25*u])
                    alt=world._kernel(q,q,NODE,rho,pair)
                    world.anchors=oldanchors
                    a0,_,cross,a1,red,*_=information(alt,sd,target,h[~low[h]],a)
                    pre=np.linalg.norm(alt[np.ix_(target,a)])
                    drows.append(dict(case=case,seed=seed,shot=shot,assumed_direction=name,
                                      normalized_alignment=float(abs(u@((d/world.scale)/np.linalg.norm(d/world.scale)))),
                                      prior_cross_norm=pre,conditioned_cross_norm=np.linalg.norm(cross),theory=np.mean(1-np.sqrt(np.diag(a1)/np.diag(a0))),
                                      trace_reduction=np.trace(red),scenario="hypothetical matched marginal"))
                for name in ("O2","O2_fix_input","O2_fix_output","O2_fix_both"):
                    m=make(history,"oracle",d,pair,rho)
                    if name in ("O2_fix_input","O2_fix_both"):
                        m.center=world.center.copy();m.scale=world.scale.copy();m.anchors=world.anchors.copy()
                    if name in ("O2_fix_output","O2_fix_both"):
                        m.mu[:]=0;m.sd[:]=1
                    m.fitted_evidence,m.conditional=m._log_weights(m.h,m.y)
                    p=m.predict_observation(test,e)
                    for c in np.unique(test.response):
                        z=test.response==c
                        erows.append(dict(case=case,seed=seed,shot=shot,response=c,model=name,**p.marginal(z).scores(y[target][z])))
    write("direction_counterfactuals.csv",drows);write("oracle_scaling_counterfactuals.csv",erows)
if __name__=="__main__":run()
