"""Generate a gate table from complete, matched evaluation cases."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

SEEDS={42,17,73,101,2026}
HEA_TARGETS={"W_mm","H_mm","dilution_fraction","HV"}

def evaluate(report_dir,reproduction,tests_passed):
    root=Path(report_dir)
    d=pd.read_csv(root/"paired.csv")
    profile=pd.read_csv(root/"functional_summary.csv").set_index("method")
    curves=pd.read_csv(root/"learning_curves.csv")
    metrics=pd.read_csv(root/"metrics.csv")
    findings=[]
    core_pass=bool(tests_passed and reproduction.get("status")=="PASS")
    findings.append(("G0","PASS" if core_pass else "INCOMPLETE",
                     f"Audited core tables, {tests_passed} offline tests, clean reproduction {reproduction.get('status','PENDING')}."))
    comparisons={}
    constraints=[]
    for ds,model,baseline,targets,threshold in [
        ("HEA25","M9","M6/F1",HEA_TARGETS,.10),
        ("HEA25","M9","M6/F2",HEA_TARGETS,.05),
        ("HEA16","M9","M6/F1",{"HV","dilution_fraction"},.05)]:
        case=d.loc[(d.dataset==ds)&(d.model==model)&(d.baseline==baseline)&d.target.isin(targets)]
        repeat=case.groupby("repeat").improvement.agg(["mean","size"])
        valid=repeat.loc[repeat["size"]==len(targets),"mean"]
        first=float(valid.loc[42]) if 42 in valid else None
        median=float(valid.median()) if set(valid.index)==SEEDS else None
        comparisons[f"{ds}/{baseline}"]={"primary":first,"repeat_median":median,
                                      "complete_repeats":int(len(valid)),"threshold":threshold}
        constraints.extend([None if x is None else x>=threshold for x in (first,median)])
        if ds=="HEA25" and baseline=="M6/F1":
            primary=case.loc[case.repeat==42,"improvement"]
            constraints.append(None if len(primary)!=len(targets) else bool((primary>=-.15).all()))
    matched=curves.loc[(curves.dataset=="HEA25")&(curves.status=="OK")].copy()
    labels=["target","outer_fold","subset_seed","n_groups"]
    baseline=matched.query("model=='M6' and feature=='F1'")[labels+["mae"]].drop_duplicates(labels)
    structured=matched.query("model=='M9' and feature=='F2'")[labels+["mae"]].drop_duplicates(labels)
    z=structured.merge(baseline,on=labels,suffixes=("_proposed","_baseline"))
    z["relative_gain"]=1-z.mae_proposed/z.mae_baseline
    sizes={}
    for size in (8,10):
        subset=z.loc[z.n_groups==size]
        v=float(subset.groupby("target").relative_gain.median().mean()) if len(subset)==200 else None
        sizes[str(size)]={"gain":v,"matched_target_folds":len(subset),"expected":200}
        constraints.append(None if v is None else v>=.05)
    g1="FAIL" if False in constraints else ("INCONCLUSIVE" if None in constraints else "PASS")
    findings.append(("G1",g1,"Mean within-dataset relative MAE and group-subset gates evaluated at predeclared thresholds."))
    best=profile.drop(index=["pointwise","mean"]).mae.min()
    functional=1-float(best/profile.loc["pointwise","mae"])
    findings.append(("G2","PASS" if functional>=.10 else "FUNCTIONAL_UNPROVEN",
                     f"Best functional GP improvement vs independent-location GP is {functional:.2%}. Geometry proxy only."))
    auc=pd.read_csv(root/"active_auc.csv")
    primary=auc.query("dataset=='HEA25' and model=='M9'")
    a=primary.pivot(index=["fold","seed"],columns="policy",values="auc").dropna()
    if len(a)==100:
        ac=pd.read_csv(root/"active_metrics.csv")
        ac=ac.query("dataset=='HEA25' and model=='M9' and policy=='entropy_variance'")
        active={"entropy_vs_random_median_gain":float(1-a.entropy_variance.median()/a["random"].median()),
                "entropy_vs_maximin_median_gain":float(1-a.entropy_variance.median()/a.maximin.median()),
                "both_joint_classes":bool(ac.feasible_truth.sum()>0 and (ac.n_test-ac.feasible_truth).sum()>0),
                "matched_replays":len(a)}
        active_status=("INCONCLUSIVE" if not active["both_joint_classes"] else
                       "PASS" if active["entropy_vs_random_median_gain"]>=.05
                       and active["entropy_vs_maximin_median_gain"]>=-.05 else "FAIL")
    else:
        active={"matched_replays":len(a),"expected":100}
        active_status="INCONCLUSIVE"
    findings.append(("G3",active_status,"Finite-pool replay. Entropy plus variance compared with the matched random and maximin policies."))
    status=("ENGINEERING_FAIL" if not core_pass else "EXPLORATORY_NUMERIC_FAIL"
            if g1=="FAIL" else "INCONCLUSIVE" if g1=="INCONCLUSIVE" else "PRESTUDY_GO_FOR_REVIEW")
    info={"status":status,"gates":[dict(gate=a,status=b,evidence=c) for a,b,c in findings],
          "G1_comparisons":comparisons,"G1_learning":sizes,"G2_gain":functional,
          "G3_active":active,"complete_pooled_comparisons":int((metrics.status=="OK").sum())}
    (root/"gates.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf-8")
    lines=["# Phase I gates","",f"**{status}**","","| Gate | Status | Evidence |","|---|---|---|"]
    lines.extend(f"| {a} | {b} | {c} |" for a,b,c in findings)
    lines.extend(["","| Dataset / comparison | Seed 42 gain | Five-repeat median | Complete repeats |",
                  "|---|---:|---:|---:|"])
    def percent(value):
        return "NA" if value is None else f"{value:.2%}"
    for name,item in comparisons.items():
        lines.append(f"| {name} | {percent(item['primary'])} | {percent(item['repeat_median'])} | {item['complete_repeats']} |")
    lines.extend(["","Learning-curve gain vs GP F1 at 8 and 10 groups",""])
    for size,item in sizes.items():
        lines.append(f"- {size} groups. {percent(item['gain'])} on {item['matched_target_folds']}/200 matched evaluations.")
    lines.extend(["","G3 replay accounting",""])
    for key,value in active.items():
        lines.append(f"- {key.replace('_',' ')} = {value}")
    lines.extend(["","Review this report before any Phase II decision."])
    (root/"gate_report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    return info

