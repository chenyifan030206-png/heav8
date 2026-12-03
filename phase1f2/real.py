"""Same-split PRE_PROCESS retrospective checks with no invented cross-scale pairs."""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from scipy.linalg import cho_factor,cho_solve
from sklearn.gaussian_process.kernels import Matern
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PolynomialFeatures,StandardScaler
from phase1e import sources
from heav8_phase1b.models import tab_model, verified_checkpoint
from heav8_phase1b.data import digest
from .common import ROOT,write

LOCKED={"HEA25":("HV","dilution","width","height"),"HEA16":("HV","dilution","aspect"),
        "D02":("HV","dilution","aspect"),"D04":("HV","dilution","aspect","porosity"),
        "IN71820":("W_mm","H_mm","A_add_mm2"),"SS316L45":("W_mm","H_mm","A_add_mm2","catchment_percent")}


def datasets(parent):
    ib=parent/"phase1b_literature/_local/selective_worktree/phase1b/local/dev"
    for name,targets in LOCKED.items():
        if name in ("IN71820","SS316L45"):
            p=ROOT.parent/"data/processed"/f"{name}.csv"
            fields=["P_W","v_mm_s"]+(["feed_g_s"] if name=="IN71820" else ["diameter_mm","carrier_L_min","D10_um","D90_um"])
        else:
            p=ib/f"{name}.csv"; fields=["power","speed","feed"]
        yield name,pd.read_csv(p),fields,targets,"split_group_id",digest(p)
    sources.DATA=parent/"phase1b_literature/_local/phase1e_worktree/phase1e/local"
    for name,(x,y,g) in (("AIMEN",sources.aimen()),("Ti64",sources.ti_table())):
        fields=["P","speed","spot","feed","S1","S2","S3"] if name=="AIMEN" else ["P","speed","hatch","layer","heat_C","heat_h"]
        targets=["YS","UTS","EL"] if name=="AIMEN" else ["UTS","EL"]
        frame=pd.DataFrame(np.column_stack([x,y]),columns=[*fields,*targets]).assign(group=g)
        yield name,frame,fields,targets,"group",digest(sources.DATA/("Testing.zip" if name=="AIMEN" else "Ti_oa.xml"))
    p=ROOT.parent/"phase1f/bon_in625_audit.csv"
    yield "Bon_IN625",pd.read_csv(p),["power_W","speed_mm_min","block_feed_g_min","block_hatch_mm","block_z_increment_mm"],["YS_MPa","UTS_MPa","ELF_pct"],"block_id",digest(p)


def matched(raw,kind,name):
    p,v=raw[:,:2].T
    x=raw.copy()
    if kind=="process":
        x[:,0]=np.log(p/v)
        if name not in ("SS316L45","Ti64"):
            i=3 if name=="AIMEN" else 2
            x[:,i]=np.log(raw[:,i]/v)
        if name in ("AIMEN","SS316L45"):
            i=2
            x[:,i]=np.log(raw[:,i]/v)
        if name=="Ti64":
            x[:,0]=np.log(p/(v*raw[:,2]*raw[:,3]))
    return x


def basis_pred(a,b,y,kernel=False):
    center,sd=y.mean(),max(y.std(),1e-8)
    if kernel:
        k=Matern(length_scale=1.5,nu=1.5)
        gram,cross=k(a),k(b,a)
    else:
        phi=PolynomialFeatures(2)
        aa=phi.fit_transform(a)[:,:16]
        bb=phi.transform(b)[:,:16]
        gram,cross=aa@aa.T/aa.shape[1],bb@aa.T/aa.shape[1]
    return cross@cho_solve(cho_factor(gram+.1*np.eye(len(a)),lower=True),(y-center)/sd)*sd+center


def run(parent,tab):
    results=[]; preds=[]
    for name,frame,features,targets,g,sha in datasets(parent):
        for target in targets:
            df=frame.dropna(subset=[*features,target,g])
            raw=df[features].to_numpy(float); y=df[target].to_numpy(float); groups=df[g].to_numpy()
            for seed in (173,1129,5939):
                order=np.random.default_rng(seed).permutation(np.unique(groups))
                counts=(2,) if name=="Bon_IN625" else (4,8)
                hold=2 if name=="Bon_IN625" else 8
                for n in counts:
                    if len(order)<=hold: continue
                    a=np.isin(groups,order[:n]); b=np.isin(groups,order[hold:])
                    raw_std=StandardScaler().fit(raw[a])
                    x=raw_std.transform(raw)
                    for model in ("independent_GP","Ridge","RSM","generic_basis","process_basis",*(("TabPFN",) if tab else ())):
                        t=perf_counter()
                        try:
                            if model=="TabPFN":
                                mdl=tab_model(parent,seed,"fast").set_params(n_estimators=2)
                                pred=mdl.fit(raw[a],y[a]).predict(raw[b])
                            elif model in ("Ridge","RSM"):
                                z=PolynomialFeatures(2).fit_transform(x) if model=="RSM" else x
                                pred=Ridge(alpha=1).fit(z[a],y[a]).predict(z[b])
                            else:
                                z=matched(raw,"process" if model=="process_basis" else "raw",name)
                                z=StandardScaler().fit(z[a]).transform(z)
                                pred=basis_pred(z[a],z[b],y[a],model=="independent_GP")
                        except (RuntimeError,ValueError,ArithmeticError) as error:
                            if model!="TabPFN": raise
                            results.append(dict(domain=name,target=target,seed=seed,shot=n,model=model,status=str(error)))
                            continue
                        test_groups=np.unique(groups[b])
                        means=np.array([pred[groups[b]==k].mean() for k in test_groups])
                        truth=np.array([y[b][groups[b]==k].mean() for k in test_groups])
                        err=means-truth; den=np.sum((truth-truth.mean())**2)
                        results.append(dict(domain=name,target=target,seed=seed,shot=n,model=model,status="OK",
                                            prediction_mode="PRE_PROCESS",groups=len(order),test_groups=len(test_groups),
                                            MAE=np.mean(abs(err)),RMSE=np.mean(err**2)**.5,R2=1-np.sum(err**2)/den if den else None,
                                            seconds=perf_counter()-t,source_sha256=sha))
                        preds.extend(dict(domain=name,target=target,seed=seed,shot=n,model=model,group=k,truth=yy,pred=m)
                                     for k,yy,m in zip(test_groups,truth,means))
    write("real_data_metrics.csv",results)
    (ROOT/"local").mkdir(exist_ok=True)
    write("local/real_predictions.csv",preds)
    print(len(results),len(preds))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--parent",required=True,type=Path)
    ap.add_argument("--tabpfn",action="store_true")
    args=ap.parse_args()
    if args.tabpfn: verified_checkpoint(args.parent,"fast")
    run(args.parent,args.tabpfn)
