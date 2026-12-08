"""Extract publication tables and evaluate by independent substrate block."""
from pathlib import Path
import hashlib
import pandas as pd
import numpy as np
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from specific316l.run import metric

ROOT=Path(__file__).resolve().parent
SHA="b2584c392a773abfa6a362654dd8d6afa438e3236ecd3a9b4a589a6e85afb5b9"


def extract():
    assert hashlib.sha256((ROOT/"local/pilagatti.pdf").read_bytes()).hexdigest()==SHA
    table3=pd.read_html(ROOT/"local/table3.html")[0]
    table3.to_csv(ROOT/"data/pilagatti_table3.csv",index=False)
    t=pd.read_html(ROOT/"local/table4.html")[0]
    t.columns=["standard","run","position","block","energy","kappa","overlap_pct","dz_mm","height_pct",
               "density","porosity_pct","HV05","substrate_start_C","ambient_C","humidity_g_m3"]
    assert sorted(t.standard)==list(range(1,49)) and t.run.nunique()==48
    factors=["energy","kappa","overlap_pct","dz_mm"]
    t["recipe"]=t[factors].astype(str).agg("|".join,axis=1)
    assert t.groupby("recipe").size().eq(3).all() and t.recipe.nunique()==16
    assert t.groupby("recipe").block.nunique().eq(1).all() and t.groupby("block").size().eq(12).all()
    t["replicate_within_recipe"]=t.groupby("recipe").cumcount()+1
    t["nominal_speed_mm_s"]=650/(t.energy*(1-t.overlap_pct/100)*2)
    t["calculated_feed_g_min"]=60*.007896*t.kappa*t.nominal_speed_mm_s*t.dz_mm*2*(1-t.overlap_pct/100)
    t["actual_energy_paper_definition"]=t.energy*(1-t.overlap_pct/100)
    t["top_height_mm"]=12
    t["bottom_height_mm"]=2
    t["top_HV05"]=np.nan
    t["bottom_HV05"]=np.nan
    t["source_table"]=4
    t["pdf_sha256"]=SHA
    t.to_csv(ROOT/"data/pilagatti_table4.csv",index=False)


def validate_blocks():
    t=pd.read_csv(ROOT/"data/pilagatti_table4.csv")
    d=t.groupby(["block","recipe"],as_index=False).mean(numeric_only=True)
    x=d[["energy","kappa","overlap_pct","dz_mm"]].to_numpy()
    points=[]
    for a,b in LeaveOneGroupOut().split(x,groups=d.block):
        assert not set(d.recipe.iloc[a])&set(d.recipe.iloc[b])
        for target in ("height_pct","density","porosity_pct","HV05"):
            y=d[target].to_numpy()
            m=make_pipeline(StandardScaler(),Ridge(alpha=1)).fit(x[a],y[a])
            for model,pred in (("Ridge",m.predict(x[b])),("Mean",np.repeat(y[a].mean(),len(b)))):
                points.extend(dict(model=model,target=target,block=d.block.iloc[j],recipe=d.recipe.iloc[j],
                                   actual=y[j],prediction=p,residual=y[j]-p) for j,p in zip(b,pred))
    p=pd.DataFrame(points)
    p.to_csv(ROOT/"results/pilagatti_block_points.csv",index=False)
    rows=[dict(model=k[0],target=k[1],**metric(g)) for k,g in p.groupby(["model","target"])]
    pd.DataFrame(rows).to_csv(ROOT/"results/pilagatti_block_metrics.csv",index=False)
    t.groupby(["block","recipe"])[["height_pct","density","porosity_pct","HV05"]].agg(["mean","std"]).to_csv(
        ROOT/"results/pilagatti_repeatability.csv")


if __name__=="__main__":
    import sys
    if "--extract" in sys.argv:
        extract()
    validate_blocks()
