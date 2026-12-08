"""Finite-pool recommendation replay and matched held-out regression."""
import argparse
from itertools import combinations, product
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.model_selection import KFold, LeaveOneGroupOut
from specific316l.models import ordinary
from specific316l.run import splits,metric
from .model import ranked_ridge

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"results"
CFG=json.loads((ROOT/"config.json").read_bytes())
BASE={"Ridge":("log",1.),"RSM":("spot",1.),"TrendGP":("log",(2.,.12)),
      "SVR":("log",(10,.15)),"KRR":("log",(.1,.1))}
RANK=list(product(CFG["rank_pair_policies"],CFG["rank_weights"]))


def dataset(order):
    raw=pd.read_csv(ROOT.parent/"specific316l/data/s02_track.csv")
    keys=["P","v","M","spot"]
    if order=="encoded":
        g=raw.groupby("recipe",sort=True)
    else:
        g=raw.groupby(keys,sort=order=="numeric")
    d=g[["HV","height","dilution"]].mean()
    d["rep_sd"]=g.HV.std()
    if order=="encoded":
        d=d.join(g[keys].first())
    d=d.reset_index()
    if "recipe" not in d:
        d["recipe"]=d[keys].astype(str).agg("|".join,axis=1)
    return d


def fit(d,a,b,include_rank=True):
    x=d[["P","v","M","spot"]].to_numpy()
    y=d.HV.to_numpy()
    repeat=d.rep_sd.to_numpy()[a]
    known=np.isfinite(repeat)
    # Unknown per-recipe error stays unknown. If a repeat is observed in
    # training, use its spread as a common pair-weight sensitivity scale.
    repeat=np.where(known,repeat,np.median(repeat[known]) if known.any() else 0.)
    results={k:ordinary(x[a],y[a],x[b],k,p,m) for k,(m,p) in BASE.items()}
    if include_rank:
        for policy,w in RANK:
            results[f"Rank_{policy}_{w:g}"]=ranked_ridge(x[a],y[a],x[b],w,policy,repeat)
    return results


def random_scores(y,train_best):
    pairs=np.array(list(combinations(y,2)))
    z=pairs.max(1)
    return np.mean(y.max()-z),np.mean(z>train_best),np.mean(z==y.max())


def score(meta,y,p,train_best):
    order=np.argsort(-p,kind="stable")
    top2=y[order[:2]].max()
    return dict(meta,opportunity=y.max()>train_best,Spearman=spearmanr(y,p).statistic,
            top1_HV=y[order[0]],top2_HV=top2,regret1=y.max()-y[order[0]],regret2=y.max()-top2,
            top1_hit=y[order[0]]==y.max(),top2_hit=top2==y.max(),
            gain1=y[order[0]]-train_best,gain2=top2-train_best,improved=top2>train_best),order


def quality(d,a,b,outputs,meta):
    x=d[["P","v","M","spot"]].to_numpy()
    yp=np.column_stack([ordinary(x[a],d[c].to_numpy()[a],x[b],"TrendGP",(2.,.12),"log")
                        for c in ("height","dilution")])
    truth=d[["height","dilution"]].to_numpy()
    y=d.HV.to_numpy()
    for h,lo,hi in CFG["quality"]:
        truth_ok=(truth[:,0]>=h)&(truth[:,1]>=lo)&(truth[:,1]<=hi)
        pred_ok=(yp[:,0]>=h)&(yp[:,1]>=lo)&(yp[:,1]<=hi)
        fit_best=np.max(y[a][truth_ok[a]],initial=-np.inf)
        pool_best=np.max(y[b][truth_ok[b]],initial=-np.inf)
        for label,p in outputs.items():
            rank=np.argsort(-p,kind="stable")
            chosen=rank[pred_ok[rank]][:2]
            pass_=truth_ok[b[chosen]]
            best=np.max(y[b[chosen]][pass_],initial=-np.inf)
            gain=best-fit_best if np.isfinite(best) and np.isfinite(fit_best) else np.nan
            yield dict(meta,model=label,min_height=h,min_dilution=lo,max_dilution=hi,
                     n_true_feasible=truth_ok[b].sum(),n_pred_feasible=pred_ok.sum(),n_recommended=len(chosen),
                     n_true_feasible_picks=pass_.sum(),n_violations=len(chosen)-pass_.sum(),
                     rejected=len(chosen)==0,no_feasible_pool=not np.isfinite(pool_best),
                     feasible_improvement_opportunity=np.isfinite(pool_best) and np.isfinite(fit_best) and pool_best>fit_best,
                     best_feasible_HV=best if np.isfinite(best) else np.nan,
                     gain= gain,choice=";".join(d.recipe.iloc[b[chosen]]),
                     predicted_height=";".join(map(str,yp[chosen,0])),
                     predicted_dilution=";".join(map(str,yp[chosen,1])))


def replay(primary):
    rows=[];points=[];constraints=[]
    for order in ("encoded","numeric","publication"):
        raw=dataset(order)
        groups=[("all",12,raw)]
        if order==primary:
            fixed=raw[raw.spot==4].reset_index(drop=True)
            groups.extend(("spot4",shot,fixed) for shot in (6,8,10))
        for domain,shot,d in groups:
            for seed in range(CFG["replay_seed_start"],CFG["replay_seed_stop"]):
                ix=np.random.default_rng(seed).permutation(len(d))
                a,b=ix[:shot],ix[shot:]
                y=d.HV.to_numpy()
                best=y[a].max()
                meta=dict(order=order,domain=domain,shot=shot,seed=seed,n_candidates=len(b),
                          train_groups=";".join(d.recipe.iloc[a]),training_max=best,pool_max=y[b].max())
                rg,ri,rh=random_scores(y[b],best)
                rows.append(dict(meta,model="Random",opportunity=y[b].max()>best,
                                 regret1=y[b].max()-y[b].mean(),regret2=rg,
                                 top1_hit=np.mean(y[b]==y[b].max()),top2_hit=rh,
                                 gain1=y[b].mean()-best,gain2=y[b].max()-rg-best,improved=ri))
                outputs=fit(d,a,b,order==primary)
                for label,p in outputs.items():
                    line,ranking=score(dict(meta,model=label),y[b],p,best)
                    rows.append(line)
                    if order==primary:
                        for j,k in enumerate(ranking,1):
                            points.append(dict(meta,model=label,recipe=d.recipe.iloc[b[k]],
                                               actual=y[b[k]],prediction=p[k],rank=j,chosen=j<=2))
                if order==primary and domain=="all":
                    constraints.extend(quality(d,a,b,outputs,meta))
    r=pd.DataFrame(rows)
    for col in ('top1_hit','top2_hit','improved'):
        r[col]=r[col].astype(float)
    r.to_csv(OUT/"replay_trials.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    pd.DataFrame(points).to_csv(OUT/"replay_candidates.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    pd.DataFrame(constraints).to_csv(OUT/"quality_trials.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    by=["order","domain","shot","model"]
    values=["regret1","regret2","top1_hit","top2_hit","gain1","gain2","Spearman"]
    s=r.groupby(by)[values].mean().join(r.groupby(by).opportunity.sum().rename("opportunities"))
    s=s.join(r[r.opportunity].groupby(by).improved.mean().rename("conditional_success"))
    s.reset_index().to_csv(OUT/"replay_summary.csv",index=False)
    q=pd.DataFrame(constraints)
    z=q.groupby(["model","min_height","min_dilution","max_dilution"])
    s=z.agg(pools=("seed","size"),pools_without_feasible=("no_feasible_pool","sum"),refusals=("rejected","sum"),
            picks=("n_recommended","sum"),feasible_picks=("n_true_feasible_picks","sum"),violations=("n_violations","sum"),
            median_realized_feasible_gain=("gain","median"),feasible_opportunities=("feasible_improvement_opportunity","sum"))
    s["feasible_rate"]=s.feasible_picks/s.picks
    s["violation_rate"]=s.violations/s.picks
    s["rejection_rate"]=s.refusals/s.pools
    s.reset_index().to_csv(OUT/"quality_summary.csv",index=False)


def validation(tab):
    d=dataset("publication")
    x=d[["P","v","M","spot"]].to_numpy()
    points=[]
    for domain,data in (("all",d),("spot4",d[d.spot==4].reset_index(drop=True))):
        x=data[["P","v","M","spot"]].to_numpy()
        y=data.HV.to_numpy()
        for split,seed,fold,a,b in splits(data,x):
            if tab and (domain!="all" or (split=="fivefold" and seed!=42)):
                continue
            train=np.random.default_rng(seed+fold).permutation(a)
            shots=sorted(set(CFG["shots"]+[len(a)])) if split=="fivefold" and not tab else [len(a)]
            for shot in (n for n in shots if n<=len(a)):
                use=a if shot==len(a) else train[:shot]
                if tab:
                    from heav8_phase1b.models import tab_model
                    est=tab_model(ROOT.parents[3],seed,"fast").set_params(n_estimators=2)
                    out={"TabPFN":est.fit(x[use],y[use]).predict(x[b])}
                else:
                    out=fit(data,use,b)
                for model,p in out.items():
                    points.extend(dict(domain=domain,split=split,seed=seed,fold=fold,shot=shot if shot<len(a) else -1,
                                       model=model,recipe=data.recipe.iloc[j],actual=y[j],prediction=v,residual=y[j]-v,
                                       train_groups=";".join(data.recipe.iloc[use])) for j,v in zip(b,p))
    f=pd.DataFrame(points)
    name="official_tabpfn" if tab else "validation"
    f.to_csv(OUT/(name+"_points.csv.gz"),index=False,compression={"method":"gzip","mtime":0})
    keys=["domain","split","seed","shot","model"]
    report=[]
    for k,g in f.groupby(keys):
        report.append(dict(zip(keys,k),**metric(g),Spearman=spearmanr(g.actual,g.prediction).statistic))
    pd.DataFrame(report).to_csv(OUT/(name+"_metrics.csv"),index=False)


def tab_replay():
    from heav8_phase1b.models import tab_model
    d=dataset("publication")
    x=d[["P","v","M","spot"]].to_numpy()
    y=d.HV.to_numpy()
    est=tab_model(ROOT.parents[3],42,"fast").set_params(n_estimators=2)
    rows,points=[],[]
    for seed in range(CFG["replay_seed_start"],CFG["replay_seed_stop"]):
        ix=np.random.default_rng(seed).permutation(len(d))
        a,b=ix[:12],ix[12:]
        pred=est.fit(x[a],y[a]).predict(x[b])
        info=dict(seed=seed,model="TabPFN",train_groups=";".join(d.recipe.iloc[a]))
        row,ranking=score(info,y[b],pred,y[a].max())
        rows.append(row)
        points.extend(dict(info,recipe=d.recipe.iloc[b[k]],actual=y[b[k]],prediction=pred[k],
                           rank=j,chosen=j<=2) for j,k in enumerate(ranking,1))
    r=pd.DataFrame(rows)
    r.to_csv(OUT/"official_tabpfn_replay.csv",index=False)
    pd.DataFrame(points).to_csv(OUT/"official_tabpfn_replay_points.csv.gz",index=False,
                                compression={"method":"gzip","mtime":0})
    print(r[["regret2","Spearman","top2_hit"]].mean().to_dict(),
          r.loc[r.opportunity,"improved"].mean(),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["replay","validation","tab","tab_replay"])
    p.add_argument("--primary",default="publication",choices=["encoded","numeric","publication"])
    a=p.parse_args()
    if a.stage=="replay":
        replay(a.primary)
    elif a.stage=="tab_replay":
        tab_replay()
    else:
        validation(a.stage=="tab")
