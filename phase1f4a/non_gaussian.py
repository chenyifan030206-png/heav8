"""Exact Student-t oracle for F4's independent held-function UTS channel."""
import numpy as np
from scipy.stats import t
from phase1f4.synthetic import CASES,task,make,DIRECTIONS
from phase1f4.common import CFG as OLD
from phase1f4.contracts import QueryEvidence,Context
from phase1f4.metrics import merge
from .common import write

def run():
    j=CASES.index("held_function")
    rows=[]
    # Independent pairs estimate E|X-X'|. Fixed across tasks.
    rng=np.random.default_rng(81919)
    draws=rng.standard_t(4,(2,32768))*.24
    term=np.mean(abs(draws[0]-draws[1]))/2
    for i in range(OLD["development_per_mechanism"]):
        seed=OLD["held_family_seed"]+j*1009+i
        q,y,d,pair,rho=task(seed,"held_function")
        mask=(q.recipe>=8)&(q.response==2)
        qq=q.take(mask); truth=y[mask]
        mu=np.sign(qq.x[:,1]+qq.x[:,0]*qq.x[:,2])
        qlow=(q.recipe>=8)&(q.response<2)
        evidence=QueryEvidence(Context(q.take(qlow),y[qlow]),np.where(q.response[qlow]==0,"POST_TRACK","POST_BUILD"),np.ones(qlow.sum(),bool))
        for n in OLD["shots"]:
            train=q.recipe<n;h=Context(q.take(train),y[train])
            ref=dict(CRPS=np.mean(abs(draws[0,:,None]+mu-truth))-term,
                     MAE=np.mean(abs(mu-truth)),NLL=-np.mean(t.logpdf(truth,df=4,loc=mu,scale=.24)))
            z2=make(h,"oracle",d,pair,rho).predict_observation(qq,evidence)
            z3=merge([make(h,k,dd).predict_observation(qq,evidence) for k,dd in zip(("E","M","S"),DIRECTIONS)],np.ones(3)/3)
            for name,stat in (("O0",ref),("O1",ref),("O2",z2.scores(truth)),("O3",z3.scores(truth))):
                rows.append(dict(case="held_function",seed=seed,shot=n,response=2,model=name,theory=0,
                                 estimator="Student-t exact NLL and MC CRPS" if name in ("O0","O1") else "Gaussian mixture",**stat))
    write("non_gaussian_oracle_scores.csv",rows)
if __name__=="__main__":run()
