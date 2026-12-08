"""Run paper specification checks and independent-source baseline diagnostics."""
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, PolynomialFeatures
from sklearn.linear_model import Ridge
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, DotProduct, WhiteKernel
from .run import ROOT, RESULTS, CFG, metric, splits
from .models import ye_reproduction


# Eq. (7) posterior modes explicitly listed on p.431. Their use is
# restricted to the full-data reproduction because they depend on all labels.
PUBLISHED={
    "dilution": (.64,.74,.68,.21,.75,.48,.83),
    "h": (.69,.87,.66,.14,.49,.67,.99),
    "t": (.77,.71,.85,.15,.87,.72,.85),
}


def published_interpolation(x,y,levels,target,scale_mean):
    from scipy.linalg import cho_factor,cho_solve
    from sklearn.linear_model import LinearRegression
    from sklearn.preprocessing import MinMaxScaler
    z=MinMaxScaler().fit_transform(x)
    ccd=levels=="A.3"
    unit=max(np.ptp(y),1e-10)
    v=(y-y.min())/unit
    base=make_pipeline(PolynomialFeatures(2,include_bias=False),LinearRegression())
    base.fit(z[ccd],v[ccd])
    mean=base.predict(z)*(ccd.mean() if scale_mean else 1.)
    l1,l2,l3,amplitude,linear,offset,noise=PUBLISHED[target]
    cov=amplitude**2*RBF([l1,l2,l3])(z)+linear**2*(z@z.T)+offset**2
    r=cho_solve(cho_factor(cov+noise**2*np.eye(len(z))),v-mean)
    return y.min()+unit*(mean+cov@r)


def paper():
    rows=[]
    for domain,targets in (("ye_track",("dilution","h","t")),("ye_bulk",("density","YS","UTS","EL"))):
        d=pd.read_csv(ROOT/"data"/f"{domain}.csv")
        x=d[["P","v","M"]].to_numpy()
        levels=d.table.to_numpy()
        for target in targets:
            y=d[target].to_numpy()
            folds=list(splits(d,x))+[("all_data_interpolation",42,0,np.arange(len(y)),np.arange(len(y)))]
            labels=("PaperCCD","PaperGP_eq6","PaperGP_eq9") if domain=="ye_track" else ("PaperRidge",)
            for split,seed,fold,a,b in folds:
                current=labels
                if split=="all_data_interpolation" and domain=="ye_track":
                    current+=("PublishedModes_eq6","PublishedModes_eq9")
                for model in current:
                    if model.startswith("PublishedModes"):
                        p=published_interpolation(x,y,levels,target,model.endswith("eq6"))
                    else:
                        p=ye_reproduction(x[a],y[a],x[b],levels[a],model)
                    rows.extend(dict(domain=domain,target=target,split=split,seed=seed,fold=fold,
                       model=model,recipe=d.recipe.iloc[j],actual=y[j],prediction=pred,residual=y[j]-pred,
                       rho=(levels[a]=="A.3").mean() if model.endswith("eq6") else 1.) for j,pred in zip(b,p))
    points=pd.DataFrame(rows)
    keys=["domain","target","split","seed","model"]
    pd.DataFrame([dict(zip(keys,k),**metric(g)) for k,g in points.groupby(keys)]).to_csv(
        RESULTS/"paper_metrics.csv",index=False)
    points.to_csv(ROOT/"local/paper_points.csv",index=False)


def auxiliary():
    from phase1e import sources
    sources.DATA=ROOT.parents[1]/"phase1e_worktree/phase1e/local"
    x,y,ids=sources.aimen()
    s=pd.read_csv(ROOT.parent/"data/processed/SS316L45.csv")
    sx=s[["P_W","diameter_mm","D10_um","D90_um","carrier_L_min"]].to_numpy()
    sy=s[["W_mm","H_mm","A_add_mm2","catchment_percent"]].to_numpy()
    rows=[]
    for domain,x,y,g,levels,names in (
        ("AIMEN",x,y,ids,x[:,0],("YS","UTS","EL")),
        ("SS316L45",sx,sy,s.track_id.to_numpy(),sx[:,-1],("W","H","A_add","catchment")),
    ):
        for split,seed,folds in [
            *[("fivefold",seed,KFold(5,shuffle=True,random_state=seed).split(x)) for seed in CFG["seeds"]],
            ("level",42,LeaveOneGroupOut().split(x,groups=levels)),
        ]:
            for fold,(a,b) in enumerate(folds):
                for target,actual in zip(names,y.T):
                    models={"Ridge":Ridge(1),"RSM":make_pipeline(PolynomialFeatures(2,include_bias=False),Ridge(1)),
                            "TrendGP":GaussianProcessRegressor(RBF(2.)+DotProduct(1.)+WhiteKernel(.12),
                                                               normalize_y=True,optimizer=None)}
                    for label,m in models.items():
                        p=make_pipeline(StandardScaler(),m).fit(x[a],actual[a]).predict(x[b])
                        rows.extend(dict(domain=domain,target=target,split=split,seed=seed,fold=fold,model=label,
                                         recipe=g[j],actual=actual[j],prediction=pred,residual=actual[j]-pred)
                                    for j,pred in zip(b,p))
    df=pd.DataFrame(rows)
    df.to_csv(ROOT/"local/auxiliary_points.csv",index=False)
    keys=["domain","target","split","seed","model"]
    pd.DataFrame([dict(zip(keys,k),**metric(g)) for k,g in df.groupby(keys)]).to_csv(
        RESULTS/"auxiliary_metrics.csv",index=False)


if __name__=="__main__":
    paper()
    auxiliary()
