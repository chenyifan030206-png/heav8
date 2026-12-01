"""Selection and evaluation over immutable fold records."""
import csv
import json
import os
from pathlib import Path
import platform
import subprocess
import time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .data import digest
from .features import transform
from .models import configurations, fit, checkpoint_audit, ModelBlocked
from .splits import TARGETS

BASELINE = tuple(f"M{i}" for i in range(7))
MAIN = BASELINE + ("M7","M8-Fast","M8","M9")
ABLATIONS = ("M9-additive","M9-interaction")

def pairs(dataset,models):
    for model in models:
        if model == "M0":
            yield model, "SS-raw" if dataset=="SS316L45" else "F1"
        elif dataset == "SS316L45" and not model.startswith("M9"):
            yield model,"SS-raw"
            yield model,"SS-physics"
        elif dataset != "SS316L45":
            families = ["F2"] if model.startswith("M9") else ["F1","F2"]
            if model in {"M1","M6","M7","M8-Fast","M8"}:
                families += ["F0","F3"]
            for feature in families:
                yield model,feature

def load_dataset(dataset):
    base = "HEA25" if dataset=="HEA25-calibrated" else dataset
    data = Path(f"data/processed/{base}.csv")
    path = Path(f"configs/splits/{base}.json")
    split = json.loads(path.read_text())
    if digest(data) != split["source_sha256"]:
        raise ValueError(f"Frozen dataset hash mismatch: {dataset}")
    frame = pd.read_csv(data).set_index("track_id",drop=False)
    if dataset=="HEA25-calibrated":
        lookup = pd.read_csv("data/manifests/HEA25-figure4-calibration.csv").set_index("rpm").pixel_g_s
        frame["feed_g_s"] = frame.pop("feeder_rpm").map(lookup)
    return frame, split["targets"]

def round_fit(train, query, label, model, feature, params, seed):
    x = transform(train,feature)
    y = train[label].to_numpy(float)
    if label == "dilution_fraction":
        y = 100*y
    fitted = fit(x,y,model,params,seed)
    mean, sd = fitted.predict(transform(query,feature))
    return mean, sd, fitted

def fit_event(train, query, label, model, feature, params, seed):
    start = time.perf_counter()
    event = {"train_ids": ";".join(train.index), "eval_ids": ";".join(query.index),
             "n_train":len(train), "n_test":len(query), "seed":seed,
             "params":json.dumps(params,sort_keys=True)}
    try:
        mean, sd, fitted = round_fit(train,query,label,model,feature,params,seed)
    except (ModelBlocked,ValueError,RuntimeError,np.linalg.LinAlgError,AttributeError) as error:
        event.update(status="MODEL_BLOCKED" if isinstance(error,ModelBlocked) else "FAIL",
                     details=f"{type(error).__name__}: {error}", jitter=None, fitted_kernel="")
        mean, sd = None, None
    else:
        event.update(status="OK",details=json.dumps(fitted.warnings),
                     jitter=fitted.jitter,fitted_kernel=str(getattr(fitted.model,"kernel_","")))
        event["quantiles"] = fitted.quantiles
    event["seconds"] = time.perf_counter() - start
    return mean,sd,event

def select(train,label,model,feature,inner,seed,log):
    grid = configurations(model)
    if model == "M0":
        return {},0,None
    scores = []
    for index,params in enumerate(grid):
        errors = []
        valid = True
        for k,split in enumerate(inner):
            v = train.loc[split["test"]]
            actual = v[label].to_numpy()*(100 if label=="dilution_fraction" else 1)
            mean,_,event = fit_event(train.loc[split["train"]],v.drop(columns=label),label,
                                     model,feature,params,(seed+k)%(2**32))
            event.pop("quantiles",None)
            log(dict(event,config_id=index,inner_fold=k,
                     mae=None if mean is None else float(np.abs(mean-actual).mean())))
            if mean is None:
                valid = False
                if event["status"] == "MODEL_BLOCKED":
                    return None,None,None
            else:
                errors.extend(np.abs(mean-actual))
        if valid:
            scores.append((index,float(np.mean(errors))))
    if not scores:
        return None,None,None
    best = min(score for _,score in scores)
    idx,score = next((idx,score) for idx,score in scores if score <= best*1.01)
    return grid[idx],idx,score

class Log:
    def __init__(self,directory):
        self.directory = directory
        self.files = {}
        self.directory.mkdir(parents=True,exist_ok=False)

    def write(self,name,row):
        if name not in self.files:
            fp = (self.directory/f"{name}.csv").open("x",encoding="utf-8",newline="")
            writer = csv.DictWriter(fp,fieldnames=list(row),lineterminator="\n")
            writer.writeheader()
            self.files[name] = fp,writer
        fp, writer = self.files[name]
        writer.writerow(row)
        fp.flush()

    def close(self):
        for fp,_ in self.files.values():
            fp.close()

def metadata():
    import sys
    device = os.environ.get("HEAV8_TABPFN_DEVICE","cpu")
    lock = Path("requirements-tabpfn-gpu.lock" if device.startswith("cuda") else "requirements-tabpfn.lock")
    accelerator = None
    if device.startswith("cuda"):
        import torch
        accelerator = {"name":torch.cuda.get_device_name(0),"torch":torch.__version__,"cuda":torch.version.cuda}
    return {"git":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
            "command":sys.argv, "python":sys.version, "platform":platform.platform(),
            "processor":platform.processor(),"threads":1,
            "tabpfn_device":device,"accelerator":accelerator,
            "tabpfn_lock_sha256":digest(lock) if lock.is_file() else None,
            "protocol_sha256":digest(Path("configs/protocol.yaml")),
            "grid_sha256":digest(Path("configs/models.yaml")),
            "requirements_sha256":digest(Path("requirements.lock"))}

def benchmark(directory,datasets,seeds,models,labels=None,folds=None):
    checkpoint_audit()
    log = Log(Path(directory))
    (log.directory/"execution.json").write_text(json.dumps(metadata(),indent=2)+"\n")
    try:
        with threadpool_limits(1):
            for dataset in datasets:
                frame,targets = load_dataset(dataset)
                for label, repeats in targets.items():
                    if labels is not None and label not in labels:
                        continue
                    for seed in seeds:
                        for k,split in enumerate(repeats[str(seed)]):
                            if folds is not None and k not in folds:
                                continue
                            train = frame.loc[split["train"]]
                            test = frame.loc[split["test"]].drop(columns=label)
                            iqr = float(train[label].quantile(.75)-train[label].quantile(.25))
                            iqr *= 100 if label=="dilution_fraction" else 1
                            fitted = []
                            for model,feature in pairs(dataset,models):
                                group = dict(dataset=dataset,target=label,repeat=seed,fold=k,
                                             model=model,feature=feature)
                                if model in {"M7","M8","M8-Fast"} and seed != 42:
                                    params,idx,score = {},None,None
                                else:
                                    params,idx,score = select(train,label,model,feature,split["inner"],
                                        split["inner_seed"],lambda record: log.write("inner_trials",group|record))
                                if params is None:
                                    mean,sd,event = None,None,{"status":"NO_VALID_INNER_CONFIG",
                                        "details":"See inner_trials","jitter":None,"fitted_kernel":"",
                                        "seconds":0,"params":"","seed":split["inner_seed"],
                                        "train_ids":";".join(train.index),"eval_ids":";".join(test.index),
                                        "n_train":len(train),"n_test":len(test)}
                                else:
                                    mean,sd,event = fit_event(train,test,label,model,feature,params,
                                                            split["inner_seed"])
                                bounds = event.pop("quantiles",None)
                                log.write("outer_fits",group|event|{"config_id":idx,"inner_mae":score})
                                fitted.append((model,feature,score,mean,sd,event,bounds))
                            eligible = [r for r in fitted if r[2] is not None and r[0] not in ABLATIONS]
                            if eligible and all(m in models for m in MAIN):
                                selection = min(eligible,key=lambda r:r[2])
                                fitted.append(("nested",selection[0]+"/"+selection[1],*selection[2:]))
                            actual = frame.loc[test.index,label]*(100 if label=="dilution_fraction" else 1)
                            for model,feature,_,mean,sd,event,bounds in fitted:
                                for i,(track,y) in enumerate(actual.items()):
                                    log.write("oof_predictions",dict(dataset=dataset,target=label,repeat=seed,fold=k,
                                        model=model,feature=feature,track_id=track,y=float(y),
                                        yhat=None if mean is None else float(mean[i]),
                                        sd=None if sd is None else float(sd[i]),iqr=iqr,
                                        n_train=len(train),n_test=len(test),status=event["status"]) |
                                        {f"q{q:02}": None if bounds is None else bounds[i,j]
                                         for j,q in enumerate((5,10,25,75,90,95))})
    finally:
        log.close()






