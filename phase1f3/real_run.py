import argparse
from pathlib import Path
from time import perf_counter
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler,PolynomialFeatures
from phase1f2.real import datasets
from heav8_phase1b.models import tab_model,verified_checkpoint
from .common import CFG,ROOT,write
from .features import contract
from .model import Rows,Model
from .hyperparameter_quadrature import Node,nodes

def run(parent,use_tab):
    rows=[];preds=[];features=[];basis_rows=[]
    from .prior_ensemble import Basis
    for name,frame,fields,targets,g,sha in datasets(parent):
        _,_,rec=contract(name,frame,fields);features.extend(rec)
        for target in targets:
            df=frame.dropna(subset=[*fields,g,target]);x,z,_=contract(name,df,fields)
            y=df[target].to_numpy(float);groups=df[g].to_numpy()
            batch=Rows(x,z,groups,np.full(len(y),2),y,np.full(len(y),"PRE_PROCESS"))
            for seed in CFG["real_seeds"]:
                order=np.random.default_rng(seed).permutation(np.unique(groups))
                hold=2 if name=="Bon_IN625" else 8
                test=batch.take(np.isin(groups,order[hold:]))
                for shot in (CFG["bon_shots"] if hold==2 else CFG["real_shots"]):
                    train=batch.take(np.isin(groups,order[:shot]))
                    a=train.raw;b=test.raw;scaler=StandardScaler().fit(a)
                    aa=scaler.transform(a);bb=scaler.transform(b)
                    models=("mean","ridge","RSM","fixed_GP","ML_GP","generic_integral","process_integral","unified",*(("TabPFN",) if use_tab else ()))
                    for label in models:
                        start=perf_counter();ps={}
                        try:
                            if label=="mean":pred=np.full(len(test.y),train.y.mean())
                            elif label in ("ridge","RSM"):
                                if label=="RSM":
                                    poly=PolynomialFeatures(2).fit(aa)
                                    tr,te=poly.transform(aa),poly.transform(bb)
                                else: tr,te=aa,bb
                                pred=Ridge(alpha=1).fit(tr,train.y).predict(te)
                            elif label=="TabPFN":
                                pred=tab_model(parent,seed,"fast").set_params(n_estimators=2).fit(a,train.y).predict(b)
                            else:
                                grid={"fixed_GP":(Node("P0",1.,1.,.15,1.5),),"ML_GP":nodes(("P0",)),
                                      "generic_integral":nodes(("P0",)),"process_integral":nodes(("P1",)),
                                      "unified":nodes(("P0","P1","P2","P3","P4"))}[label]
                                mod=Model().fit(train,"PRE_PROCESS",dict(nodes=grid,sharing="zero",ML=label=="ML_GP"))
                                p=mod.predict(test,"PRE_PROCESS");pred=p.mean()
                                counts=np.unique(test.recipe,return_counts=True)[1]
                                if np.all(counts==1):
                                    ps={k:p.scores(test.y)[k] for k in ("NLL","CRPS","width90","coverage90")}
                            u=np.unique(test.recipe)
                            truth=np.array([test.y[test.recipe==k].mean() for k in u])
                            yh=np.array([pred[test.recipe==k].mean() for k in u]);d=yh-truth
                            den=np.sum((truth-truth.mean())**2)
                            rows.append(dict(domain=name,target=target,shot=shot,seed=seed,model=label,status="OK",
                                             n_groups=len(order),n_test=len(u),mode="PRE_PROCESS",MAE=np.mean(abs(d)),
                                             RMSE=np.mean(d*d)**.5,R2=1-d@d/den if den else None,seconds=perf_counter()-start,
                                             source_sha256=sha,**ps))
                            preds.extend(dict(domain=name,target=target,shot=shot,seed=seed,model=label,
                                              recipe=k,actual=yy,prediction=z) for k,yy,z in zip(u,truth,yh))
                        except Exception as exc:
                            rows.append(dict(domain=name,target=target,shot=shot,seed=seed,model=label,status=type(exc).__name__+": "+str(exc)))
    write("real_data_metrics.csv",rows);write("physical_feature_contract.csv",features)
    (ROOT/"local").mkdir(exist_ok=True)
    from . import common
    common.OUT=ROOT/"local"
    write("real_predictions.csv",preds)
    print(len(rows),len(preds),sum(r["status"]!="OK" for r in rows),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--parent",required=True,type=Path);p.add_argument("--tabpfn",action="store_true")
    a=p.parse_args()
    if a.tabpfn:verified_checkpoint(a.parent,"fast")
    run(a.parent,a.tabpfn)
