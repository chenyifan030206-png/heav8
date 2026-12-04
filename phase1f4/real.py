from pathlib import Path
from time import perf_counter
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PolynomialFeatures,StandardScaler
from sklearn.model_selection import KFold
from phase1f2.real import datasets
from heav8_phase1b.models import tab_model,verified_checkpoint
from phase1f3.hyperparameter_quadrature import Node,nodes
from .common import CFG,ROOT,write
from .contracts import Context,Query
from .models import Model
from .metrics import merge

def y_metrics(truth,p):
    e=p-truth; den=np.sum((truth-truth.mean())**2)
    return dict(MAE=np.mean(abs(e)),RMSE=np.mean(e*e)**.5,R2=1-e@e/den if den else None)
def means(y,g):
    return np.array([y[g==k].mean() for k in np.unique(g)])
def splits(groups,bon):
    u=np.unique(groups)
    for seed in (173,1129,5939):
        order=np.random.default_rng(seed).permutation(u);h=2 if bon else 8
        for n in ([2] if bon else [4,8]):
            yield seed,n,"F3_matched",order[:n],order[h:]
    if len(u)>=10 and not bon:
        for seed in CFG["seeds"]:
            for fold,(a,b) in enumerate(KFold(5,shuffle=True,random_state=seed).split(u)):
                yield seed,len(a),f"group5_{fold}",u[a],u[b]

def one(task,seed,n,label,h,q,target,parent,tab):
    a,b=h.query.x,q.x;y=h.y
    p=None
    if label=="mean": pred=np.repeat(y.mean(),len(b))
    elif label in ("Ridge","RSM"):
        sc=StandardScaler().fit(a);a=sc.transform(a);b=sc.transform(b)
        if label=="RSM":
            f=PolynomialFeatures(2,include_bias=False).fit(a);a,b=f.transform(a),f.transform(b)
        pred=Ridge(alpha=1).fit(a,y).predict(b)
    elif label=="TabPFN":pred=tab_model(parent,seed,"fast").set_params(n_estimators=2).fit(a,y).predict(b)
    else:
        grid=nodes(("P0",)) if label!="fixed_GP" else [Node("P0",1.,1.,.15,1.5)]
        model=Model().fit(h,"PRE_PROCESS",dict(nodes=grid,maximum_likelihood=label=="ML_GP"))
        p=model.predict_observation(q);pred=p.mean()
    grouped=np.unique(q.recipe,return_counts=True)[1]
    probabilistic=p.scores(target) if p is not None and max(grouped)==1 else {}
    return pred,{k:probabilistic[k] for k in ("CRPS","NLL","coverage90","width90") if k in probabilistic}

def joint(name,frame,fields,targets,g):
    x=frame[fields].to_numpy(float);z=frame[list(targets)].to_numpy(float);u=frame[g].to_numpy()
    has_ys=(z.shape[1]==3)
    ys,uts,el=z.T if has_ys else (np.full(len(z),np.nan),*z.T)
    with np.errstate(divide="ignore",invalid="ignore"):
        rr=np.log(ys/(uts-ys));uv=np.log(uts);e=np.log(el)
    valid=np.isfinite(uv)&np.isfinite(e)
    if has_ys:valid&=np.isfinite(rr)
    x,z,u=x[valid],z[valid],u[valid]
    vals=np.column_stack([uv,rr,e])[valid][:,[0,1,2] if has_ys else [0,2]]
    codes=[2,3,4] if has_ys else [2,4];dim=len(codes)
    q=Query(np.repeat(x,dim,axis=0),np.repeat(u,dim),np.tile(codes,len(x)))
    vals=vals.ravel()
    for seed,n,kind,tr,te in splits(u,name=="Bon_IN625"):
        if kind!="F3_matched": continue
        a=np.isin(q.recipe,tr);b=np.isin(q.recipe,te)
        c=Context(q.take(a),vals[a]);p=q.take(b);zt=z[np.isin(u,te)];zs=z[np.isin(u,tr)]
        scale=np.maximum(zs.std(0),1e-3)
        for inside in (False,True):
            m=Model().fit(c,"PRE_PROCESS",dict(joint_t=inside))
            pp=m.predict_observation(p)
            rng=np.random.default_rng(seed)
            def back(d):
                d=d.reshape(len(d),-1,dim)
                uut=np.exp(d[...,0]);ee=np.exp(d[...,-1])
                return np.stack([uut*np.exp(-np.logaddexp(0,-d[...,1])),uut,ee] if has_ys else [uut,ee],axis=-1)
            ar=back(pp.sample(384,rng));br=back(pp.sample(384,rng))
            crps=np.mean(abs(ar-zt)-.5*abs(ar-br),axis=(0,1))
            score=np.mean(np.linalg.norm((ar-zt)/scale,axis=-1)-.5*np.linalg.norm((ar-br)/scale,axis=-1))
            l,r=np.quantile(ar,[.05,.95],axis=0);md=ar.mean(0)
            jac= -np.log(zt[:,0])-np.log(zt[:,1]-zt[:,0])-np.log(zt[:,2]) if has_ys else -np.log(zt).sum(1)
            for i,y in enumerate((["YS","UTS","EL"] if has_ys else ["UTS","EL"])):
                yield dict(domain=name,seed=seed,shot=n,response=y,T_internal_joint=inside,n_test=len(zt),
                           train_groups="|".join(map(str,tr)),test_groups="|".join(map(str,te)),
                           energy_score_train_scaled=score,marginal_CRPS=crps[i],
                           joint_rectangle_coverage=np.mean(np.all((l<=zt)&(zt<=r),axis=1)),
                           joint_NLL_transformed=-pp.log_density(vals[b])/len(zt),
                           joint_NLL_physical=-(pp.log_density(vals[b])+jac.sum())/len(zt),
                           invalid_rate=np.mean(ar[:,:,0]>=ar[:,:,1]) if has_ys else 0,**y_metrics(zt[:,i],md[:,i]))

def run(parent,tab=True):
    if tab:verified_checkpoint(parent,"fast")
    rows=[];preds=[];jointrows=[]
    for name,frame,fields,targets,g,sha in datasets(parent):
        if name in ("AIMEN","Ti64","Bon_IN625"):jointrows.extend(joint(name,frame,fields,targets,g))
        for t in targets:
            d=frame.dropna(subset=[t,*fields,g]);x=d[fields].to_numpy(float);y=d[t].to_numpy(float);groups=d[g].to_numpy()
            q=Query(x,groups,np.repeat(2,len(y)))
            for seed,n,kind,tr,te in splits(groups,name=="Bon_IN625"):
                a=np.isin(groups,tr);b=np.isin(groups,te)
                h=Context(q.take(a),y[a]);tq=q.take(b);actual=y[b]
                for model in ("mean","Ridge","RSM","fixed_GP","ML_GP","integral",*(("TabPFN",) if tab and kind=="F3_matched" else ())):
                    tm=perf_counter()
                    base=dict(domain=name,response=t,seed=seed,shot=n,scheme=kind,model=model,n_test=len(te),source_sha256=sha,
                              train_groups="|".join(map(str,tr)),test_groups="|".join(map(str,te)))
                    try:
                        p,s=one(name,seed,n,model,h,tq,actual,parent,tab)
                        rows.append(dict(**base,status="OK",seconds=perf_counter()-tm,
                                         **y_metrics(means(actual,tq.recipe),means(p,tq.recipe)),**s))
                        preds.extend(dict(domain=name,response=t,seed=seed,scheme=kind,shot=n,model=model,recipe=k,predicted=j,observed=v)
                                     for k,j,v in zip(np.unique(tq.recipe),means(p,tq.recipe),means(actual,tq.recipe)))
                    except Exception as e:rows.append(dict(**base,status=type(e).__name__+": "+str(e),seconds=perf_counter()-tm))
        print(name,len(rows),flush=True)
    write("real_dev_metrics.csv",rows);write("joint_tensile_metrics.csv",jointrows)
    (ROOT/"local").mkdir(exist_ok=True)
    from . import common
    common.OUT=ROOT/"local";write("real_predictions.csv",preds)
    print("Results",len(rows),len(jointrows),len(preds),sum(r["status"]!="OK" for r in rows),flush=True)
if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]),"--no-tabpfn" not in sys.argv)
