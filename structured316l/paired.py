"""Matched loss deltas and conditional interval coverage."""
import numpy as np
import pandas as pd
from .run import OUT


def main():
    p=pd.read_csv(OUT/"predictions.csv.gz")
    keys=["domain","target","split","seed","fold","shot","role","recipe"]
    p["AE"]=p.residual.abs()
    p["covered"]=np.where(p.observation_sd.notna(),
                           p.AE<=1.64485362695147*p.observation_sd,np.nan)
    p["width"]=2*1.64485362695147*p.observation_sd
    base=p[p.model=="GP_matched_zero"][keys+["AE"]]
    joined=p[p.model=="structured_GP"].merge(base,on=keys,validate="one_to_one",suffixes=("","_zero"))
    joined["added_GP_delta_AE"]=joined.AE-joined.AE_zero
    cols=["domain","target","split","seed","shot","role"]
    joined.groupby(cols).agg(n=("recipe","size"),delta_MAE=("added_GP_delta_AE","mean"),
                              worse_fraction=("added_GP_delta_AE",lambda x:(x>0).mean())).reset_index().to_csv(
                                  OUT/"matched_gp_ablation.csv",index=False)
    p[p.observation_sd.notna()].groupby(cols+["model"])[["covered","width"]].mean().reset_index().to_csv(
        OUT/"conditional_interval_audit.csv",index=False)


if __name__=="__main__":
    main()
