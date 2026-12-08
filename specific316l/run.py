"""Matched nested evaluation with separate axes of generalization."""
import argparse
import itertools
import json
from pathlib import Path
import traceback
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, LeaveOneGroupOut
from sklearn.metrics import r2_score
from .extract import ROOT
from .models import GRIDS, CORE, ordinary, state_predict, ye_reproduction

CFG=json.loads((ROOT/"config.json").read_bytes())
RESULTS=ROOT/"results"


def jobs():
    for name,targets in (
        ("ye_track",["dilution","h","t"]),
        ("ye_bulk",["density","YS","UTS","EL"]),
        ("s01_track",["dilution","aspect","angle"]),
        ("s02_track",["height","dilution","HV"]),
    ):
        path=ROOT/"data"/(name+".csv")
        if not path.exists():
            continue
        df=pd.read_csv(path)
        if name=="s02_track":
            df=df.groupby("recipe",sort=False,as_index=False).mean(numeric_only=True)
        cols=["P","v","M"]
        if name=="ye_bulk":
            cols+=["h","t"]
        if name=="s02_track":
            cols+=["spot"]
        # Last raw index is stable throughout. Tables in either Ye stream contain unique recipes.
        for target in targets:
            yield name,target,df,df[cols].to_numpy(),df[target].to_numpy()


def candidates(name,target):
    modes=CORE+({"ye_bulk":("planned",),"s02_track":("spot","spot_phys")}.get(name,()))
    rows={model:list(itertools.product(modes,params)) for model,params in GRIDS.items()}
    if name=="ye_bulk" and target!="density":
        rows.update({key:[("planned",alpha) for alpha in (.1,1.,10.)]
                     for key in ("Cascade","HardState","SoftState","PlannedRidge")})
    return rows


def splits(data,x):
    for seed in CFG["seeds"]:
        for fold,(a,b) in enumerate(KFold(5,shuffle=True,random_state=seed).split(x)):
            yield "fivefold",seed,fold,a,b
    for fold,(a,b) in enumerate(LeaveOneGroupOut().split(x,groups=x[:,2])):
        yield "feed",42,fold,a,b
    ranks=pd.Series(x[:,0]/x[:,1]).rank(method="dense").to_numpy()
    region=np.digitize(ranks,np.quantile(ranks,[1/3,2/3]))
    for fold,(a,b) in enumerate(LeaveOneGroupOut().split(x,groups=region)):
        yield "energy_region",42,fold,a,b


def fit_predict(model,mode,param,x,y,meta,train,test,seed):
    if model.startswith("Paper"):
        return ye_reproduction(x[train],y[train],x[test],meta["table"][train],model)
    if model=="Mean":
        return np.repeat(y[train].mean(),len(test))
    if model in {"Cascade","HardState","SoftState"}:
        return state_predict(x[train],y[train],x[test],meta["density"][train],model,param,seed)
    if model=="PlannedRidge":
        model="Ridge"
    return ordinary(x[train],y[train],x[test],model,param,mode)


def one(name,target,df,x,y,stage):
    points,logs,failures=[],[],[]
    meta={n:df[n].to_numpy() for n in ("density","table") if n in df}
    library=candidates(name,target)
    for split,seed,fold,tr,te in splits(df,x):
        if stage=="curves" and (split!="fivefold" or seed not in (42,17)):
            continue
        if stage=="tab" and (split=="energy_region" or seed!=42):
            continue
        sizes=[n for n in CFG["budgets"] if n<=len(tr)] if stage=="curves" else [len(tr)]
        for shot in sizes:
            train=tr if stage!="curves" else np.random.default_rng(seed+fold).permutation(tr)[:shot]
            base=dict(domain=name,target=target,split=split,seed=seed,fold=fold,shot=shot)
            ids=lambda ix:";".join(df.recipe.iloc[ix])
            assert set(ids(train).split(";")).isdisjoint(ids(te).split(";"))

            def record(label,mode,param,pred):
                for i,value in zip(te,pred):
                    points.append(dict(base,model=label,features=mode,param=str(param),
                        recipe=df.recipe.iloc[i],actual=y[i],prediction=value,residual=y[i]-value,
                        held_feed=x[i,2],train_recipes=ids(train)))

            if stage=="tab":
                from heav8_phase1b.models import tab_model
                try:
                    p=tab_model(ROOT.parents[3],seed,"fast").set_params(n_estimators=2)
                    p.fit(x[train],y[train])
                    record("TabPFN","all_preprocess",2,p.predict(x[te]))
                except Exception:
                    failures.append(dict(base,model="TabPFN",error=traceback.format_exc(limit=2)))
                continue

            cases=library
            if stage=="curves":
                cases={key:options for key,options in library.items() if key in ("Ridge","RSM","GP","TrendGP")}
            ranked={}
            for model,options in cases.items():
                for mode,param in options:
                    loss=[]
                    for ia,ib in KFold(3,shuffle=True,random_state=seed).split(train):
                        a,b=train[ia],train[ib]
                        p=fit_predict(model,mode,param,x,y,meta,a,b,seed)
                        loss.append(np.mean(abs(y[b]-p)))
                    value=float(np.mean(loss))
                    logs.append(dict(base,model=model,features=mode,param=str(param),inner_MAE=value,
                                     fold_MAE=";".join(map(str,loss)),train_recipes=ids(train)))
                    ranked.setdefault(model,[]).append((value,mode,param))
            # The family selection is also nested. It never reads scores from te.
            best={m:min(values,key=lambda v:v[0]) for m,values in ranked.items()}
            eligible={m:v for m,v in best.items() if m!="PlannedRidge"}
            champion=min(eligible,key=lambda m:eligible[m][0])
            for m,(_,mode,param) in best.items():
                pred=fit_predict(m,mode,param,x,y,meta,train,te,seed)
                record(m,mode,param,pred)
                if m==champion:
                    record("SELECT:"+m,mode,param,pred)
            if stage=="main":
                record("Mean","none",0,np.repeat(y[train].mean(),len(te)))
                for mode in CORE+({"ye_bulk":("planned",),"s02_track":("spot","spot_phys")}.get(name,())):
                    for family,param in (("RSM",1.),("TrendGP",(2.,.12))):
                        record(f"{family}_fixed_{mode}",mode,param,ordinary(x[train],y[train],x[te],family,param,mode))
    return points,logs,failures


def metric(frame):
    err=frame.residual.to_numpy()
    return dict(n=len(err),R2=r2_score(frame.actual,frame.prediction) if len(err)>1 else np.nan,
                MAE=np.mean(abs(err)),RMSE=np.sqrt(np.mean(err**2)),AE90=np.quantile(abs(err),.9),
                max_AE=max(abs(err)))


def main(stage):
    points,logs,failures=[],[],[]
    for name,target,df,x,y in jobs():
        a,b,c=one(name,target,df,x,y,stage)
        points.extend(a)
        logs.extend(b)
        failures.extend(c)
        print(stage,name,target,len(a),flush=True)
    p=pd.DataFrame(points)
    pd.DataFrame(failures or [{"status":"none"}]).to_csv(RESULTS/(stage+"_failures.csv"),index=False)
    if not len(p):
        return
    p.to_csv(ROOT/"local"/(stage+"_points.csv"),index=False)
    if logs:
        pd.DataFrame(logs).to_csv(ROOT/"local"/(stage+"_tuning.csv"),index=False)
    p.model=p.model.str.replace(r"^SELECT:.*","SELECT",regex=True)
    if stage!="curves":
        p["shot"]=-1
    keys=["domain","target","split","seed","shot","model"]
    rows=[dict(zip(keys,k),**metric(g)) for k,g in p.groupby(keys)]
    pd.DataFrame(rows).to_csv(RESULTS/(stage+"_metrics.csv"),index=False)
    if stage=="main":
        region=["domain","target","split","seed","fold","model"]
        rows=[dict(zip(region,k),**metric(g)) for k,g in p[p.split!="fivefold"].groupby(region)]
        pd.DataFrame(rows).to_csv(RESULTS/"holdout_level_metrics.csv",index=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=["main","tab","curves"])
    main(parser.parse_args().stage)
