"""Audit the persisted training and acquisition provenance against frozen splits."""
from collections import Counter
import json
from pathlib import Path
import numpy as np

from heav8.benchmark import load_dataset
from heav8.report import table
from heav8.splits import TARGETS, partition

def audit():
    frames={d:load_dataset(d) for d in [*TARGETS,"HEA25-calibrated"]}
    group_maps={d:frame.split_group_id.to_dict() for d,(frame,_) in frames.items()}
    learning_partitions={}
    failures=[]
    tally=Counter()
    for name in ("outer_fits","inner_trials"):
        logs=table(name).fillna("")
        for row in logs.itertuples(index=False):
            train=set(str(row.train_ids).split(";"))
            valid=set(str(row.eval_ids).split(";"))
            tally[name]+=1
            if train&valid:
                failures.append((row.run,name,"ID overlap",sorted(train&valid)))
            data, spec=frames[row.dataset]
            mapping=group_maps[row.dataset]
            a={mapping[track] for track in train}
            b={mapping[track] for track in valid}
            if a&b:
                failures.append((row.run,name,"Group overlap",sorted(a&b)))
            if row.run.startswith("run-stress"):
                lvl=float(row.fold)
                held=data.loc[np.isclose(data[row.repeat].to_numpy(),lvl)]
                pool=set(data.loc[~data.split_group_id.isin(held.split_group_id)].index)
                valid_group=set(held.index)
                if name=="inner_trials" and (train|valid)!=pool:
                    failures.append((row.run,name,"Level-out inner pool mismatch",row.fold))
                tally["stress_purge_records"]+=1
            elif row.repeat!="" and row.fold!="":
                repeat=42 if row.run=="run-null" else int(row.repeat)
                s=spec[row.target][str(repeat)][int(row.fold)]
                if name=="inner_trials":
                    s=s["inner"][int(row.inner_fold)]
                if train!=set(s["train"]) or valid!=set(s["test"]):
                    failures.append((row.run,name,"Frozen partition mismatch",row.fold))
                tally["frozen_benchmark_partitions"]+=1
            elif getattr(row,"outer_fold","")!="" and "locked-" in row.run:
                fold=spec[row.target]["42"][int(row.outer_fold)]
                if name=="inner_trials":
                    if (train|valid)&set(fold["test"]) or not (train|valid)<=set(fold["train"]):
                        failures.append((row.run,name,"Learning inner test leakage",row.outer_fold))
                    key=(row.dataset,fold["inner_seed"],frozenset(train|valid))
                    if key not in learning_partitions:
                        learning_partitions[key]=partition(data.loc[sorted(train|valid)],3,fold["inner_seed"])
                    p=learning_partitions[key][int(row.inner_fold)]
                    if train!=set(p["train"]) or valid!=set(p["test"]):
                        failures.append((row.run,name,"Learning frozen seed mismatch",row.outer_fold))
                elif not train<=set(fold["train"]) or valid!=set(fold["test"]):
                    failures.append((row.run,name,"Learning outer partition mismatch",row.outer_fold))
                tally["locked_learning_fold_records"]+=1
    replay=table("active_trace")
    pools={(d,i):set(s["train"]) for d in ("HEA25","HEA16","IN71820") for i,s in
           enumerate(next(iter(frames[d][1].values()))["42"])}
    for row in replay.itertuples(index=False):
        pool=pools[row.dataset,row.fold]
        seen=set(row.revealed.split(";"))
        scores=set(json.loads(row.candidate_scores))
        if not (scores==pool-seen and row.queried in scores and len(seen)==row.budget):
            failures.append((row.run,"active_trace","Invalid reveal or candidate set",row.fold,row.budget))
        tally["active_trace"]+=1
    return {"status":"PASS" if not failures else "FAIL","checks":dict(tally),"failures":failures}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    out=audit()
    with args.out.open("x",encoding="utf-8") as fp:
        json.dump(out,fp,indent=2)
        fp.write("\n")
    print(out["status"],out["checks"],"failures",len(out["failures"]))


