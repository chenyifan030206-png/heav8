"""Aggregate actual OOF results and draw audit-ready research figures."""
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .data import DEV, PROTOCOL_SHA, digest, write_json
from .splits import grouped_values

MODELS = ["BASE","C0","C1","C2","C3","SELECT"]
MARKERS = ["o","s","^","D","v","P"]
COLORS = ["#505050","#0072B2","#D55E00","#009E73","#CC79A7","#000000"]


def paired_group(frame, model, reference):
    fields = ["study","seed","fold","group","recipe_id"]
    left = frame[frame.model==model][[*fields,"observed","predicted"]]
    right = frame[frame.model==reference][[*fields,"observed","predicted"]]
    paired = left.merge(right,on=fields,suffixes=("_a","_b"),validate="one_to_one")
    if len(paired)!=len(left) or len(paired)!=len(right):
        return pd.DataFrame()
    paired["a"] = abs(paired.observed_a - paired.predicted_a)
    paired["b"] = abs(paired.observed_b - paired.predicted_b)
    return paired.groupby("group")[["a","b"]].mean()


def metric(rows):
    y = rows.observed.to_numpy()
    p = rows.predicted.to_numpy()
    g = rows.group.to_numpy()
    err = p-y
    avg = grouped_values(y,g).mean()
    denom = grouped_values((y-avg)**2,g).mean()
    mse = grouped_values(err**2,g).mean()
    rho = spearmanr(p,y).statistic if min(np.ptp(y),np.ptp(p))>0 else np.nan
    return dict(n_groups=len(set(g)),n_recipes=len(y),MAE=grouped_values(abs(err),g).mean(),
                RMSE=np.sqrt(mse),R2=1-mse/denom if denom else np.nan,
                spearman=rho,median_ae=np.median(abs(err)),bias=grouped_values(err,g).mean())


def gather(local, dest):
    rows, decisions, reports = [], [], []
    fields = ("trials","fits")
    with (dest/"inner_trials.jsonl").open("w",encoding="utf-8") as trials, \
            (dest/"fit_provenance.jsonl").open("w",encoding="utf-8") as fits:
        for schedule in sorted((local/"runs").glob("*/schedule.json")):
            run = schedule.parent.name
            spec = json.loads(schedule.read_text(encoding="utf-8"))
            finished = 0
            failures = 0
            for name in spec["job_ids"]:
                path = schedule.parent/(name+".json")
                if not path.is_file():
                    continue
                finished += 1
                item = json.loads(path.read_text(encoding="utf-8"))
                metadata = {key:value for key,value in item["job"].items() if key not in {"tr","te"}}
                metadata.update(run=run,run_id=item["run_id"],n_train=item.get("n_train"),n_test=item.get("n_test"),
                                exact_fit_reuse=item.get("exact_fit_reuse",""))
                failures += item["status"]!="OK"
                selected=item.get("decisions",{})
                bad_rsm=(selected.get("BRSM")=="('ols',)" and any(
                    trial.get("cfg")=="('ols',)" and trial.get("status")=="RANK_DIAGNOSTIC"
                    for trial in item["trials"]))
                for entry in item["oof"]:
                    if bad_rsm and entry["model"]=="BRSM":
                        rows.append(dict(metadata,**dict(entry,model="BRSM_unfiltered_legacy")))
                    else:
                        rows.append(dict(metadata,**entry))
                    if bad_rsm and entry["model"]=="BRSM_Ridge":
                        rows.append(dict(metadata,**dict(entry,model="BRSM",reporting_alias="BRSM_Ridge")))
                for family,value in selected.items():
                    decisions.append(dict(metadata,model=family,decision=value,
                                          weight=value.get("lambda") if isinstance(value,dict) else None,
                                          selected=value.get("family") if isinstance(value,dict) else None,
                                          fallback=value.get("fallback") if isinstance(value,dict) else None))
                for field,output in zip(fields,(trials,fits)):
                    if not item.get("exact_fit_reuse"):
                        for entry in item[field]:
                            output.write(json.dumps(dict(metadata,**entry),ensure_ascii=False,allow_nan=False)+"\n")
                if item["status"]!="OK":
                    decisions.append(dict(metadata,model="__JOB__",decision=item.get("error",item["status"])))
            reports.append(dict(stage=run,scheduled=len(spec["job_ids"]),finished=finished,failed=failures))
    return pd.DataFrame(rows),pd.DataFrame(decisions),pd.DataFrame(reports)


def effects(oof):
    rows=[]
    for (study,seed,stage),frame in oof.groupby(["study","seed","stage"]):
        if stage not in {"benchmark","confirm","sensitivity","target-permute","aux-permute"}:
            continue
        buckets = frame.groupby(["feature","permutation"])
        for (feature,permutation),sub in buckets:
            for model,ref in (("SELECT","BASE"),("SELECT","C0"),("C2","C0"),("C3","C0"),
                              ("C1","C0"),("C3_nogate","C0"),("C2","C1"),("C3","C3_nogate"),
                              ("O1_ridge","Blinear"),("O1_gp","F1_gp_matched"),("O2_ridge","Blinear"),("O2_gp","F1_gp_matched"),
                              ("O2_A3_gp","F1_gp_matched")):
                p=paired_group(sub,model,ref)
                if p.empty or p.b.mean()==0:
                    continue
                gain=100*(1-p.a.mean()/p.b.mean())
                row=dict(study=study,seed=seed,stage=stage,feature=feature,permutation=permutation,model=model,
                         reference=ref,MAE=p.a.mean(),ref_MAE=p.b.mean(),improvement=gain,n_groups=len(p),
                         negative=gain<-5,severe=gain<-10)
                if seed==42 and stage in {"benchmark","confirm"}:
                    rng=np.random.default_rng(2026)
                    idx=rng.integers(0,len(p),(2000,len(p)))
                    aa,bb=p.a.to_numpy()[idx].mean(axis=1),p.b.to_numpy()[idx].mean(axis=1)
                    ratio=100*(1-aa[bb>0]/bb[bb>0])
                    row.update(diff_lo=np.quantile(aa-bb,.025),diff_hi=np.quantile(aa-bb,.975),
                               gain_lo=np.quantile(ratio,.025),gain_hi=np.quantile(ratio,.975))
                rows.append(row)
    return pd.DataFrame(rows)


def curves(oof):
    rows=[]
    raw=oof[oof.stage=="learning"]
    for (study, budget, order), sub in raw.groupby(["study","budget","order"]):
        base=sub[sub.model=="BASE"]
        for name in MODELS:
            model=sub[sub.model==name]
            if model.empty or set(model.fold)!=set(base.fold):
                continue
            p=paired_group(sub,name,"BASE")
            if p.empty or p.b.mean()==0:
                continue
            rows.append(dict(study=study,budget=budget,order=order,model=name,
                             folds=model.fold.nunique(),n_groups=len(p),MAE=p.a.mean(),
                             base_MAE=p.b.mean(),gain=100*(1-p.a.mean()/p.b.mean())))
    return pd.DataFrame(rows)


def reliability(oof):
    rows=[]
    data=oof[oof.stage.isin(["calibrate","benchmark"])]
    for (stage,study,model),frame in data[data.seed==42].groupby(["stage","study","model"]):
        bands=[("GP",90,"lower90","upper90"),("MC",90,"mc_lo","mc_hi")]
        bands += [("CV-residual",n,f"cal_lower{n}",f"cal_upper{n}") for n in (50,80,90)]
        for kind,level,lo,hi in bands:
            if lo not in frame.columns or hi not in frame.columns:
                continue
            mask=frame[lo].notna() & frame[hi].notna()
            finite=frame[mask]
            if finite.empty and not (stage=="calibrate" and kind=="CV-residual"):
                continue
            inside=(finite.observed>=finite[lo]) & (finite.observed<=finite[hi])
            width=finite[hi]-finite[lo]
            score=width+2/(1-level/100)*(np.maximum(0,finite[lo]-finite.observed)+
                                           np.maximum(0,finite.observed-finite[hi]))
            rows.append(dict(stage=stage,study=study,model=model,interval=kind,nominal=level,
                             covered=int(inside.sum()),n=len(finite),missing=int((~mask).sum()),
                             coverage=inside.mean(),width=width.mean(),winkler=score.mean()))
    return pd.DataFrame(rows)


def repeat_centers(local):
    rows=[]
    for study in ("D02","D04","D03","D05"):
        for role in ("dev","confirm"):
            path=local/role/(study+"_runs.csv")
            if not path.exists():
                continue
            raw=pd.read_csv(path)
            mask=raw.recipe_id.map(raw.recipe_id.value_counts())>1
            for row in raw[mask].itertuples():
                rows.append(dict(study=study,recipe=row.recipe_id,row=row.row_id,HV=row.HV))
    return pd.DataFrame(rows)


def gates(local, effects_frame, learning, ledger, coverage):
    if len(effects_frame):
        main=effects_frame.query("stage=='benchmark' and feature=='F1' and model=='SELECT' and reference=='BASE'")
    else:
        main=pd.DataFrame(columns=["study","improvement","seed"])
    med=main.groupby("study").improvement.median()
    complete=len(med)==4 and (main.groupby("study").seed.nunique()==5).all()
    g1=complete and med.mean()>=5 and (med>=0).sum()>=3 and med.min()>=-10 and (med>=5).sum()>=2
    result=[dict(gate="G1",status="PASS" if g1 else "FAIL" if complete else "INCONCLUSIVE",
                 evidence=f"Five-seed median per domain: {med.round(5).to_dict()}; equal-domain mean={med.mean():.6g}")]
    buds=[]
    for n in ("8","10"):
        sub=learning[(learning.budget.astype(str)==n)&(learning.model=="SELECT")&(learning.folds>=4)] if len(learning) else pd.DataFrame()
        if len(sub):
            groups=sub.groupby("study")
            sub=sub[sub.study.isin(groups.order.nunique()[groups.order.nunique()==10].index)]
            med2=sub.groupby("study").gain.median()
        else:
            med2=pd.Series(dtype=float)
        status="INCONCLUSIVE" if len(med2)<3 else "PASS" if med2.mean()>=5 and med2.min()>=-10 else "FAIL"
        buds.append(status)
        result.append(dict(gate="G2-"+n,status=status,
                           evidence=f"Domain median gains: {med2.round(5).to_dict()}; equal-domain mean={med2.mean():.6g}"))
    g2="FAIL" if "FAIL" in buds else "PASS" if all(k=="PASS" for k in buds) else "INCONCLUSIVE"
    result.append(dict(gate="G2",status=g2,evidence="Both nested coverage and effect criteria apply per budget."))
    conf = (effects_frame.query("stage=='confirm' and model=='SELECT' and reference=='BASE'")
            if len(effects_frame) else pd.DataFrame())
    med3 = conf.groupby("study").improvement.median().round(5).to_dict() if len(conf) else {}
    result.append(dict(gate="G3",status="INCONCLUSIVE",
                       evidence=f"Qualified single-track source not confirmed. D03 overlap status unresolved; D06/D08 unavailable unless separately audited. Retrospective effects: {med3}"))
    d05 = conf[conf.study=="D05"] if len(conf) else pd.DataFrame()
    if len(d05) and d05.seed.nunique()==5:
        d05_gain=d05.improvement.median()
        result.append(dict(gate="G3-D05",status="PASS_STRESS" if d05_gain>=-5 else "FAIL_STRESS",
                           evidence=f"Five-seed median gain {d05_gain:.6g}%; stress threshold -5%."))
    check=local/"validation.json"
    validated=json.loads(check.read_text(encoding="utf-8")) if check.is_file() else {}
    g0=validated.get("G0","INCONCLUSIVE")
    result.insert(0,dict(gate="G0",status=g0,evidence=validated.get("detail","Independent test/reproduction result pending.")))
    c=coverage.query("model=='SELECT' and interval=='CV-residual' and nominal==90") if len(coverage) else []
    can_apply=len(c)==4 and c.coverage.notna().all() and (c.coverage>=.75).all() and (c.missing==0).all()
    result.append(dict(gate="G4",status="REPORT_AVAILABLE" if can_apply else "PROBABILITY_PAUSED",
                       evidence="90% interval coverage and estimability are reported by domain; incomplete or <75% pauses application."))
    result.append(dict(gate="M03",status="SPATIAL_BLOCKED",evidence="Unverified raw XY axis, physical scale and origin mapping."))
    result.append(dict(gate="ACTIVE",status="NOT_RUN_BY_PROTOCOL" if not (g1 and g2=="PASS") else "PENDING",
                       evidence="Requires both G1 and G2."))
    state=("ENGINEERING_FAIL" if g0=="FAIL" else
           "EXPLORATORY_NUMERIC_FAIL" if not g1 and complete or g2=="FAIL" else "INCONCLUSIVE")
    return pd.DataFrame(result),state


def plot(dest,oof,eff,learn,decisions,covers,centers,counts):
    directory=dest/"figures"
    directory.mkdir(exist_ok=True)
    style={"font.family":"DejaVu Sans","font.size":9,"axes.spines.right":False,
           "axes.spines.top":False,"axes.grid":True,"axes.axisbelow":True,
           "grid.alpha":.24,"savefig.facecolor":"white","svg.fonttype":"none"}

    def save(fig,name,data):
        data.to_csv(directory/(name+".csv"),index=False)
        fig.savefig(directory/(name+".png"),dpi=220)
        fig.savefig(directory/(name+".svg"))
        plt.close(fig)

    with plt.rc_context(style):
        fig,ax=plt.subplots(figsize=(5.4,3.0),layout="constrained")
        xx=np.arange(len(counts))
        ax.bar(xx-.16,counts.n_runs,.32,label="Measured rows",color="#0072B2")
        ax.bar(xx+.16,counts.n_split_groups,.32,label="Split groups",color="#E69F00",hatch="//")
        ax.set(xticks=xx,xticklabels=counts.study,ylabel="Count")
        ax.legend(frameon=False)
        save(fig,"01_domains",counts)
        parity=oof.query("stage=='benchmark' and seed==42 and model in ['BASE','C0','SELECT']")
        if len(parity):
            vv=parity[["observed","predicted"]].to_numpy()
            low,high=np.nanmin(vv),np.nanmax(vv)
            fig,axs=plt.subplots(2,2,figsize=(7.0,6.6),layout="constrained",sharex=True,sharey=True)
            for ax,study in zip(axs.flat,DEV):
                ax.plot([low,high],[low,high],"--",color="#777777",linewidth=1)
                for k,name in enumerate(("BASE","C0","SELECT")):
                    p=parity[(parity.study==study)&(parity.model==name)]
                    ax.scatter(p.observed,p.predicted,label=name,marker=MARKERS[k],s=22,
                               edgecolors=COLORS[k],facecolors="none",linewidths=.9)
                ax.set(title=study,aspect="equal")
            axs[0,0].legend(frameon=False)
            fig.supxlabel("Observed hardness (reported HV)")
            fig.supylabel("OOF predicted hardness (reported HV)")
            save(fig,"02_oof_parity",parity)
        if len(eff):
            source=eff.query("stage=='benchmark' and model=='SELECT' and reference=='BASE'")
            if len(source):
                fig,ax=plt.subplots(figsize=(6.0,3.4),layout="constrained")
                for i,study in enumerate(DEV):
                    rr=source[source.study==study]
                    ax.scatter(rr.improvement,np.arange(len(rr))*.045+i-.09,color=COLORS[i],
                               marker=MARKERS[i],s=24)
                    if len(rr):
                        ax.scatter(rr.improvement.median(),i,marker="|",s=240,color="black")
                ax.axvline(0,color="#555555",linewidth=1)
                ax.axvline(5,color="#777777",linestyle="--",linewidth=1)
                ax.set(yticks=range(4),yticklabels=DEV,xlabel="SELECT improvement vs BASE (%)")
                save(fig,"03_relative_mae",source)
        weights=decisions.query("stage=='benchmark' and model=='C2'")
        if len(weights):
            fig,ax=plt.subplots(figsize=(5.7,3.1),layout="constrained")
            for i,study in enumerate(DEV):
                cell=weights[weights.study==study].weight.value_counts()
                ax.plot(cell.index.sort_values(),cell.sort_index().values,marker=MARKERS[i],
                        color=COLORS[i],label=study,linestyle=["-","--","-.",":"][i])
            ax.set(xticks=[0,.25,.5,.75,1],xlabel="Cascade mixture weight",ylabel="Outer-fold count")
            ax.legend(frameon=False,ncol=2)
            save(fig,"04_gate_weights",weights)
        if len(learn):
            order=["4","6","8","10","14","full"]
            e=learn[learn.model.isin(MODELS)].copy()
            fig,axs=plt.subplots(2,2,figsize=(7.2,5.7),layout="constrained",sharex=True)
            for ax,study in zip(axs.flat,DEV):
                for i,name in enumerate(MODELS):
                    values=e[(e.study==study)&(e.model==name)].groupby("budget").MAE.median().reindex(order)
                    ax.plot(range(6),values,marker=MARKERS[i],color=COLORS[i],label=name,linewidth=.9,markersize=4)
                ax.set(title=study,xticks=range(6),xticklabels=order)
            axs[0,0].legend(frameon=False,ncol=3,fontsize=7)
            fig.supxlabel("Training split groups")
            fig.supylabel("Median OOF MAE (reported HV)")
            save(fig,"05_learning",e)
        oracle=oof.query("stage=='benchmark' and seed==42 and model in ['O1_gp','O2_gp','O2_A3_gp','F1_gp_matched','SELECT']")
        if len(oracle):
            features=[]
            for (study,name),f in oracle.groupby(["study","model"]):
                features.append(dict(study=study,model=name,MAE=metric(f)["MAE"]))
            compare=pd.DataFrame(features)
            fig,ax=plt.subplots(figsize=(6.3,3.4),layout="constrained")
            for i,(name,f) in enumerate(compare.groupby("model")):
                ax.scatter([DEV.index(d)+(i-2)*.07 for d in f.study],f.MAE,
                           marker=MARKERS[i],color=COLORS[i],label=name)
            ax.set(xticks=range(4),xticklabels=DEV,ylabel="OOF MAE (reported HV)")
            ax.legend(frameon=False,ncol=2,fontsize=8)
            save(fig,"06_auxiliary_value",compare)
        if len(centers):
            fig,ax=plt.subplots(figsize=(5.3,3.0),layout="constrained")
            ids=list(centers.study.unique())
            for i,study in enumerate(ids):
                f=centers[centers.study==study]
                ax.scatter(np.arange(len(f))*.065+i-.15,f.HV,marker=MARKERS[i],color=COLORS[i])
            ax.set(xticks=range(len(ids)),xticklabels=ids,ylabel="Observed hardness (reported HV)")
            save(fig,"07_repeated_center",centers)
        if len(covers):
            c=covers[(covers.nominal==90)&covers.model.isin(["SELECT","C0"])]
            if len(c):
                fig,axs=plt.subplots(1,2,figsize=(7.2,3.3),layout="constrained")
                for i,((kind,name),f) in enumerate(c.groupby(["interval","model"])):
                    pos=[DEV.index(d)+(i-1)*.1 for d in f.study]
                    for ax,field in zip(axs,("coverage","width")):
                        ax.scatter(pos,f[field],marker=MARKERS[i],color=COLORS[i],label=f"{kind} {name}")
                for ax in axs:
                    ax.set(xticks=range(4),xticklabels=DEV)
                axs[0].axhline(.9,color="#777777",linestyle="--")
                axs[0].set(ylabel="Coverage fraction",ylim=(0,1.05))
                axs[1].set(ylabel="Mean interval width (HV)")
                axs[1].legend(frameon=False,fontsize=7)
                save(fig,"08_intervals",c)


def report(local):
    dest=local/"deliverables"
    dest.mkdir(exist_ok=True)
    oof,decisions,ledger=gather(local,dest)
    if oof.empty:
        raise ValueError("No actual model results available")
    oof.to_csv(dest/"oof_predictions.csv",index=False)
    decisions.to_csv(dest/"fold_decisions.csv",index=False)
    ledger.to_csv(dest/"run_ledger.csv",index=False)
    oof = oof[oof.run == oof.stage]
    decisions = decisions[decisions.run == decisions.stage]
    metric_inputs=oof[~oof.stage.isin(["learning","calibrate"])]
    rows=[dict(zip(("stage","study","seed","feature","model","permutation","budget"),key),**metric(frame))
          for key,frame in metric_inputs.groupby(["stage","study","seed","feature","model","permutation","budget"])]
    metrics=pd.DataFrame(rows)
    effects_frame, learn, cover, centers=effects(oof),curves(oof),reliability(oof),repeat_centers(local)
    g,state=gates(local,effects_frame,learn,ledger,cover)
    for name,obj in (("metrics",metrics),("negative_transfer",effects_frame),("learning_curves",learn),
                     ("uncertainty",cover),("gates",g),("repeat_center",centers)):
        obj.to_csv(dest/(name+".csv"),index=False)
    info=json.loads((local/"dev_audit.json").read_text(encoding="utf-8"))
    counts=pd.DataFrame([dict(study=study,**row) for study,row in info.items()])
    plot(dest,oof,effects_frame,learn,decisions,cover,centers,counts)
    if ledger.query("stage=='benchmark' and finished==scheduled").shape[0]:
        from .diagnostics import diagnostics
        diagnostics(local,dest)
    base=metrics.query("stage=='benchmark' and seed==42 and model in ['BASE','C0','C1','C2','C3','SELECT']")
    key=[]
    for study in DEV:
        for model in MODELS:
            item=base[(base.study==study)&(base.model==model)]
            if len(item):
                m=item.iloc[0]
                key.append(f"| {study} | {model} | {m.n_groups} | {m.MAE:.5f} | {m.RMSE:.5f} | {m.R2:.5f} |")
    ledger_lines=[f"| {r.stage} | {r.finished}/{r.scheduled} | {r.failed} |" for r in ledger.itertuples()]
    text=["# HEA_v8 Phase I-B v1.1 数值研究", "",f"当前研究状态 **{state}**。锁定协议 SHA-256：", "",
          f"`{PROTOCOL_SHA}`", "", "## 门槛", ""]
    text.extend(f"- **{row.gate} · {row.status}**。{row.evidence}" for row in g.itertuples())
    text.extend(["","## 主种子 42 的配方级内部验证","",
                 "| 来源 | 模型 | 组 | MAE (HV) | RMSE (HV) | OOF R² |","|---|---|---:|---:|---:|---:|",*key,
                 "","## 执行覆盖","", "| 阶段 | 已落盘 | 失败作业 |","|---|---:|---:|",*ledger_lines,
                 "","MAE 等权于分组。R² 来自拼接后的外层预测。重复 CV 用于稳定性描述；配对区间在主种子按组重抽样。实测辅助 O1/O2 为沉积后的条件预测，与前瞻主比较使用不同接口。前瞻模型用训练域内的预测辅助量。GP 区间为观测区间，级联蒙特卡洛忽略上游任务间相关性，残差区间为启发式。","",
                 "完整 OOF、内层试验、拟合来源、学习曲线、校准和图件源数据都在本地交付目录。未取得再分发许可的原件及逐工况标签仅在本地保存。"])
    (dest/"research_report_zh.md").write_text("\n".join(text)+"\n",encoding="utf-8")
    write_json(dest/"manifest.json",{f.relative_to(dest).as_posix():digest(f)
                                     for f in sorted(dest.rglob("*")) if f.is_file() and f.name!="manifest.json"})
    print(f"{state} | {len(oof)} OOF entries | {dest}",flush=True)
