"""Locked small-sample curves using shared nested group subsets."""
import numpy as np
from threadpoolctl import threadpool_limits

from .benchmark import Log, load_dataset, select, fit_event, metadata
from .splits import partition, inner_seed
import json
from pathlib import Path

DEFAULTS = {"M1":{"alpha":1},"M6":{"ard":False,"shape":"m32"},
            "M9":{"interaction":False,"w":0.5},"M8-Fast":{}}
FEATURES = {"M1":"F2","M9":"F2","M8-Fast":"F2"}

def learning(directory,datasets,models,labels=None):
    log = Log(Path(directory))
    (log.directory/"execution.json").write_text(json.dumps(metadata(),indent=2)+"\n")
    try:
        with threadpool_limits(1):
            for dataset in datasets:
                frame,targets = load_dataset(dataset)
                for label, repeats in targets.items():
                    if labels is not None and label not in labels:
                        continue
                    for fold,split in enumerate(repeats["42"]):
                        pool = frame.loc[split["train"]]
                        test = frame.loc[split["test"]]
                        actual = test[label].to_numpy()*(100 if label=="dilution_fraction" else 1)
                        names = sorted(pool.split_group_id.unique())
                        for seed in range(100,110):
                            order = np.random.default_rng(seed).permutation(names)
                            for size in (4,6,8,10,14,"full"):
                                n = len(names) if size=="full" else size
                                if n > len(names):
                                    continue
                                train = pool.loc[pool.split_group_id.isin(order[:n])]
                                state = inner_seed(seed,fold)
                                inner = partition(train,3,state) if n>=6 else None
                                for model in models:
                                    for feature in (("F1","F2") if model=="M6" else (FEATURES[model],)):
                                        key = dict(dataset=dataset,target=label,outer_fold=fold,
                                                   subset_seed=seed,n_groups=n,budget=size,
                                                   model=model,feature=feature)
                                        if n==4:
                                            params = DEFAULTS[model]
                                        else:
                                            params,_,_ = select(train,label,model,feature,inner,state,
                                                lambda row:log.write("inner_trials",key|row))
                                        if params is None:
                                            log.write("learning_curves",key|dict(mae=None,n_train=len(train),
                                                n_test=len(test),status="NO_VALID_INNER_CONFIG"))
                                            continue
                                        mean,_,event = fit_event(train,test.drop(columns=label),label,
                                                                  model,feature,params,state)
                                        event.pop("quantiles",None)
                                        log.write("outer_fits",key|event)
                                        log.write("learning_curves",key|dict(
                                            mae=None if mean is None else np.abs(mean-actual).mean(),
                                            n_train=len(train),n_test=len(test),status=event["status"]))
    finally:
        log.close()


