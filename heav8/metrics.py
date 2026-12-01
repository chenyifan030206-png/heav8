"""Pooled OOF, paired statistics, interval evaluation and applicability domain."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import ConvexHull,QhullError
from scipy.spatial.distance import cdist
from scipy.stats import beta,norm,spearmanr
from sklearn.preprocessing import StandardScaler

from .benchmark import load_dataset
from .features import transform
from .protocol import PROTOCOL

KEY = ["dataset","target","repeat","model","feature"]
UNITS = {"W_mm":"mm","H_mm":"mm","dilution_fraction":"pp","HV":"reported HV",
         "aspect_ratio":"ratio","A_add_mm2":"mm²","catchment_percent":"%"}

def metrics(group):
    y,p = group.y.to_numpy(),group.yhat.to_numpy()
    expected = len(group)
    ok = np.isfinite(p).all() and np.isfinite(y).all()
    if not ok:
        return {"n":expected,"status":"INCOMPLETE_OR_FAILED"}
    error = p-y
    ae = np.abs(error)
    sst = np.square(y-y.mean()).sum()
    valid_iqr = group.iqr>0
    rho = spearmanr(y,p).statistic if np.ptp(y)>0 and np.ptp(p)>0 else None
    upper = group.target.iloc[0] in {"dilution_fraction","catchment_percent"}
    return {"n":expected,"status":"OK","mae":ae.mean(),"rmse":np.sqrt((error**2).mean()),
            "r2":1-(error**2).sum()/sst if sst>0 else None,"spearman":rho,
            "medae":np.median(ae),"bias":error.mean(),
            "iqr_nmae":(ae[valid_iqr]/group.iqr[valid_iqr]).mean(),
            "nonphysical_count":int(((p<0)|((p>100)&upper)).sum()),
            "worst_track":group.track_id.iloc[ae.argmax()],"worst_abs_error":ae.max()}

def interval_table(group):
    y,p,sd = (group[name].to_numpy() for name in ("y","yhat","sd"))
    gaussian = np.isfinite(sd).all() and (sd>0).all()
    for pc in (50,80,90):
        tail=(100-pc)//2
        if gaussian:
            step=norm.ppf(1-tail/100)*sd
            low,high=p-step,p+step
        elif f"q{tail:02}" in group and group[f"q{tail:02}"].notna().all():
            low,high=group[f"q{tail:02}"],group[f"q{100-tail:02}"]
        else:
            continue
        n,count=len(y),int(((y>=low)&(y<=high)).sum())
        winkler=high-low+100/tail*(np.maximum(low-y,0)+np.maximum(y-high,0))
        nlpd=(.5*np.log(2*np.pi*sd**2)+.5*((y-p)/sd)**2).mean() if gaussian else None
        def pinball(q,z):
            return np.maximum(q*(y-z),(q-1)*(y-z)).mean()
        yield {"nominal":pc/100,"n":n,"covered":count,"coverage":count/n,
               "cp95_lo":beta.ppf(.025,count,n-count+1) if count else 0,
               "cp95_hi":beta.ppf(.975,count+1,n-count) if count<n else 1,
               "mean_width":(high-low).mean(),"winkler":winkler.mean(),"nlpd":nlpd,
               "lower_pinball":pinball(tail/100,low),"upper_pinball":pinball(1-tail/100,high)}

def paired(group,baseline,groups):
    pair=group.merge(baseline,on="track_id",suffixes=("_candidate","_baseline"),
                     validate="one_to_one")
    if len(pair)!=len(baseline) or not np.allclose(pair.y_candidate,pair.y_baseline):
        return None
    a=np.abs(pair.yhat_candidate-pair.y_candidate)
    b=np.abs(pair.yhat_baseline-pair.y_baseline)
    if np.ptp(pair.y_candidate)==0 or b.mean()==0:
        return None
    values=pd.DataFrame({"candidate":a,"baseline":b,"n":1,
                         "group":pair.track_id.map(groups)}).groupby("group").sum().to_numpy()
    rng=np.random.default_rng(PROTOCOL["bootstrap_seed"])
    sampled=values[rng.integers(len(values),size=(PROTOCOL["bootstrap_draws"],len(values)))].sum(axis=1)
    d=(sampled[:,1]-sampled[:,0])/sampled[:,2]
    lo,hi=np.quantile(d,[.025,.975])
    return {"improvement":1-a.mean()/b.mean(),"mae_delta":b.mean()-a.mean(),
            "mae_delta_lo":lo,"mae_delta_hi":hi,"groups":len(values)}

def domain(frame,split,feature):
    t=transform(frame.loc[split["train"]],feature)
    q=transform(frame.loc[split["test"]],feature)
    s=StandardScaler().fit(t)
    x,z=s.transform(t),s.transform(q)
    distances=cdist(x,x)
    np.fill_diagonal(distances,np.inf)
    threshold=float(distances.min(axis=1).max())
    nearest=cdist(z,x).min(axis=1)
    try:
        h=ConvexHull(x)
        inside=np.all(z@h.equations[:,:-1].T+h.equations[:,-1]<=1e-10,axis=1)
    except (QhullError,ValueError):
        inside=[None]*len(z)
    return zip(nearest,inside,[threshold]*len(nearest),strict=True)

