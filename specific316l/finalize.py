"""Publish compact reproducibility records and paired DEV summaries."""
import gzip
from pathlib import Path
import shutil
import pandas as pd
from .extract import ROOT
from .run import RESULTS

LOCAL=ROOT/"local"


def main():
    if not (RESULTS/"main_metrics.csv").exists():
        raise FileNotFoundError("Finish the main evaluation before finalizing")
    for name in ("main_metrics","holdout_level_metrics"):
        path=RESULTS/(name+".csv")
        df=pd.read_csv(path)
        df[~df.model.str.startswith("Paper")].to_csv(path,index=False)
    df=pd.read_csv(RESULTS/"main_metrics.csv")
    tab=pd.read_csv(RESULTS/"tab_metrics.csv")
    paper=pd.read_csv(RESULTS/"paper_metrics.csv")
    data=pd.concat([df,tab,paper],ignore_index=True)
    cols=["R2","MAE","RMSE","AE90","max_AE"]
    groups=data.groupby(["domain","target","split","model"])
    s=groups[cols].median().join(groups.seed.count().rename("seed_count"))
    s.join(groups.R2.min().rename("min_R2")).join(groups.R2.max().rename("max_R2")).reset_index().to_csv(
        RESULTS/"performance_summary.csv",index=False)
    base=df[df.model=="RSM_fixed_raw"][["domain","target","split","seed","MAE"]]
    paired=df.merge(base,on=["domain","target","split","seed"],suffixes=("","_RSM_raw"))
    paired["delta_MAE"]=paired.MAE-paired.MAE_RSM_raw
    matched=paired.groupby(["domain","target","split","model"]).delta_MAE.agg(["median","min","max","size"])
    matched.reset_index().to_csv(RESULTS/"paired_mae_ablation.csv",index=False)
    pp=LOCAL/"main_points.csv"
    points=pd.read_csv(pp)
    exploratory=points.model.str.startswith("Paper")
    if exploratory.any():
        points[exploratory].to_csv(LOCAL/"preliminary_matern_paper_proxy.csv",index=False)
        points[~exploratory].to_csv(pp,index=False)
    bulk=pd.read_csv(ROOT/"data/ye_bulk.csv")[["recipe","density"]]
    # Evaluation-only stratification; these labels never enter query predictors.
    strata=points[points.domain=="ye_bulk"].merge(bulk,on="recipe",validate="many_to_one")
    strata["stratum"]=strata.density.ge(99).map({True:"density_ge_99",False:"density_lt_99"})
    strata["absolute_error"]=abs(strata.residual)
    by=["target","split","seed","model","stratum"]
    strata.groupby(by).agg(n=("recipe","size"),MAE=("absolute_error","mean"),
                           tail=("absolute_error","max")).reset_index().to_csv(
                               RESULTS/"evaluation_only_density_strata.csv",index=False)
    for stem in ("main_points","main_tuning","curves_points","curves_tuning","tab_points","auxiliary_points","paper_points"):
        with (LOCAL/(stem+".csv")).open("rb") as source,(RESULTS/(stem+".csv.gz")).open("wb") as file:
            with gzip.GzipFile(fileobj=file,mode="wb",filename="",mtime=0) as archive:
                shutil.copyfileobj(source,archive)


if __name__=="__main__":
    main()
