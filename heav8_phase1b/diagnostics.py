"""Descriptive process-level and fold-local applicability diagnostics."""
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from scipy.spatial.distance import cdist
from sklearn.preprocessing import StandardScaler

from .data import DEV
from .models import features
from .validate import rows


def diagnostics(local, output):
    links, levels, process = [], [], []
    for study in DEV:
        data=pd.read_csv(local/"dev"/(study+".csv")).sort_values("recipe_id").reset_index(drop=True)
        transforms=features(data,study)
        links.append({"study":study,"n_recipes":len(data),
                      "dilution_HV_spearman":spearmanr(data.dilution,data.HV).statistic})
        levels.extend({"study":study,"feed":level,"n_recipes":len(cell),"HV_median":cell.HV.median(),
                       "HV_min":cell.HV.min(),"HV_max":cell.HV.max()}
                      for level,cell in data.groupby("feed"))
        for run in rows(local/"runs/benchmark"):
            job=run["job"]
            if job["study"]!=study or job["seed"]!=42:
                continue
            train,test=job["tr"],job["te"]
            scaler=StandardScaler().fit(transforms[train])
            a,b=scaler.transform(transforms[train]),scaler.transform(transforms[test])
            delta=cdist(b,a).min(axis=1)
            outside=((b<a.min(axis=0)) | (b>a.max(axis=0))).any(axis=1)
            extract={r["recipe_id"]:r for r in run["oof"] if r["model"]=="SELECT"}
            for ident,d,o in zip(data.recipe_id.iloc[test],delta,outside):
                if ident in extract:
                    r=extract[ident]
                    process.append({"study":study,"recipe_id":ident,"fold":job["fold"],
                                    "outside_train_box":bool(o),"nearest_train_distance":float(d),
                                    "SELECT_signed_residual":r["predicted"]-r["observed"]})
    for name,source in (("descriptive_correlations",links),("feed_level_diagnostics",levels),
                        ("applicability_domain",process)):
        pd.DataFrame(source).to_csv(output/(name+".csv"),index=False)
