"""Write the frozen screening, recipe bootstrap and run provenance."""
import hashlib
from importlib.metadata import version
import json
import subprocess
import sys
import numpy as np
import pandas as pd
from .evaluate import write, LOCAL, REPORTS, BASE
from .model import CONFIG


def audit_history():
    data=pd.read_csv(BASE/"phase1g/reports/mechanical_transform_ablation.csv")
    select=data[(data.domain=="AIMEN")&(data.target=="UTS")&(data.shot==8)]
    names=["Ridge","TabPFN","consistent_T0","consistent_Ridge_trend"]
    rows=select[select.model.isin(names)].groupby("model").MAE.agg(["median","min","max","size"])
    for name,target in zip(names,[11.72,13.72,34.70,13.31]):
        if abs(rows.loc[name,"median"]-target)>.01:
            raise AssertionError((name,rows.loc[name,"median"],target))
    write("frozen_trend_audit.csv",rows.reset_index())
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    files=[p for p in sorted(REPORTS.glob("*.csv"))]+[p for p in sorted(LOCAL.glob("*.csv"))]
    files+=list(sorted((BASE/"phase1h").glob("*.py")))+[BASE/"phase1h/config.json",BASE/"phase1h/preregistration.md",
        BASE/"phase1g/reports/source_hashes.csv",BASE/"phase1g/mechanics.py"]
    sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=BASE,text=True).strip()
    record={"code_worktree_commit_at_execution":sha,"frozen_parent":CONFIG["baseline"],
            "python":sys.version,"packages":{key:version(key) for key in ("numpy","scipy","pandas","scikit-learn","openpyxl")},
            "files":[{"path":p.relative_to(BASE).as_posix(),"sha256":digest(p),"bytes":p.stat().st_size} for p in files]}
    (LOCAL/"run_manifest.json").write_text(json.dumps(record,indent=2)+"\n")


def screen():
    points=pd.read_csv(LOCAL/"scalar_predictions.csv")
    points=points[points.kind=="outer"]
    a=pd.read_csv(REPORTS/"matched_predictor_metrics.csv")
    b=pd.read_csv(REPORTS/"reference_difference_metrics.csv")
    c=pd.read_csv(REPORTS/"offline_replay_metrics.csv")
    c=c[c.budget==CONFIG["replay"]["budget"]].assign(scope=lambda x:np.where(x.domain=="synthetic","synthetic","real"))
    thresholds=CONFIG["screen"]
    rows=[]; ci=[]
    rng=np.random.default_rng(CONFIG["replay"]["bootstrap_seed"])
    comparisons=[("contrast_anchored","trend_GP"),("physical_anchored","trend_GP"),
                 ("physical_anchored","physical_linear"),("physical_anchored","raw_anchored")]
    for model,ref in comparisons:
        ids=["domain","target","seed"]
        new=a[a.model==model].merge(a[a.model==ref],on=ids,suffixes=("_new","_ref"))
        gains=1-new.CRPS_new/new.CRPS_ref
        tail=new.AE90_new/new.AE90_ref-1
        median=new.assign(gain=gains,tail=tail).groupby(["domain","target"])[["gain","tail"]].median()
        maximum_tail=median["tail"].max()
        coverage=new.groupby(["domain","target"]).coverage90_new.mean()
        rows.append(dict(gate="point_CRPS_and_tail",model=model,reference=ref,observed=median.gain.median(),
                         auxiliary=maximum_tail,threshold=thresholds["relative_crps_gain"],
                         passes=median.gain.median()>=thresholds["relative_crps_gain"] and maximum_tail<=thresholds["tail_relative_tolerance"],
                         n=len(median)))
        rows.append(dict(gate="per_domain_response_coverage",model=model,reference=ref,observed=coverage.min(),
                         auxiliary=coverage.max(),threshold=thresholds["coverage_min"],
                         passes=coverage.between(thresholds["coverage_min"],thresholds["coverage_max"]).all(),n=len(coverage)))
        pair=b[b.model==model].merge(b[b.model==ref],on=ids+["axis"],suffixes=("_new","_ref"))
        gain=1-pair.MAE_new/pair.MAE_ref.replace(0,np.nan)
        m=pair.assign(gain=gain).groupby(["domain","target","axis"]).gain.median()
        rows.append(dict(gate="exact_contrast_MAE",model=model,reference=ref,observed=m.median(),
                         threshold=thresholds["relative_contrast_mae_gain"],
                         passes=bool(len(m.dropna()) and m.median()>=thresholds["relative_contrast_mae_gain"]),n=len(m.dropna())))
        idx=["domain","target","seed","recipe"]
        px=points[points.model==model].merge(points[points.model==ref],on=idx,suffixes=("_new","_ref"))
        px["delta"]=px.CRPS_new-px.CRPS_ref
        recipes=px.groupby(["domain","target","recipe"]).delta.mean()
        for (domain,target),v in recipes.groupby(level=[0,1]):
            values=v.to_numpy()
            draws=rng.choice(values,size=(2000,len(values)),replace=True).mean(axis=1)
            lo,hi=np.quantile(draws,[.025,.975])
            ci.append(dict(domain=domain,target=target,model=model,reference=ref,n_recipes=len(values),
                           mean_CRPS_delta=values.mean(),bootstrap_lo95=lo,bootstrap_hi95=hi))
    for scope,data in c.groupby("scope"):
        median=data.groupby("policy").contrast_std_RMSE.median()
        ref=median.drop("target_contrast").idxmin()
        index=["world","seed"]
        if scope=="synthetic":
            index+=["noise"]
        a1=data[data.policy=="target_contrast"].merge(data[data.policy==ref],on=index,suffixes=("_new","_ref"))
        gain=1-a1.contrast_std_RMSE_new.mean()/a1.contrast_std_RMSE_ref.mean()
        rows.append(dict(gate="budget_replay_"+scope,model="target_contrast",reference=ref,
                         observed=gain,threshold=thresholds["replay_relative_gain"],
                         passes=gain>=thresholds["replay_relative_gain"],n=len(a1)))
    write("development_screen.csv",rows)
    write("recipe_bootstrap_crps.csv",ci)


if __name__=="__main__":
    screen()
    audit_history()
