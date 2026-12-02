"""Frozen evidence verification and response diagnostics. Run from the project worktree."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import warnings
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import spearmanr
from sklearn.preprocessing import StandardScaler

from heav8.features import transform
from heav8_phase1b.data import AUX, DEV, PROTOCOL_SHA, digest, write_json
from heav8_phase1b.models import ST, features, fit_scalar
from heav8_phase1b.splits import SEEDS, derive
from .design import design_outputs

IB = "21d23677939590dd74080a73d9f61f35d8e10efc"
I = "382e94c4c530749b9ec3b98137340b30b1fa482e"
GEOM = {"IN71820": ("W_mm","H_mm","A_add_mm2"),
        "SS316L45": ("W_mm","H_mm","A_add_mm2","catchment_percent")}
FIXED = {"L0": ("mean",), "L1": ("ridge",1), "L2": ("rsm",1), "L3": ST}
PRIMARY = ("BASE","SELECT","C0","C1","C2","C3","Bmean","Blinear","BRSM","Btab",
           "F1_gp_matched","O1_gp","O2_gp","O2_A3_gp")
I_NAMES = {"M0":"L0","M1":"tuned_Ridge","M2":"tuned_RSM","M6":"tuned_GP","M8-Fast":"L4","nested":"nested"}
UNITS = {"HV":"HV as reported","aspect":"ratio","width":"mm","height":"mm",
         "dilution":"fraction","porosity":"fraction","W_mm":"mm","H_mm":"mm",
         "A_add_mm2":"mm²","catchment_percent":"percentage points"}


def verify(parent, ib):
    locked = subprocess.check_output(["git","show",IB+":protocols/PHASE_IB_v1.1.md"])
    if sha256(locked).hexdigest() != PROTOCOL_SHA or digest(ib.parents[1]/"protocols/PHASE_IB_v1.1.md") != PROTOCOL_SHA:
        raise ValueError("Locked protocol hash mismatch")
    head = subprocess.check_output(["git","-C",str(ib.parents[1]),"rev-parse","HEAD"], text=True).strip()
    phase = subprocess.check_output(["git","-C",str(parent),"rev-parse","refs/heads/codex/phase1-prestudy"],text=True).strip()
    if (head,phase) != (IB,I):
        raise ValueError("Frozen Phase I or Phase I-B commit differs")
    sha_file = ib/"HEA_v8_Phase_IB_v1.1_Evidence.zip"
    sha = digest(sha_file)
    if sha != "55a0f334b873b7771a8dc4bcdb93724bc91547532f801914425cab3b9fa3e699":
        raise ValueError("Evidence ZIP hash mismatch")
    with ZipFile(sha_file) as src:
        if src.testzip() is not None:
            raise ValueError("Evidence ZIP CRC mismatch")
    evidence=ib/"deliverables"
    manifest=json.loads((evidence/"manifest.json").read_text(encoding="utf-8"))
    for filename in ("oof_predictions.csv","fold_decisions.csv","negative_transfer.csv","inner_trials.jsonl"):
        if digest(evidence/filename)!=manifest[filename]:
            raise ValueError(filename+" differs from frozen evidence")
    audit=json.loads((ib/"dev_audit.json").read_text(encoding="utf-8"))
    for domain in DEV:
        if digest(ib/"dev"/(domain+".csv")) != audit[domain]["recipe_sha256"]:
            raise ValueError(domain+" differs from frozen DEV data")
    return {"phase_i":I,"phase_ib":IB,"protocol_sha":PROTOCOL_SHA,"evidence_sha":sha,
            "oof_sha":manifest["oof_predictions.csv"],"trials_sha":manifest["inner_trials.jsonl"],
            "existing_inner_trials":326820,"existing_trials_recomputed":0,
            "group_splits_sha":digest("phase1b/configs/splits/dev.json")}


def supported(a,b):
    scaler=StandardScaler().fit(a)
    x,y=scaler.transform(a),scaler.transform(b)
    distance=cdist(y,x).min(axis=1)
    extends=((y<x.min(axis=0)-1e-12)|(y>x.max(axis=0)+1e-12)).any(axis=1)
    return distance,extends


def summary(y,p,groups,distance):
    y,p=np.asarray(y),np.asarray(p)
    abs_error=np.abs(y-p)
    g=pd.DataFrame({"G":groups,"y":y,"p":p,"e":abs_error,"sq":(y-p)**2,"d":distance})
    n=g.groupby("G").size()
    weight=g.G.map(1/n).to_numpy()
    avg=np.average(y,weights=weight)
    var=np.average((y-avg)**2,weights=weight)
    ms=np.average((y-p)**2,weights=weight)
    correl=lambda a,b: spearmanr(a,b).statistic if len(a)>1 and np.ptp(a)>0 and np.ptp(b)>0 else np.nan
    return dict(MAE=np.average(abs_error,weights=weight),RMSE=np.sqrt(ms),R2=1-ms/var if var else np.nan,
                Spearman=correl(y,p),max_abs_error=np.max(abs_error),support_error_spearman=correl(distance,abs_error))


def run(parent,ib,out,local):
    verification=verify(parent,ib)
    write_json(out/"frozen_evidence.json",verification)
    orig=pd.read_csv(ib/"deliverables/oof_predictions.csv",low_memory=False)
    frozen=orig[(orig.run=="benchmark") & (orig.stage=="benchmark")]
    p1=pd.read_csv(parent/"reports/phase1/results/oof_predictions.csv",low_memory=False)
    p1=p1[p1.status=="OK"]
    plan=json.loads(Path("phase1b/configs/splits/dev.json").read_text(encoding="utf-8"))
    records=[]; fits=[]; coverage=[]
    for domain in (*DEV,*GEOM):
        is_dev=domain in DEV
        if is_dev:
            frame=pd.read_csv(ib/"dev"/(domain+".csv")).set_index("recipe_id")
            runs=pd.read_csv(ib/"dev"/(domain+"_runs.csv"))
            names=("HV",*AUX[domain],*(("porosity",) if domain=="D04" else ()))
            group_col="split_group_id"
            x=features(frame,domain)
        else:
            source=parent/"data/processed"/(domain+".csv")
            frame=pd.read_csv(source).set_index("track_id",drop=False)
            outer=json.loads((parent/"configs/splits"/(domain+".json")).read_text(encoding="utf-8"))
            if digest(source)!=outer["source_sha256"]:
                raise ValueError(domain+" Phase I processed data hash mismatch")
            names=GEOM[domain]
            group_col="split_group_id"
            x=transform(frame,"F1" if domain=="IN71820" else "SS-raw")
            runs=frame
        for target in names:
            is_hv=is_dev and target=="HV"
            y=frame[target]
            if is_hv:
                existing=frozen[(frozen.study==domain) & frozen.model.isin(PRIMARY)].rename(
                    columns={"recipe_id":"test_id","observed":"value","predicted":"pred"})
                coverage.extend(dict(domain=domain,model=model,n_oof=len(existing[existing.model==model]),
                                     n_seeds=existing.loc[existing.model==model,"seed"].nunique())
                                for model in ("SELECT","BASE","C0","C1","C2","C3"))
            elif not is_dev:
                existing=p1[(p1.dataset==domain)&(p1.target==target)&p1.model.isin(I_NAMES)&
                            p1.feature.isin(["F1" if domain=="IN71820" else "SS-raw","selected"])].rename(
                    columns={"track_id":"test_id","y":"value","yhat":"pred","repeat":"seed"}).copy()
                existing["model"]=existing.model.map(I_NAMES)
            else:
                existing=pd.DataFrame()
            for seed in SEEDS:
                for fold,partition in enumerate(plan[domain][str(seed)] if is_dev else outer["targets"][target][str(seed)]):
                    if is_dev:
                        tr=np.flatnonzero(frame[group_col].isin(partition["train"]))
                        va=np.flatnonzero(frame[group_col].isin(partition["test"]))
                    else:
                        tr=frame.index.get_indexer(partition["train"]); va=frame.index.get_indexer(partition["test"])
                    if set(frame.iloc[tr][group_col]) & set(frame.iloc[va][group_col]):
                        raise ValueError("Fold leakage")
                    yt=y.iloc[tr]; yv=y.iloc[va]; ids=yv.index.tolist()
                    iqr=float(yt.quantile(.75)-yt.quantile(.25))
                    distance,outside=supported(x[tr],x[va])
                    base=dict(domain=domain,target=target,seed=seed,fold=fold,n_runs=int(runs[target].notna().sum()),
                              n_groups=frame.loc[y.notna(),group_col].nunique(),mean=y.mean(),SD=y.std(),
                              IQR=y.quantile(.75)-y.quantile(.25),min=y.min(),max=y.max(),train_IQR=iqr,
                              input="SS-raw" if domain=="SS316L45" else "F1")
                    def add(model,pred,origin):
                        for k,(ident,prediction) in enumerate(zip(ids,pred,strict=True)):
                            records.append(dict(base,model=model,source=origin,test_id=ident,
                                                group=frame.loc[ident,group_col],observed=yv.iloc[k],predicted=prediction,
                                                distance=distance[k],outside_box=outside[k]))
                    reused=set()
                    if len(existing):
                        matched=existing[(existing.seed==seed)&(existing.fold==fold)]
                        for model,ev in matched.groupby("model"):
                            ev=ev.drop_duplicates("test_id").set_index("test_id")
                            if set(ev.index)!=set(ids):
                                continue
                            ev=ev.loc[ids]
                            np.testing.assert_allclose(ev.value,yv,rtol=1e-12,atol=1e-12)
                            origin="IB_FROZEN_OOF" if is_dev else "I_FROZEN_OOF"
                            name={"Bmean":"L0","F1_gp_matched":"L3","Btab":"L4"}.get(model,model)
                            add(name,ev.pred.to_numpy(),origin)
                            reused.add(name)
                    if domain=="SS316L45":
                        continue
                    for model,cfg in FIXED.items():
                        if model in reused:
                            continue
                        fitseed=derive(seed,fold,5)
                        with warnings.catch_warnings(record=True) as messages:
                            warnings.simplefilter("always")
                            estimator=fit_scalar(x[tr],yt.to_numpy(),cfg,fitseed,parent)
                        add(model,estimator.predict(x[va])[0],"IC_FIXED_FIT")
                        fits.append(dict(domain=domain,target=target,seed=seed,fold=fold,model=model,
                                         training_groups=partition["train"],warning_count=len(messages),
                                         warnings=list(dict.fromkeys(str(m.message) for m in messages)),fit=estimator.info))
    observations=pd.DataFrame(records)
    observations.to_csv(local/"diagnostic_oof.csv",index=False)
    write_json(local/"fixed_fits.json",fits)
    pd.DataFrame(coverage).to_csv(out/"original_model_coverage.csv",index=False)
    values=[]
    for group,rows in observations.groupby(["domain","target","seed","model"]):
        m=summary(rows.observed,rows.predicted,rows.group,rows.distance)
        rs=rows.iloc[0]
        err=(rows.observed-rows.predicted).abs()
        norm=(err/rows.train_IQR.where(rows.train_IQR>0)).groupby(rows.group).mean().mean()
        values.append(dict(zip(("domain","target","seed","model"),group),**m,fold_IQR_nMAE=norm,
                           n_oof=len(rows),n_oof_groups=rows.group.nunique(),outside_n=int(rows.outside_box.sum()),
                           zero_IQR_n=int((rows.train_IQR==0).sum()),worst_recipe=rows.loc[err.idxmax(),"test_id"],
                           outcome_sd_normalized=m["MAE"]/rs.SD if rs.SD>0 else np.nan,
                           sources="|".join(sorted(rows.source.unique())),**rs[["n_runs","n_groups","mean","SD","IQR","min","max","input"]].to_dict()))
    perf=pd.DataFrame(values)
    perf["unit"]=perf.target.map(UNITS)
    perf.to_csv(out/"response_learnability.csv",index=False)
    stable=[]
    for (d,t,m),rows in perf.groupby(["domain","target","model"]):
        base=perf[(perf.domain==d)&(perf.target==t)&(perf.model=="L0")]
        b=rows.merge(base[["seed","MAE"]],on="seed",suffixes=("","_mean"))
        rel=(1-b.MAE/b.MAE_mean.where(b.MAE_mean>0))*100
        fields={}
        for key in ("MAE","RMSE","R2","Spearman","fold_IQR_nMAE"):
            fields.update({f"{key}_median":rows[key].median(),f"{key}_min":rows[key].min(),f"{key}_max":rows[key].max()})
        stable.append(dict(domain=d,target=t,model=m,n_seeds=rows.seed.nunique(),
                           gain_vs_mean_median=rel.median(),gain_vs_mean_min=rel.min(),gain_vs_mean_max=rel.max(),**fields))
    pd.DataFrame(stable).to_csv(out/"model_selection_stability.csv",index=False)
    return observations,perf,orig


def repeats(ib,out,local):
    results=[]; raw=[]
    for d in ("D02","D04","D03"):
        table=pd.read_csv(ib/("confirm" if d=="D03" else "dev")/(d+"_runs.csv"))
        c=table[table.recipe_id.duplicated(keep=False)].copy()
        c["center_record_identity"]="UNKNOWN"
        raw.append(c)
        for t in ("HV","dilution","aspect","height","porosity"):
            if t not in c or c[t].isna().all():
                continue
            a=c[t].dropna()
            ss=((a-a.mean())**2).sum()
            results.append(dict(domain=d,response=t,n=len(a),mean=a.mean(),SD=a.std(),CV=a.std()/abs(a.mean()) if a.mean() else np.nan,
                                nominal_df=len(a)-1,nominal_SS=ss,nominal_MS=ss/(len(a)-1),
                                independent_pure_error_df=np.nan,independent_pure_error_SS=np.nan,
                                independent_pure_error_MS=np.nan,identity="UNKNOWN",batch="UNKNOWN",
                                description="same nominal setting; source does not resolve deposition/coupon/location identities"))
    pd.concat(raw,ignore_index=True).to_csv(local/"center_run_values.csv",index=False)
    pd.DataFrame(results).to_csv(out/"repeatability_audit.csv",index=False)
    return pd.DataFrame(results)


def information(obs,orig,out,local):
    collected=[]; errors=[]
    for (d,s),part in obs[(obs.target=="HV") & obs.model.isin(["L3","O1_gp","O2_gp","O2_A3_gp","C1","C2","C3"])].groupby(["domain","seed"]):
        a=part[part.model=="L3"].set_index("test_id")
        ref=summary(a.observed,a.predicted,a.group,a.distance)
        for model,b in part.groupby("model"):
            b=b.set_index("test_id").loc[a.index]
            bf=summary(b.observed,b.predicted,b.group,b.distance)
            use={"L3":"A","O1_gp":"B","O2_gp":"C","O2_A3_gp":"D"}.get(model,model)
            ar=(a.observed-a.predicted).abs()
            br=(b.observed-b.predicted).abs()
            delta=br-ar
            collected.append(dict(domain=d,seed=s,variant=use,model=model,
                                  context="POST_PROCESS_CONDITIONAL" if use in "BCD" else "PROSPECTIVE",
                                  delta_MAE=bf["MAE"]-ref["MAE"],delta_RMSE=bf["RMSE"]-ref["RMSE"],
                                  delta_R2=bf["R2"]-ref["R2"],delta_abs_q10=delta.quantile(.1),
                                  delta_abs_median=delta.median(),delta_abs_q90=delta.quantile(.9),
                                  improved_n=int((delta<0).sum()),n=len(b),**bf))
            errors.extend(dict(domain=d,seed=s,variant=use,recipe=k,delta_abs_error=v) for k,v in delta.items())
    # Same-seed raw-label versus permuted auxiliaries isolates the full algorithm contrast.
    compare=[]
    subset=orig[orig.run=="aux-permute"]
    for (domain,seed,number),block in subset.groupby(["study","seed","permutation"]):
        data=block.assign(error=(block.observed-block.predicted).abs())
        means=data.groupby(["model","group"]).error.mean().groupby("model").mean()
        for family in ("C1","C2"):
            if family in means and "C0" in means:
                compare.append(dict(domain=domain,seed=seed,permutation=number,model=family,MAE=means[family],
                                    paired_C0_MAE=means.C0,delta_MAE=means[family]-means.C0))
    perm=pd.DataFrame(compare)
    perm.to_csv(out/"auxiliary_permutation.csv",index=False)
    stats=[]
    benchmark=orig[orig.run.eq("benchmark") & orig.seed.eq(42)]
    for (domain,model),p in perm.groupby(["domain","model"]):
        b=benchmark[benchmark.study.eq(domain)].assign(error=lambda x: abs(x.observed-x.predicted))
        loss=b.groupby(["model","group"]).error.mean().groupby("model").mean()
        real=loss[model]-loss.C0
        z=p.delta_MAE
        stats.append(dict(domain=domain,model=model,n=len(p),real_delta_vs_C0=real,
                          null_min=z.min(),null_q05=z.quantile(.05),null_median=z.median(),
                          null_q95=z.quantile(.95),null_max=z.max(),
                          real_minus_null_median=real-z.median(),null_at_least_as_good=int((z<=real).sum())))
    pd.DataFrame(stats).to_csv(out/"auxiliary_permutation_summary.csv",index=False)
    pd.DataFrame(collected).to_csv(out/"information_gain_audit.csv",index=False)
    pd.DataFrame(errors).to_csv(local/"information_error_pairs.csv",index=False)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--parent",type=Path,required=True)
    args=cli.parse_args()
    parent=args.parent.resolve()
    ib=parent/"phase1b_literature/_local/selective_worktree/phase1b/local"
    out=Path("phase1c/reports"); local=Path("phase1c/local")
    for p in (out,local): p.mkdir(exist_ok=True,parents=True)
    obs,perf,orig=run(parent,ib,out,local)
    repeats(ib,out,local)
    information(obs,orig,out,local)
    design_outputs(out)
    print(f"{len(obs)} OOF predictions; {len(perf)} model/seed comparisons; {len(DEV)+len(GEOM)} domains")


if __name__=="__main__":
    main()
