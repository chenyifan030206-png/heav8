"""Verify reproduction on paired observed-recipe OOF predictions."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

def main():
    p=argparse.ArgumentParser()
    p.add_argument("original",type=Path)
    p.add_argument("reproduction",type=Path)
    p.add_argument("report",type=Path)
    args=p.parse_args()
    identities=["dataset","target","repeat","fold","model","feature","track_id"]
    a,b=[pd.read_csv(path).query("repeat==42 and model in ['M6','M9']") for path in
         (args.original,args.reproduction)]
    pair=a.merge(b,on=identities,suffixes=("_original","_repro"),validate="one_to_one")
    dd={field:float((pair[f"{field}_original"]-pair[f"{field}_repro"]).abs().max()) for field in ("y","yhat","sd")}
    tolerance=1e-6
    complete=len(pair)==len(a)==len(b)==740
    status="PASS" if complete and all(np.isfinite(d) and d<=tolerance for d in dd.values()) else "FAIL"
    payload={"status":status,"seed":42,"models":["M6","M9"],"groups":"HEA25 and HEA16",
             "paired_predictions":len(pair),"expected_predictions":740,"absolute_tolerance":tolerance,
             "maximum_absolute_deltas":dd,
             "reproduction_execution":json.loads((args.reproduction.parent/"execution.json").read_text())}
    with args.report.open("x",encoding="utf-8") as f:
        json.dump(payload,f,indent=2)
        f.write("\n")
    print(json.dumps(payload,indent=2))

if __name__=="__main__":
    main()
