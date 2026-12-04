"""Secondary prediction with the archived F4a split protocol."""
import numpy as np
import pandas as pd
from sklearn.linear_model import BayesianRidge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from phase1e import sources
from phase1f4.real import splits
from heav8_phase1b.models import tab_model
from phase1g.analysis import model as baseline
from .evaluate import BASE, PROJECT, LOCAL, point_rows, metrics, write
from .model import MODELS, Trend


def main():
    sources.DATA=BASE.parent/"phase1e_worktree/phase1e/local"
    x,y,g=sources.ti_table()
    # Fixed hatch/layer stay explicit. No heat treatment is a real category;
    # its zero temperature/dwell sentinel remains in the raw features.
    bon=pd.read_csv(BASE/"phase1f/bon_in625_audit.csv")
    xb=bon[["power_W","speed_mm_min","block_hatch_mm","block_feed_g_min","block_z_increment_mm"]].to_numpy()
    yb=bon[["YS_MPa","UTS_MPa","ELF_pct"]].to_numpy()
    rows=[]
    jobs=[("LeeTi64",x,y,g,["UTS","EL"]),("Bon_IN625",xb,yb,bon.block_id.to_numpy(),["YS","UTS","EL"])]
    for name,x,y,g,targets in jobs:
        for seed,shot,tag,a,b in splits(g,name=="Bon_IN625"):
            if tag!="F3_matched":
                continue
            a,b=(np.array([list(g).index(k) for k in labels]) for labels in (a,b))
            for j,target in enumerate(targets):
                train,test=y[a,j],y[b,j]
                meta=dict(domain=name,seed=seed,shot=shot,target=target,train_groups=";".join(g[a]))
                for mode in MODELS:
                    out=Trend().fit(x[a],train,name,mode).posterior(x[b],observation=True)
                    rows.extend(point_rows(dict(meta,model=mode),g[b],test,posterior=out))
                for mode in ("Ridge","RSM","Bayesian_Ridge","TabPFN"):
                    if mode=="TabPFN":
                        if seed!=173:
                            continue
                        estimator=tab_model(PROJECT,seed,"fast").set_params(n_estimators=2)
                    elif mode=="Bayesian_Ridge":
                        estimator=make_pipeline(StandardScaler(),BayesianRidge())
                    else:
                        estimator=baseline(mode)
                    pred=estimator.fit(x[a],train).predict(x[b])
                    rows.extend(point_rows(dict(meta,model=mode),g[b],test,prediction=pred))
    write("historical_pressure_predictions.csv",rows,LOCAL)
    write("historical_pressure_metrics.csv",metrics(rows,["domain","target","seed","shot","model"]))


if __name__=="__main__":
    main()
