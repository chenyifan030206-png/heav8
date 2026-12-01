"""Locked small-sample curves using shared nested group subsets."""
import numpy as np
from threadpoolctl import threadpool_limits

from .benchmark import Log, load_dataset, select, fit_event, metadata
from .splits import partition
from .protocol import PROTOCOL
import json
from pathlib import Path

DEFAULTS = {"M1":{"alpha":1},"M6":{"ard":False,"shape":"m32"},
            "M9":{"interaction":False,"w":0.5},"M8-Fast":{}}
FEATURES = {"M1":"F2","M9":"F2","M8-Fast":"F2"}

def learning(directory,datasets,models,labels=None,folds=None):
    log = Log(Path(directory))
    (log.directory/"execution.json").write_text(json.dumps(metadata()|{"learning_inner_seed_policy":"outer_repeat_fold"},indent=2)+"\n")
    try:
        with threadpool_limits(1):
            for dataset in datasets:
                frame,targets = load_dataset(dataset)
                for label, repeats in targets.items():
                    if labels is not None and label not in labels:
                        continue
                    for fold,split in enumerate(repeats["42"]):
                        if folds is not None and fold not in folds:
                            continue
                        pool = frame.loc[split["train"]]
                        test = frame.loc[split["test"]]
                        actual = test[label].to_numpy()*(100 if label=="dilution_fraction" else 1)
                        names = sorted(pool.split_group_id.unique())
                        state = split["inner_seed"]
                        cache = {}
                        for seed in PROTOCOL["learning_seeds"]:
                            order = np.random.default_rng(seed).permutation(names)
                            for size in PROTOCOL["learning_sizes"]:
                                n = len(names) if size=="full" else size
                                if n > len(names):
                                    continue
                                train = pool.loc[pool.split_group_id.isin(order[:n])]
                                inner = partition(train,PROTOCOL["inner_folds"],state) if n>=6 else None
                                for model in models:
                                    for feature in (("F1","F2") if model=="M6" else (FEATURES[model],)):
                                        key = dict(dataset=dataset,target=label,outer_fold=fold,
                                                   subset_seed=seed,n_groups=n,budget=size,
                                                   model=model,feature=feature)
                                        cached_key=(model,feature,tuple(train.index))
                                        if cached_key not in cache:
                                            trials=[]
                                            if model=="M8-Fast":
                                                params = {}
                                                if inner:
                                                    for k,s in enumerate(inner):
                                                        trials.append(dict(train_ids=";".join(s["train"]),
                                                            eval_ids=";".join(s["test"]),n_train=len(s["train"]),
                                                            n_test=len(s["test"]),seed=state,params="{}",
                                                            status="FIXED_NO_HPO",details="Audited membership only",
                                                            jitter=None,fitted_kernel="",seconds=0,
                                                            config_id=None,inner_fold=k,mae=None))
                                            elif n==4:
                                                params = DEFAULTS[model]
                                            else:
                                                params,_,_ = select(train,label,model,feature,inner,state,trials.append)
                                            outcome=(None,None,None) if params is None else fit_event(
                                                train,test.drop(columns=label),label,model,feature,params,state)
                                            cache[cached_key]=(trials,outcome)
                                            reuse=False
                                        else:
                                            reuse=True
                                        trials,(mean,_,event)=cache[cached_key]
                                        for trial in trials:
                                            log.write("inner_trials",key|trial|{"reused_identical_fit":reuse})
                                        if event is None:
                                            log.write("learning_curves",key|dict(mae=None,n_train=len(train),
                                                n_test=len(test),status="NO_VALID_INNER_CONFIG"))
                                            continue
                                        event.pop("quantiles",None)
                                        log.write("outer_fits",key|event|{"reused_identical_fit":reuse})
                                        log.write("learning_curves",key|dict(
                                            mae=None if mean is None else np.abs(mean-actual).mean(),
                                            n_train=len(train),n_test=len(test),status=event["status"]))
    finally:
        log.close()







