"""Report only complete matched OOF cases. Preserve partial runs separately."""
from pathlib import Path
import io
import json
import zipfile

import numpy as np
import pandas as pd

from .benchmark import load_dataset, MAIN, pairs
from .metrics import KEY,UNITS,domain,interval_table,metrics,paired
from .splits import TARGETS

ROOT=Path("reports/phase1")

def table(name):
    files=[p for p in sorted(ROOT.glob(f"run-*/{name}.csv")) if p.stat().st_size]
    if name=="learning_curves":
        files=[p for p in files if json.loads((p.parent/"execution.json").read_text()).get(
            "learning_inner_seed_policy")=="outer_repeat_fold"]
    output=[pd.read_csv(p).assign(run=p.parent.name) for p in files]
    live={p.parent.name for p in files}
    for archive in sorted((ROOT/"artifacts").glob("run-*.zip")):
        if archive.stem in live:
            continue
        with zipfile.ZipFile(archive) as z:
            if name=="learning_curves" and ("execution.json" not in z.namelist() or
                json.loads(z.read("execution.json")).get("learning_inner_seed_policy")!="outer_repeat_fold"):
                continue
            if name+".csv" in z.namelist():
                output.append(pd.read_csv(io.BytesIO(z.read(name+".csv"))).assign(run=archive.stem))
    return pd.concat(output,ignore_index=True) if output else pd.DataFrame()

def data_for(d,target,revision,model,feature,all_predictions):
    group=all_predictions.query("dataset==@d and target==@target and repeat==@revision and model==@model and feature==@feature")
    return group

def complete(all_predictions):
    output=[]
    for key,g in all_predictions.groupby(KEY,sort=True):
        dataset,target,repeat,model,feature=key
        frame,repeats=load_dataset(dataset)
        split=repeats[target][str(repeat)]
        counts={i:set(f["test"]) for i,f in enumerate(split)}
        by_run = list(g.groupby("run"))
        for run,rows in sorted(by_run,key=lambda item:("-gpu-" in item[0],item[0])):
            if rows.groupby("fold")["track_id"].agg(set).to_dict()==counts and len(rows)==sum(map(len,counts.values())):
                output.append(rows)
                break
    return pd.concat(output,ignore_index=True)

def nested(outer,oof):
    output=[]
    for key,g in outer.groupby(["dataset","target","repeat","fold"]):
        dataset,target,repeat,fold=key
        expected = set(pairs(dataset,MAIN))
        if repeat!=42:
            continue
        done = set(zip(g.model,g.feature))
        if not expected.issubset(done):
            continue
        core=g[g.apply(lambda r:(r.model,r.feature) in expected,axis=1)].copy()
        core=core.drop_duplicates(["model","feature"])
        frame,targets=load_dataset(dataset)
        s=targets[target][str(int(repeat))][int(fold)]
        multiplier=100 if target=="dilution_fraction" else 1
        mean_errors=[]
        for inner in s["inner"]:
            y=frame.loc[inner["test"],target]*multiplier
            estimate=frame.loc[inner["train"],target].mean()*multiplier
            mean_errors.extend((y-estimate).abs())
        core.loc[core.model=="M0","inner_mae"]=np.mean(mean_errors)
        ranked=core.dropna(subset=["inner_mae"]).copy()
        ranked=ranked.loc[ranked.inner_mae<=1.01*ranked.inner_mae.min()]
        ranked["family_order"]=ranked.model.map({m:i for i,m in enumerate(MAIN)})
        ranked["feature_order"]=ranked.feature.map(
            {"F0":0,"F3":1,"F1":2,"F2":3,"SS-raw":0,"SS-physics":1})
        ranked=ranked.sort_values(["family_order","feature_order","inner_mae"])
        if len(ranked)==0:
            continue
        picked=ranked.iloc[0]
        sel=oof.query("dataset==@dataset and target==@target and repeat==@repeat and fold==@fold")
        sel=sel.loc[(sel.model==picked.model)&(sel.feature==picked.feature)].drop_duplicates("track_id")
        if len(sel)==len(s["test"]):
            output.append(sel.assign(model="nested",feature="selected",
                selected_model=picked.model,selected_feature=picked.feature,selection_inner_mae=picked.inner_mae,source_run=sel.run,run="nested"))
    if output:
        return pd.concat(output,ignore_index=True)
    return pd.DataFrame()

def report(destination):
    out=Path(destination)
    out.mkdir(parents=True,exist_ok=False)
    predictions=table("oof_predictions")
    preregistered=predictions.loc[(predictions.model!="M8") | (predictions.repeat==42)]
    complete_oof=complete(preregistered)
    fitted=table("outer_fits")
    tabular=fitted.loc[:,fitted.columns.intersection(["dataset","target","repeat","fold","model","feature","status","inner_mae","run"])]
    selected=nested(tabular.dropna(subset=["repeat","fold"]),complete_oof)
    if len(selected):
        done=complete(selected)
        complete_oof=pd.concat([complete_oof,done],ignore_index=True)
        done[["dataset","target","repeat","fold","selected_model","selected_feature",
              "selection_inner_mae","source_run"]].drop_duplicates().to_csv(out/"nested_choices.csv",index=False)
    complete_oof["residual"]=complete_oof.yhat-complete_oof.y
    complete_oof["absolute_error"]=complete_oof.residual.abs()
    complete_oof.to_csv(out/"oof_predictions.csv",index=False)
    stats,intervals,deltas,domains=[],[],[],[]
    for key,g in complete_oof.groupby(KEY,sort=True):
        d,t,s,m,f=key
        ident=dict(zip(KEY,key,strict=True))
        stats.append(ident|{"unit":UNITS[t]}|metrics(g))
        if g.yhat.isna().any():
            continue
        intervals.extend(ident|i for i in interval_table(g))
        if m in {"M6","M9","M9-additive","M9-interaction"}:
            frame,targets=load_dataset(d)
            for b in ("F1","F2"):
                if m=="M6" and f==b:
                    continue
                base=data_for(d,t,s,"M6",b,complete_oof)
                if not base.empty and base.yhat.notna().all():
                    effect=paired(g,base,frame.split_group_id)
                    if effect is not None:
                        deltas.append(ident|{"baseline":"M6/"+b}|effect)
            if s==42:
                for k,split in enumerate(targets[t][str(s)]):
                    for track,(nn,hull,threshold) in zip(split["test"],domain(frame,split,f),strict=True):
                        domains.append(ident|{"fold":k,"track_id":track,"nearest":nn,
                            "hull_inside":hull,"nearest_cutoff":threshold,"nearest_in_support":nn<=threshold})
    for name,rows in (("metrics",stats),("intervals",intervals),("paired",deltas),("domain",domains)):
        pd.DataFrame(rows).to_csv(out/f"{name}.csv",index=False)
    catalog=predictions.groupby(KEY)["track_id"].nunique().rename("observed_tracks").reset_index()
    finished=complete_oof.groupby(KEY)["track_id"].nunique().rename("complete_tracks").reset_index()
    catalog.merge(finished,on=KEY,how="left").to_csv(out/"coverage_manifest.csv",index=False)
    failed=fitted.loc[fitted.status!="OK"]
    failed.to_csv(out/"non_ok_outer_fits.csv",index=False)
    performance=pd.DataFrame(stats)
    baseline=performance.query("model=='M6' and feature in ['F1','F2']")[
        ["dataset","target","repeat","feature","mae"]].rename(
        columns={"feature":"baseline_feature","mae":"baseline_mae"})
    relatives=performance.merge(baseline,on=["dataset","target","repeat"])
    relatives=relatives.loc[(relatives.status=="OK")&(relatives.baseline_mae>0)].copy()
    relatives["gain"] = 1-relatives.mae/relatives.baseline_mae
    relatives.groupby(["dataset","repeat","model","feature","baseline_feature"]).gain.agg(
        gain="mean",targets="size").to_csv(out/"relative_mean_mae.csv")
    timing=fitted.groupby(["run","dataset","model"]).seconds.agg(fits="size",total_seconds="sum",
        median_seconds="median").reset_index()
    timing.to_csv(out/"outer_runtime.csv",index=False)
    repeat=performance.groupby(["dataset","target","model","feature"])[["mae","rmse","r2"]].agg(
        ["count","median","min","max"])
    repeat.to_csv(out/"repeat_summary.csv")
    aggregate(out)
    from .figures import draw
    draw(out)

def aggregate(out):
    for kind,prefix in [("learning_curves","learning"),("profile_metrics","functional"),
                        ("active_metrics","active"),("diagnostic_predictions","diagnostic"),
                        ("profile_predictions",""),("active_trace","")]:
        frame=table(kind)
        if frame.empty:
            continue
        frame.to_csv(out/f"{kind}.csv",index=False)
        if prefix=="functional":
            frame.groupby("method")[["mae","rmse","max_abs_error"]].mean().to_csv(out/"functional_summary.csv")
        if prefix=="active":
            frame=frame.drop_duplicates(["dataset","fold","seed","model","policy","budget","target"])
            classifications=frame.drop_duplicates(["dataset","fold","seed","model","policy","budget"])
            classifications.groupby(["dataset","model","policy","budget"]).agg(
                contexts=("seed","size"),mean_brier=("brier","mean"),
                mean_balanced_accuracy=("balanced_accuracy","mean"),
                contexts_two_class=("balanced_accuracy","count"),false_feasible=("false_feasible","sum")
            ).to_csv(out/"active_classification.csv")
            frame["normalized_mae"]=frame.mae/frame.reference_iqr.where(frame.reference_iqr>0)
            a=frame.groupby(["dataset","fold","seed","model","policy","budget"])["normalized_mae"].mean()
            result=[]
            for key,g in a.groupby(level=[0,1,2,3,4]):
                budgets=g.index.get_level_values("budget")
                counts = {"HEA25":25,"HEA16":16,"IN71820":20}
                n_train = counts[key[0]] - (counts[key[0]]//5 + int(key[1]<counts[key[0]]%5))
                expected = [b for b in (6,8,10,12,14) if b<=n_train]
                if list(budgets)==expected:
                    result.append(dict(zip(["dataset","fold","seed","model","policy"],key,strict=True)) |
                                  {"auc":np.trapezoid(g.to_numpy(),budgets)})
            pd.DataFrame(result).to_csv(out/"active_auc.csv",index=False)
        if prefix=="diagnostic":
            result=[]
            for key,g in frame.groupby(KEY+["run"]):
                data, specs = load_dataset(key[0])
                expected = int(data[key[1]].notna().sum())
                if len(g)==expected and g.track_id.nunique()==expected:
                    result.append(dict(zip(KEY+["run"],key,strict=True)) | metrics(g.assign(iqr=np.nan)))
            pd.DataFrame(result).to_csv(out/"diagnostic_metrics.csv",index=False)











