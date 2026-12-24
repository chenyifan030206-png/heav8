"""Compare produced scientific artifacts with the frozen evaluation inventory."""
import json
from pathlib import Path
import pandas as pd

from heav8.benchmark import MAIN,ABLATIONS,load_dataset,pairs
from heav8.report import table
from heav8.splits import TARGETS,SEEDS

def counts():
    outputs={}
    oof=table("oof_predictions")
    coverage=oof.groupby(["dataset","target","repeat","model","feature"]).track_id.nunique()
    expected={}
    for ds,targets in TARGETS.items():
        frame,_=load_dataset(ds)
        for target in targets:
            limit=int(frame[target].notna().sum())
            for model,feature in pairs(ds,MAIN+ABLATIONS):
                for seed in (42,) if model=="M8" else SEEDS:
                    key=(ds,target,seed,model,feature)
                    expected[key]=limit
    missing=[dict(zip(("dataset","target","repeat","model","feature"),row,strict=True)) |
             {"expected_tracks":n,"observed_tracks":int(coverage.get(row,0))}
             for row,n in expected.items() if coverage.get(row,0)!=n]
    outputs["benchmark"]={"complete_cases":len(expected)-len(missing),
                          "expected_cases":len(expected),"missing":missing}
    if "model" in oof:
        outputs["benchmark"]["failed_pred_rows"]=int(oof.yhat.isna().sum())
    curve=table("learning_curves").drop_duplicates(
        ["dataset","target","outer_fold","subset_seed","budget","model","feature"])
    by_ds=[]
    for ds in ("HEA25","HEA16"):
        spec=TARGETS[ds]
        budgets=6 if ds=="HEA25" else 5
        for model,features in [("M1",("F2",)),("M6",("F1","F2")),("M9",("F2",)),
                               ("M8-Fast",("F2",))]:
            d=curve.loc[(curve.dataset==ds)&(curve.model==model)]
            exp=len(spec)*5*10*budgets*len(features)
            by_ds.append({"dataset":ds,"model":model,"expected":exp,
                "observed":len(d),"ok":int((d.status=="OK").sum())})
    outputs["learning_curves"]=by_ds
    active=table("active_metrics").drop_duplicates(["dataset","fold","seed","model","policy","budget","target"])
    outputs["active"]=[{"dataset":ds,"expected":5*20*2*4*k*len(TARGETS[ds]),
                            "observed":int((active.dataset==ds).sum())}
                      for ds,k in [("HEA25",5),("HEA16",4),("IN71820",5)]]
    nul=table("diagnostic_predictions")
    outputs["null"]={"expected":20*4*25,
        "observed":int(nul.loc[nul.run=="run-null"].drop_duplicates(["target","repeat","track_id"]).shape[0])}
    profile=table("profile_predictions")
    outputs["functional"]={"expected":20*4*21,"observed":len(profile)}
    return outputs

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    values=counts()
    if args.out:
        with args.out.open("x",encoding="utf-8") as f:
            json.dump(values,f,indent=2)
            f.write("\n")
    summary=dict(values,benchmark={k:v for k,v in values["benchmark"].items() if k!="missing"})
    print(json.dumps(summary,indent=2))
