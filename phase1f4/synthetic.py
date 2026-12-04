from time import perf_counter
import numpy as np
from scipy.special import softmax
from phase1f3.hyperparameter_quadrature import Node
from phase1f3.sharing_guard import guarded
from .common import CFG,write
from .contracts import Query,Context,QueryEvidence
from .models import Model,physical_directions
from .metrics import merge

CASES=("independent","positive","negative","strength_only","elongation_only","direction_mismatch",
       "high_noise","collinear","extrapolation","held_function")
NODE=Node("P0",1.0,1.,.15,1.5)
DIRECTIONS=physical_directions()

def task(seed,case):
    rng=np.random.default_rng(seed)
    x=rng.normal(0,.65,(15,3))
    if case=="collinear":x[:,2]=x[:,0]+1e-5*x[:,1]
    if case=="extrapolation":x[-7:]+=1.5
    q=Query(np.repeat(x,5,axis=0),np.repeat(np.arange(len(x)),5),np.tile(np.arange(5),len(x)))
    dummy=Context(q.take(q.recipe<8),np.zeros(40))
    direction=np.eye(3)[1] if case=="direction_mismatch" else DIRECTIONS[(seed%3)]
    pair=(1,4) if case=="elongation_only" else (0,2)
    rho=0. if case in ("independent","held_function") else -.6 if case=="negative" else .6
    world=Model().fit(dummy,"POST_BUILD",dict(nodes=[NODE],direction=direction,rhos=[rho],pairs=[pair],joint_t=True))
    k=world._kernel(q,q,NODE,rho,pair)
    noise=.40 if case=="high_noise" else NODE.noise
    vals=rng.multivariate_normal(np.zeros(len(q.recipe)),k+np.eye(len(q.recipe))*noise**2)
    if case=="held_function":
        vals[2::5]=np.sign(x[:,1]+x[:,0]*x[:,2])+rng.standard_t(4,len(x))*.24
    return q,vals,direction,pair,rho

def make(hist,label,direction=None,pair=None,rho=None):
    cfg=dict(nodes=[NODE],joint_t=True)
    pair=(0,2) if pair is None else pair
    if label=="zero": pass
    elif label=="oracle":cfg.update(direction=direction,pairs=[pair],rhos=[rho])
    else:
        cfg.update(direction=direction if direction is not None else np.eye(3)[1],
                   pairs=[pair] if label=="global" else [(0,2),(1,4)],
                   global_=False,rhos=CFG["rho"],rho_prob=CFG["rho_prob"])
        cfg["global"]=label=="global"
    return Model().fit(hist,"POST_BUILD",cfg)

def run(smoke=False):
    n=CFG["smoke_per_mechanism" if smoke else "development_per_mechanism"]
    metrics=[];risks=[];audits=[];contrasts=[]
    for j,case in enumerate(CASES):
        for i in range(n):
            seed=(CFG["held_family_seed"] if case=="held_function" else CFG["seed_families"][i%3])+j*1009+i+(900000 if smoke else 0)
            query,y,direction,pair,rho=task(seed,case)
            for shot in CFG["shots"]:
                te=(query.recipe>=8)&(query.response>=2)
                tq=query.take(te);target=y[te];ev=(query.recipe>=8)&(query.response<2)
                evidence=QueryEvidence(Context(query.take(ev),y[ev]),np.where(query.response[ev]==0,"POST_TRACK","POST_BUILD"),np.ones(ev.sum(),bool))
                keep=query.recipe<shot
                h=Context(query.take(keep),y[keep])
                cache={}
                for label,dd in [("zero",None),("global",None),("generic",np.eye(3)[1]),
                                 ("E",DIRECTIONS[0]),("M",DIRECTIONS[1]),("S",DIRECTIONS[2]),("oracle",direction)]:
                    cache[label]=make(h,label,dd,pair if label=="oracle" else None,rho)
                pred={k:m.predict_observation(tq,evidence) for k,m in cache.items()}
                active=["zero","global","E","M","S"]
                # Strict group leave-one-out, all preprocessing and hyperweights re-fit.
                ee=[]
                for g in range(shot):
                    left=keep&(query.recipe!=g);val=(query.recipe==g)&(query.response>=2)
                    ae=(query.recipe==g)&(query.response<2)
                    small=Context(query.take(left),y[left]); eq=query.take(val)
                    aux=QueryEvidence(Context(query.take(ae),y[ae]),np.where(query.response[ae]==0,"POST_TRACK","POST_BUILD"),np.ones(ae.sum(),bool))
                    ee.append([make(small,k,DIRECTIONS[ii-2] if ii>=2 else None).predict_observation(eq,aux).log_density(y[val])/3
                               for ii,k in enumerate(active)])
                ee=np.asarray(ee)
                w=softmax(.5*ee.sum(0));gw,reason=guarded(ee,0.,.5)
                pred["predictive"]=merge([pred[k] for k in active],w)
                pred["guard_history_only"]=merge([pred[k] for k in active],gw)
                for throttle in CFG["shrink"]:
                    wnew=w*throttle;wnew[0]+=1-throttle
                    pred[f"frontier_{throttle}"]=merge([pred[k] for k in active],wnew)
                sob=[pred[k] for k in ("E","M","S")]
                pred["physical"]=merge(sob,np.ones(3)/3)
                metrics_by={}
                for name,p in pred.items():
                    vals=[]
                    for t in (2,3,4):
                        ix=tq.response==t
                        zz=p.marginal(ix).scores(target[ix])
                        metrics.append(dict(case=case,seed=seed,shot=shot,model=name,target=t,**zz))
                        vals.append(zz)
                    metrics_by[name]=vals
                for name,m in metrics_by.items():
                    for t,(a,b,o) in enumerate(zip(m,metrics_by["zero"],metrics_by["oracle"])):
                        risks.append(dict(case=case,seed=seed,shot=shot,target=t+2,model=name,MAE=a["MAE"],zero_MAE=b["MAE"],
                                          delta_MAE=a["MAE"]-b["MAE"],oracle_gain=b["MAE"]-o["MAE"],CRPS=a["CRPS"],zero_CRPS=b["CRPS"],
                                          severe=a["MAE"]>1.1*b["MAE"],signal=abs(rho)>0,
                                          enabled=(1-gw[0]>1e-12) if name=="guard_history_only" else name not in ("zero","frontier_0")))
                for name,m in cache.items():
                    d=m.diagnose()
                    w=d["weights"]
                    audits.append(dict(case=case,seed=seed,shot=shot,model=name,weights="|".join(map(str,w)),
                                       conditional="|".join(map(str,d["conditional_log_evidence"])),
                                       entropy=-w@np.log(np.maximum(w,1e-300)),guard=reason,
                                       grouped_log_evidence="|".join(map(str,ee.sum(0)))))
                # An observed finite difference across two held recipes; evaluate as a linear functional.
                ix=np.array([0,3]);d=np.array([[-1.,1.]])
                for name in ("zero","generic","E","M","S","oracle"):
                    p=cache[name].contrast_posterior(tq.take(ix),d,evidence)
                    obs=pred[name].marginal(ix)
                    noisy=type(p)(obs.w,obs.m@d.T,np.einsum("ij,kjl,ml->kim",d,obs.c,d))
                    zz=noisy.scores(d@target[ix])
                    contrasts.append(dict(case=case,seed=seed,shot=shot,model=name,
                                          contrast="held_pair_not_pure_direction",raw_diff=float((d@target[ix])[0]),
                                          predicted=float(noisy.mean()[0]),latent_variance=float(np.sum(p.w*p.c[:,0,0])),
                                          prior_mode="registered_fixed_node",**zz))
    prefix="smoke_" if smoke else ""
    write(prefix+"matched_baselines.csv",metrics);write(prefix+"risk_benefit_frontier.csv",risks)
    write(prefix+"unknown_association_diagnostics.csv",audits);write(prefix+"synthetic_contrasts.csv",contrasts)
    print("Synthetic",n,len(metrics),len(risks),flush=True)

if __name__=="__main__":
    import sys
    run("--smoke" in sys.argv)
