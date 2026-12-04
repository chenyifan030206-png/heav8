"""Matched complete-case outer validation, training-only cross fitting."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import pearsonr,spearmanr
from sklearn.base import clone
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern,WhiteKernel
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures,StandardScaler
from heav8_phase1b.models import tab_model,verified_checkpoint
from .data import load,X,Y,CONFIG,ROOT,write

def model(name):
    if name=="Ridge":return make_pipeline(StandardScaler(),Ridge(alpha=1))
    if name=="RSM":return make_pipeline(StandardScaler(),PolynomialFeatures(2,include_bias=False),StandardScaler(),Ridge(alpha=1))
    return make_pipeline(StandardScaler(),GaussianProcessRegressor(Matern(1.5,nu=1.5)+WhiteKernel(.08),optimizer=None,normalize_y=True))

def predict(name,x,y,t,parent,seed):
    m=tab_model(parent,seed,"fast").set_params(n_estimators=2) if name=="TabPFN" else model(name)
    return m.fit(x,y).predict(t)

def crossfit(name,x,y,q,seed):
    n=len(y);yp=np.empty(n);qp=np.empty(n)
    for tr,va in KFold(3,shuffle=True,random_state=seed).split(x):
        yp[va]=model(name).fit(x[tr],y[tr]).predict(x[va])
        qp[va]=model(name).fit(x[tr],q[tr]).predict(x[va])
    return yp,qp

def fold(name,x,y,q,tr,te,parent,seed):
    a,b=x[tr],x[te]; yy=y[tr];qq=q[tr]
    direct=predict(name,a,yy,b,parent,seed)
    b1=predict(name,np.c_[a,qq],yy,np.c_[b,q[te]],parent,seed)
    qa=predict(name,a,qq,b,parent,seed)
    out={"B0_PRE_PROCESS":direct,"B1_POST_BUILD":b1}
    if name=="TabPFN":return out,qa
    yp,qp=crossfit(name,a,yy,qq,seed)
    out["B2_PRE_PROCESS"]=model(name).fit(np.c_[a,qp],yy).predict(np.c_[b,qa])
    adjust=make_pipeline(StandardScaler(),Ridge(alpha=1,fit_intercept=False)).fit((qq-qp)[:,None],yy-yp)
    increment=adjust.predict((q[te]-qa)[:,None])
    out["B3_POST_BUILD"]=direct+increment
    if name=="GP":
        from phase1f4.contracts import Query, Context
        from phase1f4.models import Model
        def as_query(v,ii):return Query(v,ii,np.full(len(ii),2))
        p=Model().fit(Context(as_query(a,tr),yy),"PRE_PROCESS",{}).predict_observation(as_query(b,te)).mean()
        out["B4_PRE_PROCESS"]=p
        out["B4_POST_BUILD_half_residual"]=p+.5*increment
    return out,qa

def summary(y,p):
    d=p-y
    return dict(MAE=np.mean(abs(d)),RMSE=np.sqrt(np.mean(d*d)),R2=1-np.sum(d*d)/np.sum((y-y.mean())**2) if y.std()>0 else None)
def corr(a,b):
    if len(a)<3 or np.std(a)==0 or np.std(b)==0:return dict(Pearson=None,Spearman=None)
    return dict(Pearson=pearsonr(a,b).statistic,Spearman=spearmanr(a,b).statistic)
def grouped(d,fields,targets):
    f=d.dropna(subset=["group",*fields,*targets])
    return f.groupby("group",as_index=False)[[*fields,*targets]].mean()

def run(parent,tab):
    frames,_,_=load()
    ms=[];assoc=[];preds=[];curves=[];direct_rows=[];curve_preds=[]
    if tab:verified_checkpoint(parent,"fast")
    for domain,d in frames.items():
        fields=X[domain]
        aux=[v for v in ("HV","width","height","porosity_ct","porosity_arch") if v in d]
        for target in Y:
            raw=grouped(d,fields,[target])
            for seed in CONFIG["seeds"]:
                order=np.random.default_rng(seed).permutation(len(raw))
                held=min(max(3,len(order)//5),len(order)-4)
                if held<1:continue
                test=order[-held:]; avail=order[:-held]
                x=raw[fields].to_numpy();y=raw[target].to_numpy()
                for shot in sorted(set([*CONFIG["shots"],len(avail)])):
                    if shot>len(avail):continue
                    tr=avail[:shot]
                    a=x[tr];b=x[test]
                    scale=StandardScaler().fit(a); z=scale.transform(a);q=scale.transform(b)
                    reference=np.argmin(np.sum(z*z,axis=1))
                    dist=np.linalg.norm(z-z[reference],axis=1)
                    weights=np.exp(-.5*dist**2)
                    for name,p in (( "global_Ridge",Ridge(alpha=1).fit(z,y[tr]).predict(q)),
                                  ("local_reference_Ridge", Ridge(alpha=1).fit(z-z[reference],y[tr]-y[tr][reference],
                                                                                sample_weight=weights).predict(q-z[reference])+y[tr][reference])):
                        direct_rows.append(dict(domain=domain,target=target,seed=seed,shot=shot,model=name,
                                             reference=raw.group.iloc[tr[reference]],n_test=len(test),
                                             median_reference_distance=np.median(np.linalg.norm(q-z[reference],axis=1)),
                                             **summary(y[test],p)))
            for feature in aux:
                f=grouped(d,fields,[target,feature])
                if len(f)<CONFIG["small_n_min_for_conditional"]:continue
                x=f[fields].to_numpy(); y=f[target].to_numpy();q=f[feature].to_numpy()
                for seed in CONFIG["seeds"]:
                    for method in ["Ridge","RSM","GP"]+(["TabPFN"] if tab and seed==42 else []):
                        pp={};pa=np.empty(len(y))
                        for fl,(tr,te) in enumerate(KFold(5,shuffle=True,random_state=seed).split(x)):
                            result,aq=fold(method,x,y,q,tr,te,parent,seed)
                            pa[te]=aq
                            for b,p in result.items():
                                pp.setdefault(b,np.empty(len(y)))[te]=p
                                preds.extend(dict(domain=domain,target=target,aux=feature,model=method,scenario=b,seed=seed,
                                                  fold=fl,recipe=f.group.iloc[k],observed=y[k],prediction=v,
                                                  train_groups=";".join(f.group.iloc[tr])) for k,v in zip(te,p))
                        baseline=summary(y,pp["B0_PRE_PROCESS"])["MAE"]
                        for b,p in pp.items():
                            score=summary(y,p)
                            ms.append(dict(domain=domain,target=target,aux=feature,method=method,seed=seed,scenario=b,
                                           n_groups=len(f),delta_vs_B0=score["MAE"]-baseline,**score))
                        for dep,a,b in (("process_to_aux",pa,q),("process_to_tensile",pp["B0_PRE_PROCESS"],y),
                                        ("aux_vs_tensile_raw",q,y),("conditional_OOF_residual",q-pa,y-pp["B0_PRE_PROCESS"])):
                            assoc.append(dict(domain=domain,target=target,aux=feature,method=method,seed=seed,
                                              n_groups=len(f),diagnostic=dep,permutation="not run; blocks not exchangeable after audit",**corr(a,b)))
                    order=np.random.default_rng(seed).permutation(len(f));held=min(max(3,len(f)//5),len(f)-4)
                    test=order[-held:];avail=order[:-held]
                    for shot in sorted(set([*CONFIG["shots"],len(avail)])):
                        if shot>len(avail):continue
                        tr=avail[:shot]
                        prediction,_=fold("Ridge",x,y,q,tr,test,parent,seed)
                        for scenario,p in prediction.items():
                            curves.append(dict(domain=domain,target=target,aux=feature,seed=seed,shot=shot,aux_train_groups=shot,
                                            aux_test_groups=held if "POST_BUILD" in scenario else 0,
                                            scenario=scenario,n_test=held,test_groups=";".join(f.group.iloc[test]),**summary(y[test],p)))
                            curve_preds.extend(dict(domain=domain,target=target,aux=feature,seed=seed,shot=shot,
                                                    scenario=scenario,recipe=f.group.iloc[k],observed=y[k],prediction=v)
                                               for k,v in zip(test,p))
        print(domain,len(ms),len(curves),flush=True)
    for n,r in (("conditional_association_metrics.csv",assoc),("real_auxiliary_information_metrics.csv",ms),
                ("sample_efficiency_curves.csv",curves),("reference_local_diagnostic.csv",direct_rows)):
        write(n,r)
    pd.DataFrame(preds).to_csv(ROOT/"local/outer_predictions.csv",index=False)
    pd.DataFrame(curve_preds).to_csv(ROOT/"local/curve_predictions.csv",index=False)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--parent",required=True,type=Path);a.add_argument("--no-tabpfn",action="store_true");args=a.parse_args()
    run(args.parent,not args.no_tabpfn)
