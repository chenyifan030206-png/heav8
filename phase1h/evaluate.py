"""Matched recipe-level DEV prediction, finite differences, and learning curves."""
import argparse
import hashlib
from importlib.metadata import version
from pathlib import Path
from itertools import combinations
import json
import time

import numpy as np
import pandas as pd
from scipy.special import ndtr
from sklearn.linear_model import BayesianRidge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from phase1g import data as source
from phase1g.analysis import model as baseline, summary
from phase1f4a.tensile import decode
from heav8_phase1b.models import tab_model, verified_checkpoint
from .model import CONFIG, ROOT, MODELS, Posterior, Trend, logged, physical, residual_support

BASE = ROOT.parent
PROJECT = BASE.parents[2]
LOCAL = ROOT / "local"
REPORTS = ROOT / "reports"
TARGETS = source.Y
PROCESS_COLUMNS = {
    "AIMEN": ["E","S","spot","M","str1","str2","str3"],
    "LuoTi_round": ["E","S"],
    "LuoTi_flat": ["E","S"],
    "LuoAl": ["E","S","layer","hatch"],
}


def write(name, rows, folder=REPORTS):
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(folder/name, index=False, lineterminator="\n")


def datasets():
    source.LOCAL = BASE.parent/"phase1g_worktree/phase1g/local"
    frame_map, _, _ = source.load()
    for domain, data in frame_map.items():
        fields = source.X[domain]
        grouped = data.dropna(subset=["group",*fields])
        if domain == "AIMEN":
            with source.ZipFile(BASE.parent/"phase1e_worktree/phase1e/local/Testing.zip") as archive:
                recipes = pd.read_csv(archive.open("Testing/parameters.csv")).set_index("ID")
            density = grouped.ID.map(recipes["Power density [W/mm2]"])
            grouped = grouped.assign(spot=np.round(2*np.sqrt(grouped.power/(np.pi*density)),2))
            if grouped.groupby("group").spot.nunique().max() != 1:
                raise ValueError("Spot size varies within frozen group")
            for j in (1,2,3):
                grouped[f"str{j}"] = (grouped.strategy == j).astype(float)
            fields = ["power","speed","spot","feed","str1","str2","str3"]
        grouped = grouped.groupby("group",as_index=False)[fields+TARGETS].mean()
        yield domain, grouped[fields].to_numpy(), grouped[TARGETS].to_numpy(), grouped.group.to_numpy()


def exact_pairs(x, domain):
    p = physical(logged(x,domain),domain)
    for a,b in combinations(range(len(x)),2):
        d = p[b]-p[a]
        moving = np.flatnonzero(np.abs(d)>CONFIG["contrast_tolerance"])
        if len(moving)==1:
            j = moving[0]
            name = PROCESS_COLUMNS[domain][j]
            if name in {"E","M","S"}:
                yield (a,b,name,d[j]) if d[j]>0 else (b,a,name,-d[j])


def point_rows(meta, groups, truth, prediction=None, posterior=None, draws=None):
    if posterior is not None:
        prediction = posterior.moments()[0]
        nll, crps, lo, hi = posterior.marginal_scores(truth)
    elif draws is not None:
        prediction = draws.mean(axis=0)
        lo, hi = np.quantile(draws,[.05,.95],axis=0)
        crps = (np.abs(draws-truth).mean(axis=0)
                -.5*np.abs(draws-np.roll(draws,len(draws)//2,axis=0)).mean(axis=0))
        nll = np.full(len(truth),np.nan)
    else:
        nll = crps = lo = hi = np.full(len(truth),np.nan)
    for i,group in enumerate(groups):
        p, y = prediction[i], truth[i]
        yield {**meta,"recipe":group,"truth":y,"pred":p,"absolute_error":abs(y-p),
               "CRPS":crps[i],"NLL":nll[i],"lo90":lo[i],"hi90":hi[i],
               "coverage90":float(lo[i]<=y<=hi[i]) if np.isfinite(lo[i]) else np.nan,
               "width90":hi[i]-lo[i]}


def metrics(rows, by):
    frame = pd.DataFrame(rows)
    results = []
    for ids, values in frame.groupby(by,sort=False):
        y,p = values.truth.to_numpy(),values.pred.to_numpy()
        vals = {**dict(zip(by,ids)),"n_eval":len(y),**summary(y,p)}
        vals.update({col:values[col].mean() for col in ["CRPS","NLL","coverage90","width90"]})
        vals["AE90"] = np.quantile(values.absolute_error,.9)
        vals["max_AE"] = values.absolute_error.max()
        results.append(vals)
    return results


def tasks(n):
    for seed in CONFIG["seeds"]:
        for fold,(a,b) in enumerate(KFold(CONFIG["outer_folds"],shuffle=True,random_state=seed).split(np.arange(n))):
            yield "outer",seed,fold,len(a),a,b
        order = np.random.default_rng(seed).permutation(n)
        held = min(max(3,n//5),n-4)
        kept, test = order[:-held],order[-held:]
        for shot in sorted(set(CONFIG["shots"]+[len(kept)])):
            if shot<=len(kept):
                yield "curve",seed,-1,shot,kept[:shot],test


def interval_post(est, xt, y):
    mean,sd=est.predict(xt,return_std=True)
    return Posterior(np.ones(1),mean[None],np.diag(sd**2)[None])


def select_tab(kind, seed, shot):
    return seed==CONFIG["tab_seed"] and (kind=="outer" or shot in CONFIG["tab_shots"])


def scalar_run(tab_only=False, data_frames=None):
    points, diffs, audits, support, failures = [],[],[],[],[]
    elapsed = time.perf_counter()
    if tab_only:
        weight=verified_checkpoint(PROJECT,"fast")
        (LOCAL/"tab_manifest.json").write_text(json.dumps({
            "weight":weight.name,"sha256":hashlib.sha256(weight.read_bytes()).hexdigest(),
            "tabpfn":version("tabpfn"),"torch":version("torch"),
            "scope":"first seed and 4/8-shot fixed holdout, n_estimators=2, CPU",
            "pretraining_overlap":"not verifiable"},indent=2))
    for domain,xx,yy,gg in (datasets() if data_frames is None else data_frames):
        for j,target in enumerate(TARGETS):
            available=np.isfinite(yy[:,j])
            x,y,g=xx[available],yy[available,j],gg[available]
            pair_list=list(exact_pairs(x,domain))
            for kind,seed,fold,shot,a,b in tasks(len(y)):
                if tab_only and not select_tab(kind,seed,shot):
                    continue
                assert not set(g[a]) & set(g[b])
                meta=dict(domain=domain,target=target,kind=kind,seed=seed,fold=fold,shot=shot,
                          train_groups=";".join(g[a]))
                if tab_only:
                    try:
                        est=tab_model(PROJECT,seed,"fast").set_params(n_estimators=2)
                        pred=est.fit(x[a],y[a]).predict(x[b])
                        points.extend(point_rows(dict(meta,model="TabPFN"),g[b],y[b],prediction=pred))
                    except (ValueError,RuntimeError) as error:
                        failures.append(dict(meta,model="TabPFN",error=str(error)))
                    continue
                for name in ("Ridge","RSM","Bayesian_Ridge"):
                    if name=="Bayesian_Ridge":
                        est=make_pipeline(StandardScaler(),BayesianRidge()).fit(x[a],y[a])
                        args={"posterior":interval_post(est,x[b],y[b])}
                    else:
                        args={"prediction":baseline(name).fit(x[a],y[a]).predict(x[b])}
                    points.extend(point_rows(dict(meta,model=name),g[b],y[b],**args))
                test_lookup={i:k for k,i in enumerate(b)}
                for name in MODELS:
                    fit=Trend().fit(x[a],y[a],domain,name)
                    points.extend(point_rows(dict(meta,model=name),g[b],y[b],posterior=fit.posterior(x[b],observation=True)))
                    if kind!="outer":
                        continue
                    common=dict(meta,model=name)
                    batch=np.vstack([fit.anchor,x[b]])
                    d=np.column_stack([-np.ones(len(b)),np.eye(len(b))])
                    latent=fit.posterior(batch)
                    observation=fit.posterior(batch,observation=True)
                    latent_delta, future_delta=latent.linear(d), observation.linear(d)
                    md,vc=latent_delta.moments()
                    _,vo=future_delta.moments()
                    def positive_probability(delta):
                        sd=np.sqrt(np.maximum(np.diagonal(delta.covariances,axis1=-2,axis2=-1),1e-14))
                        return delta.weights@ndtr(delta.means/sd)
                    latent_pos, future_pos=map(positive_probability,(latent_delta,future_delta))
                    mean,cov=latent.moments()
                    reference=g[a][np.flatnonzero(np.all(x[a]==fit.anchor,axis=1))[0]]
                    for i,k in enumerate(b):
                        audits.append(dict(common,reference=reference,recipe=g[k],reference_mean=mean[0],
                                           candidate_mean=mean[i+1],reference_var=cov[0,0],candidate_var=cov[i+1,i+1],
                                           cross_cov=cov[0,i+1],delta_mean=md[i],delta_latent_var=vc[i,i],
                                           delta_future_var=vo[i,i],p_latent_gain=latent_pos[i],p_future_gain=future_pos[i],assumed_noise_node_min=min(n.noise for n in fit.nodes)*fit.y_scale,
                                           assumed_noise_node_max=max(n.noise for n in fit.nodes)*fit.y_scale,
                                           max_condition=max(fit.condition_numbers),node_weights=";".join(map(str,fit.weights))))
                    pairs=[(p,q,axis,h) for p,q,axis,h in pair_list if p in test_lookup and q in test_lookup]
                    if pairs:
                        op=np.zeros((len(pairs),len(b)))
                        for k,(p,q,_,_) in enumerate(pairs):
                            op[k,test_lookup[p]],op[k,test_lookup[q]]=-1,1
                        truths=np.array([y[q]-y[p] for p,q,_,_ in pairs])
                        labels=[g[p]+" -> "+g[q] for p,q,_,_ in pairs]
                        post=fit.posterior(x[b],observation=True).linear(op)
                        pm,pc=fit.posterior(x[b]).linear(op).moments()
                        for i,row in enumerate(point_rows(common,labels,truths,posterior=post)):
                            diffs.append(dict(row,axis=pairs[i][2],step=pairs[i][3],
                                              slope_mean=pm[i]/pairs[i][3],delta_latent_var=pc[i,i],
                                              sign_correct=int(np.sign(row["pred"])==np.sign(row["truth"])),
                                              sign_resolved=int(row["lo90"]>0 or row["hi90"]<0)))
                    if name not in {"physical_anchored","contrast_anchored","physical_linear"}:
                        continue
                    z=fit.z
                    centered=z-z.mean(axis=0)
                    singular=np.linalg.svd(centered,compute_uv=False)
                    train_indices={idx:j for j,idx in enumerate(a)}
                    matched=np.array([z[train_indices[v]]-z[train_indices[u]] for u,v,_,_ in pair_list
                                      if u in train_indices and v in train_indices])
                    matched_rank=np.linalg.matrix_rank(matched) if len(matched) else 0
                    for k,axis in enumerate(PROCESS_COLUMNS[domain]):
                        if axis not in {"E","M","S"}:
                            continue
                        q=np.zeros((2,z.shape[1]))
                        step=CONFIG["contrast_step"]
                        q[:,k]=[-step/2,step/2]
                        pm,pc=fit.direction_components(*q)
                        count=sum(p in a and r in a and v==axis for p,r,v,_ in pair_list)
                        support.append(dict(common,axis=axis,rank=np.linalg.matrix_rank(centered),matched_contrast_rank=matched_rank,
                                            singular_values=";".join(map(str,singular)),residual_support=fit.support[k],
                                            observed_min=z[:,k].min(),observed_max=z[:,k].max(),
                                            prior_sd_multiplier=np.sqrt(fit.shrink[k]),nearest_endpoint_distance_max=np.max(np.min(np.linalg.norm(q[:,None]-z[None],axis=2),axis=1)),
                                            exact_train_pairs=count,exact_total_pairs=sum(item[2]==axis for item in pair_list),
                                            both_endpoints_in_marginal_range=z[:,k].min()<=-step/2 and z[:,k].max()>=step/2,
                                            trend_delta=pm[0],residual_delta=pm[1],trend_sd=np.sqrt(max(pc[0,0],0)),
                                            residual_sd=np.sqrt(max(pc[1,1],0)),cross_cov=pc[0,1],
                                            slope_mean=pm.sum()/step,slope_sd=np.sqrt(max(pc.sum(),0))/step))
        print(domain,len(points),round(time.perf_counter()-elapsed,1),flush=True)
    keys=["domain","target","kind","seed","shot","model"]
    if tab_only:
        write("tab_points.csv",points,LOCAL)
        write("tab_failures.csv",failures or [{"status":"none"}])
        return
    write("scalar_predictions.csv",points,LOCAL)
    write("reference_difference_points.csv",diffs,LOCAL)
    write("joint_trend_uncertainty_audit.csv",audits)
    write("contrast_identifiability.csv",support)


def transformed_run():
    records=[]
    joint=[]
    for domain,x,y,g in datasets():
        valid=np.isfinite(y).all(axis=1)&(y[:,0]>0)&(y[:,0]<y[:,1])&(y[:,2]>0)
        x,y,g=x[valid],y[valid],g[valid]
        for kind,seed,fold,shot,a,b in tasks(len(y)):
            if kind!="curve" or shot not in (4,8,16):
                continue
            meta=dict(domain=domain,kind=kind,seed=seed,fold=fold,shot=shot,train_groups=";".join(g[a]))
            train=y[a]
            z=np.c_[np.log(train[:,1]),np.log(train[:,0]/(train[:,1]-train[:,0])),np.log(train[:,2])]
            for mode in ("trend_GP","physical_anchored"):
                for tag,values in (("raw",train),("log",np.log(train)),("mechanical",z)):
                    rng=np.random.default_rng(CONFIG["mechanics"]["seed"]+seed)
                    sims=np.stack([Trend().fit(x[a],v,domain,mode).posterior(x[b],observation=True)
                                   .sample(rng,CONFIG["mechanics"]["draws"])[rng.permutation(CONFIG["mechanics"]["draws"])]
                                   for v in values.T],axis=-1)
                    if tag=="mechanical":
                        sims=decode(sims,3)
                    elif tag=="log":
                        sims=np.exp(sims)
                    for j,target in enumerate(TARGETS):
                        records.extend(point_rows(dict(meta,target=target,model=mode+"_"+tag),g[b],y[b,j],draws=sims[:,:,j]))
                    if tag!="mechanical":
                        continue
                    models=[Trend().fit(x[a],v,domain,mode) for v in values.T]
                    anchor=models[0].anchor
                    q=np.vstack([anchor,x[b]])
                    iid=g[a][np.flatnonzero(np.all(x[a]==anchor,axis=1))[0]]
                    for future in (False,True):
                        count=CONFIG["mechanics"]["draws"]
                        draws=np.stack([m.posterior(q,observation=future).sample(rng,count)[rng.permutation(count)]
                                        for m in models],axis=-1)
                        decoded=decode(draws,3)
                        delta=decoded[:,1:]-decoded[:,:1]
                        for i,recipe in enumerate(g[b]):
                            item=dict(meta,model=mode,reference=iid,recipe=recipe,
                                      estimand="future_two_independent" if future else "latent",
                                      p_UTS_and_EL_gain=np.mean((delta[:,i,1:]>0).all(axis=1)))
                            for j,target in enumerate(TARGETS):
                                vals=delta[:,i,j]
                                lo,hi=np.quantile(vals,[.05,.95])
                                item.update({f"{target}_delta_mean":vals.mean(),f"{target}_delta_sd":vals.std(),
                                             f"{target}_lo90":lo,f"{target}_hi90":hi})
                            joint.append(item)
    write("mechanical_joint_reference_differences.csv",joint,LOCAL)
    write("transformed_predictions.csv",records,LOCAL)
    write("mechanical_transform_ablation.csv",metrics(records,["domain","target","kind","seed","shot","model"]))


def aggregate():
    point=pd.read_csv(LOCAL/"scalar_predictions.csv")
    if (LOCAL/"tab_points.csv").stat().st_size>2:
        point=pd.concat([point,pd.read_csv(LOCAL/"tab_points.csv")],ignore_index=True)
    by=["domain","target","kind","seed","shot","model"]
    # Fold sizes can differ. A seed's pooled OOF is one estimand, independent of fold size.
    outer=point[point.kind=="outer"].assign(shot=-1)
    write("matched_predictor_metrics.csv",metrics(outer.to_dict("records"),by))
    write("sample_efficiency_curves.csv",metrics(point[point.kind=="curve"].to_dict("records"),by))
    diffs=pd.read_csv(LOCAL/"reference_difference_points.csv")
    result=metrics(diffs.to_dict("records"),["domain","target","axis","seed","model"])
    extra=diffs.groupby(["domain","target","axis","seed","model"])[["sign_correct","sign_resolved"]].mean()
    for row in result:
        row.update(extra.loc[tuple(row[k] for k in extra.index.names)].to_dict())
    for domain in PROCESS_COLUMNS:
        for axis in ("E","M","S"):
            if not any(row["domain"]==domain and row["axis"]==axis for row in result):
                result.append(dict(domain=domain,axis=axis,status="NO_EXACT_HELDOUT_PAIR"))
    write("reference_difference_metrics.csv",result)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=["scalar","tab","transformed","aggregate"])
    stage=parser.parse_args().stage
    LOCAL.mkdir(exist_ok=True)
    {"scalar":scalar_run,"tab":lambda:scalar_run(True),"transformed":transformed_run,"aggregate":aggregate}[stage]()
