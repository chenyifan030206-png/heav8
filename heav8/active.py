"""Finite-pool historical replay with a restricted label-reveal interface."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from scipy.special import ndtr,xlogy
from sklearn.metrics import balanced_accuracy_score
from threadpoolctl import threadpool_limits

from .benchmark import Log,load_dataset,metadata
from .features import transform
from .models import fit
from .protocol import PROTOCOL

POLICIES = ("random","maximin","variance","entropy_variance")

def normalize(values):
    span = np.ptp(values,axis=0)
    return (values-values.min(axis=0))/np.where(span==0,1,span)

def maximin(distances,revealed,candidates):
    return distances[np.ix_(candidates,revealed)].min(axis=1)

def probability(mean,sd,lower,upper):
    return ndtr((upper-mean)/sd) - ndtr((lower-mean)/sd)

def acquisition(probs,stds,distances,policy,rng):
    if policy=="random":
        return rng.random(len(probs))
    if policy=="maximin":
        return distances
    if policy=="variance":
        return np.square(stds).sum(axis=1)
    entropy = -(xlogy(probs,probs)+xlogy(1-probs,1-probs)).mean(axis=1)
    return .5*normalize(entropy)+.5*normalize(stds.sum(axis=1))

def initial_groups(x,seed):
    dist = cdist(x,x)
    start = [int(np.random.default_rng(seed).integers(len(x)))]
    for _ in range(5):
        remaining = sorted(set(range(len(x)))-set(start))
        start.append(remaining[np.argmax(maximin(dist,start,remaining))])
    return start,dist

def fit_revealed(x,labels,revealed,model,params,seed):
    selected = labels[revealed]
    return [fit(x[revealed],selected[:,i],model,params,seed)
            for i in range(selected.shape[1])]

def replay(directory,datasets,folds=None):
    log = Log(Path(directory))
    (log.directory/"execution.json").write_text(json.dumps(metadata(),indent=2)+"\n")
    try:
        with threadpool_limits(1):
            for dataset in datasets:
                frame,targets = load_dataset(dataset)
                labels = list(targets)
                y = frame[labels].to_numpy(float)
                if "dilution_fraction" in labels:
                    y[:,labels.index("dilution_fraction")] *= 100
                for fold,split in enumerate(targets[labels[0]]["42"]):
                    if folds is not None and fold not in folds:
                        continue
                    pool = frame.loc[split["train"]]
                    test = frame.loc[split["test"]]
                    if pool.split_group_id.duplicated().any():
                        raise ValueError("Replay currently requires one recipe per split group")
                    train_values = y[frame.index.get_indexer(pool.index)]
                    test_values = y[frame.index.get_indexer(test.index)]
                    for seed in range(PROTOCOL["active_seed_start"],PROTOCOL["active_seed_stop_exclusive"]):
                        initial,distance = initial_groups(normalize(transform(pool,"F1")),seed)
                        first_y = train_values[initial]
                        low, high = np.quantile(first_y,[.25,.75],axis=0)
                        if "HV" in labels:
                            i=labels.index("HV")
                            low[i],high[i] = np.median(first_y[:,i]),np.inf
                        enabled = [i for i,label in enumerate(labels)
                                   if label in {"HV","dilution_fraction","W_mm","H_mm"}]
                        truth = ((test_values[:,enabled]>=low[enabled]) &
                                 (test_values[:,enabled]<=high[enabled])).all(axis=1)
                        for model,feature,params in [
                            ("M6","F1",{"ard":False,"shape":"m32"}),
                            ("M9","F2",{"interaction":False,"w":.5})]:
                            xp,xt = transform(pool,feature),transform(test,feature)
                            cache = {}
                            for policy in POLICIES:
                                rng = np.random.default_rng(seed)
                                revealed = initial.copy()
                                while True:
                                    budget = len(revealed)
                                    selected = train_values[revealed]
                                    # The ordered index key reproduces identical shared fit inputs.
                                    training_key = tuple(revealed)
                                    if training_key not in cache:
                                        cache[training_key] = fit_revealed(xp,train_values,revealed,
                                                                          model,params,seed)
                                    fitted = cache[training_key]
                                    key = dict(dataset=dataset,fold=fold,seed=seed,model=model,
                                               feature=feature,policy=policy,budget=budget)
                                    if budget in {6,8,10,12,14}:
                                        pred,sd = map(np.column_stack,zip(*(m.predict(xt) for m in fitted)))
                                        marg = probability(pred[:,enabled],sd[:,enabled],low[enabled],high[enabled])
                                        joint = marg.prod(axis=1)
                                        feasible = np.maximum(0,1-(1-marg).sum(axis=1))>=.8
                                        for i,label in enumerate(labels):
                                            scale = np.ptp(np.quantile(first_y[:,i],[.25,.75]))
                                            log.write("active_metrics",key|dict(target=label,
                                                mae=np.abs(pred[:,i]-test_values[:,i]).mean(),
                                                reference_iqr=scale,n_train=budget,n_test=len(test),
                                                brier=np.mean((joint-truth)**2),
                                                balanced_accuracy=balanced_accuracy_score(truth,feasible)
                                                    if len(set(truth))==2 else None,
                                                feasible_truth=int(truth.sum()),
                                                false_feasible=int((feasible & ~truth).sum()),status="OK"))
                                    if budget>=min(14,len(pool)):
                                        break
                                    candidates = sorted(set(range(len(pool)))-set(revealed))
                                    pred,sd = map(np.column_stack,zip(*(m.predict(xp[candidates]) for m in fitted)))
                                    scale = np.ptp(np.quantile(selected,[.25,.75],axis=0),axis=0)
                                    scale = np.where(scale>0,scale,np.maximum(selected.std(axis=0),1e-12))
                                    marg = probability(pred[:,enabled],sd[:,enabled],low[enabled],high[enabled])
                                    scores = acquisition(marg,sd/scale,maximin(distance,revealed,candidates),policy,rng)
                                    nxt = candidates[int(np.argmax(scores))]
                                    kernel_payload = "|".join(str(m.model.kernel_) for m in fitted)
                                    model_hash = hashlib.sha256(kernel_payload.encode()+selected.tobytes()).hexdigest()
                                    log.write("active_trace",key|dict(revealed=";".join(pool.index[revealed]),
                                        queried=pool.index[nxt],candidate_scores=json.dumps(dict(zip(pool.index[candidates],
                                        scores.tolist(),strict=True))),predictor_sha256=model_hash,status="OK"))
                                    revealed.append(nxt)
    finally:
        log.close()



