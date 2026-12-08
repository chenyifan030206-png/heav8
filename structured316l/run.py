"""Matched response-surface ablations with nested recipe folds."""
import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, LeaveOneGroupOut
from specific316l.models import ordinary, ye_reproduction
from specific316l.run import splits, metric
from .model import predict

ROOT=Path(__file__).resolve().parent
CONF=json.loads((ROOT/"config.json").read_bytes())
OUT=ROOT/"results"
DATA=ROOT.parent/"specific316l/data"


def grids(spot):
    modes=["raw","log","ems","compact"]+(["no_spot"] if spot else [])
    un=[(m,(p,p,p),0,1,False) for m,p in itertools.product(modes,CONF["uniform"])]
    split=[(m,p,0,1,False) for m,p in itertools.product(modes,CONF["structured"])]
    compact=[(m,p,0,1,True) for m,p in itertools.product(("ems","compact"),CONF["structured"])]
    # Residual candidates use the exact same structured basis and penalties as their zero controls.
    gp=[(m,p,a,l,c) for m,p,_,_,c in (split+compact) if m in ("ems","compact")
        for a,l in ((.25,1.),(1.,2.))]
    return {"uniform":un,"structured":split,"grouped_basis":compact,"structured_GP":gp}


def select(x,y,a,seed,candidates):
    best={}
    records=[]
    folds=list(KFold(3,shuffle=True,random_state=seed).split(a))
    for name,choices in candidates.items():
        scored=[]
        for opt in choices:
            losses=[]
            for it,iv in folds:
                b,v=a[it],a[iv]
                p,*_=predict(x[b],y[b],x[v],*opt)
                losses.append(np.mean(abs(y[v]-p)))
            score=float(np.mean(losses))
            scored.append((score,opt))
            records.append((name,opt,score,losses))
        best[name]=min(scored,key=lambda r:r[0])
    return best,records


def inputs():
    s=pd.read_csv(DATA/"s02_track.csv").groupby("recipe",sort=False,as_index=False).mean(numeric_only=True)
    ye=pd.read_csv(DATA/"ye_track.csv")
    for target in ("HV","dilution","height"):
        yield "S02",s,target,["P","v","M","spot"]
    for diameter in (2.,4.,6.):
        t=s[s.spot==diameter].reset_index(drop=True)
        yield f"S02_spot_{diameter:g}",t,"HV",["P","v","M"]
    for target in ("dilution","h","t"):
        yield "Ye_track",ye,target,["P","v","M"]


def fit_all():
    points=[];search=[]
    for domain,d,target,cols in inputs():
        x,y=d[cols].to_numpy(),d[target].to_numpy()
        scope=grids(len(cols)==4)
        partitions=list(splits(d,x)) if len(d)>=15 else [
            ("fixed_spot_LOO",seed,i,a,b)
            for seed in (42,) for i,(a,b) in enumerate(KFold(len(d)).split(x))]
        if domain=="S02":
            partitions.extend(("spot_level",42,i,a,b)
                              for i,(a,b) in enumerate(LeaveOneGroupOut().split(x,groups=x[:,3])))
        for regime,seed,fold,tr,te in partitions:
            if domain=="S02" and target=="HV" and regime=="fivefold":
                shot_sizes=sorted(set(CONF["shots"]+[len(tr)]))
            else:
                shot_sizes=[len(tr)]
            order=np.random.default_rng(seed+fold).permutation(tr)
            for shot in shot_sizes:
                a=tr if shot==len(tr) else order[:shot]
                role="full" if shot==len(tr) else "curve"
                assert not set(d.recipe.iloc[a])&set(d.recipe.iloc[te])
                meta=dict(domain=domain,target=target,split=regime,seed=seed,fold=fold,shot=shot,role=role,
                          train_recipes=";".join(d.recipe.iloc[a]))
                def record(model,opt,result):
                    p,sd,edf,terms=result
                    for j,i in enumerate(te):
                        points.append(dict(meta,model=model,config=str(opt),recipe=d.recipe.iloc[i],actual=y[i],
                             prediction=p[j],residual=y[i]-p[j],observation_sd=sd[j],edf=edf,terms=terms))

                for label,mode in (("fixed_RSM_spot","spot" if len(cols)==4 else "raw"),
                                   ("fixed_RSM_log","log"),("fixed_TrendGP_log","log")):
                    if label=="fixed_TrendGP_log":
                        p=ordinary(x[a],y[a],x[te],"TrendGP",(2.,.12),"log")
                        record(label,mode,(p,np.full(len(te),np.nan),np.nan,np.nan))
                        continue
                    # Uniform structured solve equals the standard centered ridge up to diffuse intercept.
                    opt=("raw" if mode=="spot" else "no_spot" if mode=="log" and len(cols)==4 else mode,
                         (1.,1.,1.),0.,1.,False)
                    result=predict(x[a],y[a],x[te],*opt)
                    p=ordinary(x[a],y[a],x[te],"RSM",1.,mode)
                    record(label,opt,(p,np.full(len(te),np.nan),result[2],result[3]))
                    if label=="fixed_RSM_log":
                        record("stable_RSM_log",opt,result)
                if domain=="Ye_track":
                    p=ye_reproduction(x[a],y[a],x[te],d.table.to_numpy()[a],"PaperGP_eq6")
                    record("Ye_eq6","raw",(p,np.full(len(te),np.nan),np.nan,np.nan))
                if len(a)<6:
                    continue
                best,records=select(x,y,a,seed,scope)
                for name,opt,mae,losses in records:
                    search.append(dict(meta,model=name,config=str(opt),inner_MAE=mae,folds=str(losses)))
                for name,(_,opt) in best.items():
                    record(name,opt,predict(x[a],y[a],x[te],*opt))
                loss,gp=best["structured_GP"]
                matched=(*gp[:2],0.,*gp[3:])
                record("GP_matched_zero",matched,predict(x[a],y[a],x[te],*matched))
                # Compare to the most competitive zero-residual structured candidate.
                zero_loss,zero=min((best["structured"],best["grouped_basis"]),key=lambda r:r[0])
                opt=gp if loss<=(1-CONF["fallback_relative_gain"])*zero_loss else zero
                record("residual_fallback",opt,predict(x[a],y[a],x[te],*opt))
        print(domain,target,len(points),flush=True)
    p=pd.DataFrame(points)
    p.to_csv(OUT/"predictions.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    pd.DataFrame(search).to_csv(OUT/"search.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    p.loc[p.role=="full","shot"]=-1
    keys=["domain","target","split","seed","shot","role","model"]
    m=pd.DataFrame([dict(zip(keys,k),**metric(g),edf=g.edf.mean(),terms=g.terms.mean())
                    for k,g in p.groupby(keys)])
    m.to_csv(OUT/"metrics.csv",index=False)
    keys.remove("seed")
    cols=["R2","MAE","RMSE","AE90","max_AE","edf","terms"]
    g=m.groupby(keys)
    g[cols].median().join(g.R2.min().rename("R2_min")).join(g.R2.max().rename("R2_max")).reset_index().to_csv(
        OUT/"summary.csv",index=False)


if __name__=="__main__":
    fit_all()
