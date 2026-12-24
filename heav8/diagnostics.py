"""Independent stress partitions and group-level permutation controls."""
from pathlib import Path
import json

import numpy as np
from threadpoolctl import threadpool_limits

from .benchmark import Log,fit_event,load_dataset,metadata,select
from .splits import inner_seed,partition
from .protocol import PROTOCOL

def stress_splits(frame, column, min_levels=3):
    levels = sorted(frame[column].unique())
    if len(levels) < min_levels:
        return
    for level in levels:
        test=frame.loc[frame[column]==level]
        train=frame.loc[~frame.split_group_id.isin(test.split_group_id)]
        yield level,train,test

def permute_group(frame,target,seed):
    groups = [g for _,g in frame.groupby("split_group_id",sort=True)]
    # Swap entire group response vectors. Unequal sizes require stratification by size.
    shuffled = frame.copy()
    rng = np.random.default_rng(seed)
    for size in sorted({len(g) for g in groups}):
        matching = [g for g in groups if len(g)==size]
        for new,old in zip(matching,rng.permutation(len(matching)),strict=True):
            shuffled.loc[new.index,target] = matching[old].sort_index()[target].to_numpy()
    return shuffled

def run(directory,datasets,kind):
    log=Log(Path(directory))
    (log.directory/"execution.json").write_text(json.dumps(metadata(),indent=2)+"\n")
    try:
        with threadpool_limits(1):
            for dataset in datasets:
                frame,targets=load_dataset(dataset)
                for target,repeats in targets.items():
                    if kind=="null":
                        cases=((seed,k,permute_group(frame,target,seed),s)
                               for seed in PROTOCOL["null_seeds"] for k,s in enumerate(repeats["42"]))
                        tasks=((seed,k,data.loc[s["train"]],data.loc[s["test"]],s["inner"],s["inner_seed"],
                                [("M6","F2")]) for seed,k,data,s in cases)
                    else:
                        feed="feeder_rpm" if "feeder_rpm" in frame else "feed_g_s"
                        fields=[(key,minimum) for key,minimum in (("P_W",2),(feed,3)) if key in frame]
                        fixed_models=([("M6","SS-raw"),("M6","SS-physics")] if dataset=="SS316L45"
                                else [("M6","F1"),("M6","F2"),("M9","F2")])
                        tasks=((field,level,tr,te,partition(tr,3,inner_seed(42,k)),inner_seed(42,k),
                                fixed_models)
                               for field,minimum in fields
                               for k,(level,tr,te) in enumerate(stress_splits(frame,field,minimum)))
                    for repeat,fold,tr,te,inner,seed,models in tasks:
                        for model,feature in models:
                            key=dict(dataset=dataset,target=target,repeat=repeat,fold=fold,
                                     model=model,feature=feature)
                            params,_,_=select(tr,target,model,feature,inner,seed,
                                              lambda item:log.write("inner_trials",key|item))
                            if params is None:
                                continue
                            mean,sd,event=fit_event(tr,te.drop(columns=target),target,model,feature,params,seed)
                            event.pop("quantiles",None)
                            log.write("diagnostic_fits",key|event)
                            for i,(track,y) in enumerate(te[target].items()):
                                log.write("diagnostic_predictions",key|dict(track_id=track,
                                    y=y*(100 if target=="dilution_fraction" else 1),
                                    yhat=None if mean is None else mean[i],sd=None if sd is None else sd[i],
                                    n_train=len(tr),n_test=len(te),status=event["status"]))
    finally:
        log.close()



