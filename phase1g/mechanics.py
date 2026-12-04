"""One-factor controls for transformations, trend, scale and T correlation."""
import argparse
from pathlib import Path
from dataclasses import replace
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from phase1f4.models import Model
from phase1f4.contracts import Context,Query
from phase1f4a.tensile import predict as joint_predict,decode
from heav8_phase1b.models import verified_checkpoint
from .data import load,X,Y,ROOT,write
from .analysis import grouped,summary,predict

def tmodel(x,z,g,q,mode,scale=False):
    h=Query(np.repeat(x,3,axis=0),np.repeat(g,3),np.tile([2,3,4],len(x)))
    m=Model().fit(Context(h,z.ravel()),"PRE_PROCESS",{})
    if scale:
        m.sd[2:]*=1.5
        m.nodes=tuple(replace(n,noise=n.noise/1.5) for n in m.nodes)
        m.fitted_evidence,m.conditional=m._log_weights(m.h,m.y)
    return m.predict_observation(q)

def run(parent,tab):
    if tab:verified_checkpoint(parent,"fast")
    rows=[];pairs=[]
    frames,*_=load()
    for domain,d in frames.items():
        f=grouped(d,X[domain],Y)
        x=f[X[domain]].to_numpy();y=f[Y].to_numpy();g=f.group.to_numpy()
        if domain=="AIMEN":
            from phase1e import sources
            sources.DATA=ROOT.parent.parent/"phase1e_worktree/phase1e/local"
            x,y,g=sources.aimen()
        if not np.all((y[:,0]>0)&(y[:,0]<y[:,1])&(y[:,2]>0)):
            raise ValueError("Invalid physical labels; no clipping")
        for seed in (173,1129,5939):
            order=np.random.default_rng(seed).permutation(len(x))
            test=order[8:]
            for shot in (4,8):
                tr=order[:shot]
                yy=y[tr];raw=x[tr]
                qry=Query(np.repeat(x[test],3,axis=0),np.repeat(g[test],3),np.tile([2,3,4],len(test)))
                z=np.c_[np.log(yy[:,1]),np.log(yy[:,0]/(yy[:,1]-yy[:,0])),np.log(yy[:,2])]
                rr=np.random.default_rng(seed)
                alternatives={}
                for name,values in (("raw_independent",yy),("log_independent",np.log(yy)),("consistent_T0",z)):
                    mix=tmodel(raw,values,g[tr],qry,"PRE_PROCESS")
                    if name=="raw_independent":alt=mix.mean().reshape(-1,3)
                    elif name=="log_independent":
                        diag=np.diagonal(mix.c,axis1=1,axis2=2)
                        alt=(mix.w@np.exp(mix.m+.5*diag)).reshape(-1,3)
                    else:alt=decode(mix.sample(6144,rr),3).mean(0)
                    alternatives[name]=alt
                m=tmodel(raw,z,g[tr],qry,"PRE_PROCESS",scale=True)
                alternatives["consistent_prior_SD_x1p5"]=decode(m.sample(6144,np.random.default_rng(seed)),3).mean(0)
                history=Query(np.repeat(raw,3,axis=0),np.repeat(g[tr],3),np.tile([2,3,4],len(tr)))
                for label in ("T1","T2","T3"):
                    mx=joint_predict(Context(history,z.ravel()),qry,z,label)
                    alternatives["consistent_"+label]=decode(mx.sample(6144,np.random.default_rng(seed)),3).mean(0)
                s=StandardScaler().fit(raw)
                trend=Ridge(alpha=1).fit(s.transform(raw),z)
                residual=z-trend.predict(s.transform(raw))
                core=Model().fit(Context(history,residual.ravel()),"PRE_PROCESS",{})
                core.sd[2:]=np.maximum(z.std(0),1e-6)
                core.fitted_evidence,core.conditional=core._log_weights(core.h,core.y)
                p=core.predict_observation(qry)
                draw=p.sample(6144,np.random.default_rng(seed))+trend.predict(s.transform(x[test])).ravel()
                alternatives["consistent_Ridge_trend"]=decode(draw,3).mean(0)
                for label in (["Ridge","TabPFN"] if tab and domain=="AIMEN" else ["Ridge"]):
                    alternatives[label]=np.column_stack([predict(label,raw,yy[:,i],x[test],parent,seed) for i in range(3)])
                for name,out in alternatives.items():
                    for i,target in enumerate(Y):
                        rows.append(dict(domain=domain,target=target,shot=shot,seed=seed,model=name,n_test=len(test),
                                         train_groups=";".join(g[tr]),test_groups=";".join(g[test]),**summary(y[test,i],out[:,i])))
                        pairs.extend(dict(domain=domain,target=target,shot=shot,seed=seed,model=name,
                                          recipe=g[k],observed=y[k,i],prediction=pred)
                                     for k,pred in zip(test,out[:,i]))
        print(domain,len(rows),flush=True)
    write("mechanical_transform_ablation.csv",rows)
    import pandas as pd
    pd.DataFrame(pairs).to_csv(ROOT/"local/mechanical_predictions.csv",index=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--parent",required=True,type=Path);p.add_argument("--no-tabpfn",action="store_true");a=p.parse_args()
    run(a.parent,not a.no_tabpfn)
