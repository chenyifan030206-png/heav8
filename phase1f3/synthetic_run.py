from time import perf_counter
import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import norm
from .common import CFG,write
from .simulation import CASES,generate
from .model import Model
from .grouped_predictive_evidence import CANDIDATES,predict,scores,weights
from .sharing_guard import guarded
from .hyperparameter_quadrature import GRID,Node,nodes
from .posterior_mixture import Mixture

def merge(distributions,w):
    return Mixture(np.concatenate([p.w*a for p,a in zip(distributions,w)]),
                   np.concatenate([p.m for p in distributions]),np.concatenate([p.c for p in distributions]))
def decode(z):
    u=np.exp(6.7+z[...,0]);ys=u*np.exp(-np.logaddexp(0,-z[...,1]))
    return np.stack([ys,u,np.exp(2.5+z[...,2])],axis=-1)
def mechanics(p,q,rng):
    a=decode(p.sample(160,rng).reshape(160,-1,3));b=decode(p.sample(160,rng).reshape(160,-1,3))
    y=decode(q.y.reshape(-1,3)); mae=np.mean(abs(y-a.mean(0)),axis=0)
    crps=np.mean(abs(a-y)-.5*abs(a-b),axis=(0,1))
    es=np.mean(np.linalg.norm(a-y,axis=-1)-.5*np.linalg.norm(a-b,axis=-1))
    lo,hi=np.quantile(a,[.05,.95],axis=0)
    yc=np.mean(np.all((y>=lo)&(y<=hi),axis=1))
    return dict(YS_MAE=mae[0],UTS_MAE=mae[1],EL_pp_MAE=mae[2],YS_CRPS=crps[0],UTS_CRPS=crps[1],EL_CRPS=crps[2],
                energy_score=es,joint_rectangle_coverage=yc,invalid=np.sum((a[...,0]>=a[...,1])|(a[...,2]<=0)))
def run():
    registry=[];out=[];audit=[];joint=[];tails=[]
    grid=(Node("P0",1,1,.15,1.5),)
    for j,case in enumerate(CASES):
        for i in range(CFG["stress_replicates"]):
            seed=CFG["stress_seed"]+j*100+i;rng=np.random.default_rng(seed)
            data,truth=generate(seed,case)
            order=rng.permutation(15);test=order[8:]
            q=data.take(np.isin(data.recipe,test)&(data.response>=2))
            registry.append(dict(case=case,seed=seed,partition="held_function" if case=="outside_family" else "fixed_stress",
                                 test_groups="|".join(map(str,test)),missing=int(np.isnan(data.y).sum()),no_common_noise=case=="independent"))
            for shot in CFG["shots"]:
                train=order[:shot]
                for mode in CFG["stress_modes"]:
                    c=data.take(np.isin(data.recipe,np.r_[train,test])&((data.response<2)|np.isin(data.recipe,train)))
                    ps=predict(c,q,mode,grid)
                    training_ctx=c.take(np.isin(c.recipe,train))
                    gs,e=scores(training_ctx,mode,grid)
                    aux=(training_ctx.response<2)&np.isfinite(training_ctx.y)
                    if mode=="POST_TRACK": aux &= training_ctx.mode=="POST_TRACK"
                    paired=np.isin(gs,training_ctx.recipe[aux])
                    xtrain=c.raw[np.isin(c.recipe,train)]
                    scale=np.maximum(xtrain.std(0),1e-8)
                    dist=cdist(q.raw/scale,xtrain/scale).min(1).max()
                    from scipy.special import logsumexp,softmax
                    from .model import correlation
                    from .prior_ensemble import Basis,kernel
                    from phase1f2.structured_inference.likelihood import logpdf
                    from phase1f2.structured_inference.covariance_reference import condition
                    hist=c.take(np.isin(c.recipe,train)&np.isfinite(c.y))
                    quality=hist.response<2
                    def sc(z):return z.mean(0),np.maximum(z.std(0),1e-8)
                    scalers=(*sc(hist.raw),*sc(hist.physical),Basis(hist.raw,"P2"),Basis(hist.physical,"P3"))
                    ll=[]
                    for name in CANDIDATES:
                        cs=[];ls=[]
                        for node in grid:
                            a=kernel(hist.raw,hist.physical,node,scalers)*correlation(hist,name)+np.eye(len(hist.y))*node.noise**2
                            ix=np.flatnonzero(quality); it=np.flatnonzero(~quality)
                            low=a[np.ix_(ix,ix)]
                            m,v=condition(hist.y[ix],np.zeros(len(ix)),np.zeros(len(it)),low,a[np.ix_(it,ix)],a[np.ix_(it,it)])
                            ls.append(logpdf(hist.y[ix],np.zeros(len(ix)),low))
                            cs.append(logpdf(hist.y[it],m,v))
                        ll.append(logsumexp(np.asarray(cs)+ls)-logsumexp(ls))
                    ll=np.asarray(ll)
                    w0=np.zeros(len(CANDIDATES));w0[:3]=softmax(ll[:3])
                    variants={s:p for s,p in zip(CANDIDATES,ps)}
                    from phase1f2.structured import predict as old_predict
                    o=Model().fit(c,mode,{"nodes":grid,"sharing":"zero"})._allow(q,mode)
                    idx=np.argsort(o.response>=2,kind="stable")
                    o=o.take(idx)
                    from .model import stacks
                    pooled=stacks(o,q)
                    xx=(pooled.raw-xtrain.mean(0))/scale
                    old_kernel=np.exp(-cdist(xx,xx,"sqeuclidean")/2)
                    old=old_predict(old_kernel,np.where(pooled.response<2,pooled.response,pooled.response+4),np.log(pooled.raw[:,0]/pooled.raw[:,1]),
                                    np.eye(len(pooled.y))*.15**2,o.y,int(np.count_nonzero(o.response<2)),len(o.y))
                    variants["F2_core_adapted"]=Mixture(old[4],old[2],old[3])
                    variants["ordinary_multioutput_GP"]=Model().fit(c,mode,dict(nodes=grid[:1],sharing="fixed")).predict(q,mode)
                    variants["W0_matched"]=merge(ps,w0)
                    for temp in CFG["temperatures"]:
                        w=weights(e,temp); vg,reason=guarded(e[paired],dist,temp)
                        for name,wt in ((f"W1_{temp}",w),(f"W2_{temp}",vg)):
                            variants[name]=merge(ps,wt)
                            for k,s in enumerate(CANDIDATES):
                                audit.append(dict(case=case,seed=seed,shot=shot,mode=mode,model=name,mechanism=s,
                                                  weight=wt[k],conditional_evidence=ll[k],loo_evidence=e[:,k].sum(),
                                                  group_evidence="|".join(map(str,e[:,k])),reason=reason if name.startswith("W2") else "none",
                                                  support=dist,paired_groups=int(paired.sum())))
                    base={t:variants["zero"].marginal(q.response==t).scores(q.y[q.response==t])["MAE"] for t in (2,3,4)}
                    for name,p in variants.items():
                        for t in (2,3,4):
                            mask=q.response==t;s=p.marginal(mask).scores(q.y[mask]); d=s["MAE"]-base[t]
                            row=dict(case=case,seed=seed,shot=shot,mode=mode,model=name,target=t)
                            out.append(dict(**row,**s))
                            tails.append(dict(**row,independent_MAE=base[t],delta_MAE=d,
                                              relative=d/max(base[t],1e-12),severe=d>.10*base[t]))
                        if name in ("zero","W0_matched","W2_0.5","signed","rank2"):
                            joint.append(dict(case=case,seed=seed,shot=shot,mode=mode,model=name,**mechanics(p,q,rng)))
    write("synthetic_mechanism_registry.csv",registry);write("response_level_sharing.csv",out)
    write("predictive_evidence_audit.csv",audit);write("negative_transfer_tail_risk.csv",tails)
    write("mechanical_joint_calibration.csv",joint)
if __name__=="__main__":run()
