"""Separate measured post-process context and legal cross-fitted preprocess context."""
import numpy as np
import pandas as pd
from scipy.stats import pearsonr
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from specific316l.run import splits, metric
from .run import DATA, OUT


def predict(a,y,b):
    return make_pipeline(StandardScaler(),Ridge(alpha=1)).fit(a,y).predict(b)


def main():
    d=pd.read_csv(DATA/"ye_bulk.csv")
    x=d[["P","v","M","h","t"]].to_numpy()
    z=np.log(x)
    aux=d[["density","YS"]].to_numpy()
    y=d.UTS.to_numpy()
    led=d.P/d.v
    corr=[]
    for label,ok in (("full",np.ones(len(d),bool)),("density_ge_99",d.density.to_numpy()>=99)):
        for response in ("YS","UTS","EL"):
            corr.append(dict(sample=label,n=ok.sum(),target=response,pearson=pearsonr(led[ok],d[response][ok]).statistic))
    pd.DataFrame(corr).to_csv(OUT/"tensile_led.csv",index=False)

    rows=[]
    for regime,seed,fold,a,b in splits(d,x):
        hold=predict(z[a],aux[a],z[b])
        learned=np.empty_like(aux[a])
        for ia,ib in KFold(3,shuffle=True,random_state=seed).split(a):
            learned[ib]=predict(z[a[ia]],aux[a[ia]],z[a[ib]])
        models=[("PRE_PROCESS","process",predict(z[a],y[a],z[b]))]
        for label,i in (("density",[0]),("YS",[1]),("both",[0,1])):
            models.append(("POST_PROCESS",label,predict(np.c_[z[a],aux[a][:,i]],y[a],np.c_[z[b],aux[b][:,i]])))
            models.append(("PRE_PROCESS_CROSSFIT",label,predict(np.c_[z[a],learned[:,i]],y[a],np.c_[z[b],hold[:,i]])))
        for stage,model,values in models:
            for j,p in zip(b,values):
                rows.append(dict(split=regime,seed=seed,fold=fold,stage=stage,model=model,
                                 recipe=d.recipe.iloc[j],actual=y[j],prediction=p,residual=y[j]-p,
                                 density_stratum="ge99" if aux[j,0]>=99 else "lt99"))
    df=pd.DataFrame(rows)
    df.to_csv(OUT/"tensile_points.csv",index=False)
    overall=df.assign(density_stratum="all")
    together=pd.concat([overall,df],ignore_index=True)
    keys=["split","seed","stage","model","density_stratum"]
    pd.DataFrame([dict(zip(keys,k),**metric(g)) for k,g in together.groupby(keys)]).to_csv(
        OUT/"tensile_metrics.csv",index=False)


if __name__=="__main__":
    main()
