"""F4a within-domain joint T diagnostics. No Q transfer on real data."""
from pathlib import Path
import argparse
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.special import logsumexp,softmax
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from phase1f2.real import datasets
from phase1f4.models import Model
from phase1f4.contracts import Query,Context
from phase1f4.metrics import merge
from phase1f4.real import splits,y_metrics
from heav8_phase1b.models import tab_model,verified_checkpoint
from .common import CFG,write
from .information import moments

def decode(v,d):
    z=v.reshape(len(v),-1,d)
    u=np.exp(z[...,0]);e=np.exp(z[...,-1])
    return np.stack([u*np.exp(-np.logaddexp(0,-z[...,1])),u,e] if d==3 else [u,e],axis=-1)
def corr_candidates(label,z):
    if label=="T0":return [np.eye(3)],[1]
    if label=="T1":return [np.array([[1,.2,-.15],[.2,1,.10],[-.15,.10,1]])],[1]
    if label=="T2":
        d=z.shape[1];r=np.eye(3);idx=[0,2] if d==2 else [0,1,2]
        std=z.std(0)
        zz=np.divide(z-z.mean(0),np.where(std>1e-12,std,1))
        v=zz.T@zz/len(zz)
        np.fill_diagonal(v,1)
        r[np.ix_(idx,idx)]=.75*np.eye(d)+.25*v
        return [r],[1]
    r0=np.array([[0.,.5,1.],[.5,0.,.5],[1.,.5,0.]])
    r0/=np.linalg.norm(r0,2)
    return [np.eye(3)+a*r0 for a in CFG["m4_rho_prior"]],CFG["m4_rho_prob"]

class TModel(Model):
    def fit_T(self,history,corr):
        super().fit(history,"PRE_PROCESS",{})
        self.r[2:,2:]=corr
        self.fitted_evidence,self.conditional=self._log_weights(self.h,self.y)
        return self
def predict(h,q,z,label):
    candidates,mass=corr_candidates(label,z)
    models=[TModel().fit_T(h,r) for r in candidates]
    weights=softmax([logsumexp(m.fitted_evidence)+np.log(p) for p,m in zip(mass,models)])
    return merge([m.predict_observation(q) for m in models],weights)

def moments_score(a,b,y,scale):
    crps=np.mean(abs(a-y)-.5*abs(a-b),axis=(0,1))
    energy=np.mean(np.linalg.norm((a-y)/scale,axis=-1)-.5*np.linalg.norm((a-b)/scale,axis=-1))
    lo,hi=np.quantile(a,[.05,.95],axis=0)
    return crps,energy,lo,hi

def assess(p,zt,physical,scale,s,counts):
    rng=np.random.default_rng(s)
    d=physical.shape[1];n=len(physical)
    a=p.sample(counts[-1],rng);b=p.sample(counts[-1],rng)
    xa=decode(a,d); xb=decode(b,d)
    point=[]
    for k in counts:
        ds=xa[:k];md=ds.mean(0);crps,es,lo,hi=moments_score(ds,xb[:k],physical,scale)
        point.append((k,md,crps,es,lo,hi))
    count,md,crps,es,lo,hi=point[-1]
    mu,_,_,cov=moments(p)
    cover=[];crit=[]
    for i in range(n):
        idx=slice(i*d,i*d+d)
        f=cho_factor(cov[idx,idx],lower=True)
        zz=a[:,idx]-mu[idx]; yy=zt[i]-mu[idx]
        sq=np.sum(zz*cho_solve(f,zz.T).T,axis=1)
        bound=np.quantile(sq,.9)
        cover.append(yy@cho_solve(f,yy)<=bound);crit.append(bound)
    jac= -np.log(physical[:,0])-np.log(physical[:,1]-physical[:,0])-np.log(physical[:,2]) if d==3 else -np.log(physical).sum(1)
    log=p.log_density(zt.ravel())
    aggregate=dict(energy_score=es,reference="train output SD",nll_transformed=-log/n,nll_physical=-(log+jac.sum())/n,
                   coverage_joint_ellipsoid90=np.mean(cover),ellipsoid_radius_sq_median=np.median(crit),
                   coverage_intersection_of_marginal90=np.mean(np.all((lo<=physical)&(physical<=hi),axis=1)),
                   invalid_prediction_rate=np.mean(xa[...,0]>=xa[...,1]) if d==3 else 0.)
    convergence=[]
    for k,m,c,e,_,_ in point:
        convergence.append(dict(draws=k,energy_score=e,energy_abs_error=abs(e-es),mean_abs_change=np.mean(abs((m-md)/scale)),
                                crps_abs_change_scaled=np.mean(abs((c-crps)/scale))))
    return md,crps,hi-lo,(lo<=physical)&(physical<=hi),aggregate,convergence

def real_data(parent,tab):
    rows=[];cal=[];mc=[]
    if tab:verified_checkpoint(parent,"fast")
    for name,f,fields,targets,g,sha in datasets(parent):
        if name not in ("AIMEN","Ti64","Bon_IN625"):continue
        x=f[fields].to_numpy(float);out=f[list(targets)].to_numpy(float);groups=f[g].to_numpy()
        d=out.shape[1]; labels=["YS","UTS","EL"] if d==3 else ["UTS","EL"]
        with np.errstate(divide="ignore",invalid="ignore"):
            if d==3:
                ys,u,e=out.T;z=np.column_stack([np.log(u),np.log(ys/(u-ys)),np.log(e)])
            else:z=np.log(out)
        valid=np.all(np.isfinite(z),axis=1)
        x,out,z,groups=x[valid],out[valid],z[valid],groups[valid]
        targets_idx=[2,3,4] if d==3 else [2,4]
        qq=Query(np.repeat(x,d,axis=0),np.repeat(groups,d),np.tile(targets_idx,len(x)))
        for seed,n,scheme,tr,te in splits(groups,name=="Bon_IN625"):
            if scheme!="F3_matched":continue
            train=np.isin(groups,tr);test=np.isin(groups,te)
            h=Context(qq.take(np.repeat(train,d)),z[train].ravel())
            q=qq.take(np.repeat(test,d)); y=out[test]; scale=np.maximum(out[train].std(0),1e-3)
            for label in ("T0","T1","T2","T3"):
                pp=predict(h,q,z[train],label)
                mu,crps,width,cover,k,cv=assess(pp,z[test],y,scale,CFG["m4_seed"]+seed,CFG["m4_mc"])
                base=dict(domain=name,seed=seed,shot=n,model=label,test_groups="|".join(map(str,te)),
                          train_groups="|".join(map(str,tr)),source_sha256=sha,n_test=len(y))
                cal.append(dict(**base,**k))
                mc.extend(dict(**base,**item) for item in cv)
                for i,resp in enumerate(labels):
                    rows.append(dict(**base,response=resp,CRPS=crps[i],width90=np.mean(width[:,i]),
                                     coverage90=np.mean(cover[:,i]),**y_metrics(y[:,i],mu[:,i])))
            xt=StandardScaler().fit(x[train]);xs=xt.transform(x)
            for label in ("Ridge","TabPFN","independent_GP_native"):
                if label=="TabPFN" and not tab:continue
                for i,resp in enumerate(labels):
                    row=dict(domain=name,seed=seed,shot=n,model=label,source_sha256=sha,response=resp,n_test=len(y),
                             test_groups="|".join(map(str,te)),train_groups="|".join(map(str,tr)))
                    try:
                        if label=="Ridge":pred=Ridge(alpha=1).fit(xs[train],out[train,i]).predict(xs[test])
                        elif label=="TabPFN":pred=tab_model(parent,seed,"fast").set_params(n_estimators=2).fit(x[train],out[train,i]).predict(x[test])
                        else:
                            hh=Context(Query(x[train],groups[train],np.full(train.sum(),2)),out[train,i])
                            jt=Query(x[test],groups[test],np.full(test.sum(),2))
                            zz=Model().fit(hh,"PRE_PROCESS",{}).predict_observation(jt)
                            scores=zz.scores(y[:,i])
                            rows.append(dict(**row,status="OK",**{k:scores[k] for k in ("MAE","RMSE","R2","CRPS","width90","coverage90")}))
                            continue
                        rows.append(dict(**row,status="OK",**y_metrics(y[:,i],pred)))
                    except Exception as e:rows.append(dict(**row,status=type(e).__name__+": "+str(e)))
    write("joint_tensile_comparison.csv",rows);write("joint_probability_calibration.csv",cal);write("tensile_mc_convergence.csv",mc)
    print(len(rows),len(cal),len(mc),flush=True)

def synthetic():
    from phase1f3.prior_ensemble import matern
    rows=[]
    for j,rho in enumerate((0.,.60,-.35,.15)):
        for i in range(16):
            seed=69203+100*j+i;rng=np.random.default_rng(seed)
            x=rng.normal(size=(14,3));k=matern(x,x,1.,1.5)
            internal=np.full((3,3),rho);np.fill_diagonal(internal,1.)
            z=rng.multivariate_normal(np.zeros(42),np.kron(k,internal)+np.eye(42)*.15**2).reshape(14,3)*[.16,.23,.20]+[6.8,.5,2.6]
            q=Query(np.repeat(x,3,axis=0),np.repeat(np.arange(14),3),np.tile([2,3,4],14))
            h=Context(q.take(slice(0,24)),z[:8].ravel());v=q.take(slice(24,None))
            physical=decode(z.ravel()[None,24:],3)[0]; scale=decode(z.ravel()[None,:24],3)[0].std(0)
            for label in ("T0","T1","T2","T3"):
                p=predict(h,v,z[:8],label)
                _,_,_,_,diag,_=assess(p,z[8:],physical,scale,seed,(384,1536))
                rows.append(dict(rho=rho,case=("independent","positive","negative","weak")[j],seed=seed,model=label,**diag))
    write("synthetic_tensile_calibration.csv",rows)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--parent",type=Path,required=True);a.add_argument("--no-tabpfn",action="store_true")
    p=a.parse_args();synthetic();real_data(p.parent,not p.no_tabpfn)
