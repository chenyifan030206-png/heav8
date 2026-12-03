import numpy as np
import pandas as pd
from scipy.linalg import cholesky,qr,solve_triangular,svd
from phase1f2.structured_inference import gaussian_update,covariance_reference
from .common import CFG,ROOT,write
from .prior_ensemble import Basis

def qr_predict(x,y,q,mu,prior,noise,method="qr"):
    L=cholesky(prior,lower=True);R=cholesky(noise,lower=True)
    a=solve_triangular(R,x@L,lower=True)
    b=solve_triangular(R,y-x@mu,lower=True)
    H=np.vstack([np.eye(len(mu)),a]); rhs=np.r_[np.zeros(len(mu)),b]
    if method=="qr":
        u,s=qr(H,mode="economic")
        beta=solve_triangular(s,u.T@rhs)
        z=solve_triangular(s.T,(q@L).T,lower=True)
    else:
        u,s,v=svd(H,full_matrices=False);beta=v.T@((u.T@rhs)/s)
        z=(v@(q@L).T)/s[:,None]
    return q@mu+q@L@beta,z.T@z,np.linalg.norm(H.T@(H@beta-rhs))/max(np.linalg.norm(H)*np.linalg.norm(rhs),1e-30),np.linalg.cond(H)

def numerical():
    rows=[]
    for j,case in enumerate(("ordinary","collinear","near_collinear","far","correlated","hetero","prior_near_singular","empty","joint","extreme")):
        r=np.random.default_rng(710+j)
        for i in range(96):
            x=r.normal(size=(12,5));q=r.normal(size=(9,5));y=r.normal(size=12)
            p=np.eye(5);n=np.eye(12)*.1;mu=r.normal(size=5)
            if case in ("collinear","near_collinear","extreme"):
                x[:,1]=x[:,0]+(1e-8*r.normal(size=12) if case=="near_collinear" else 0.)
            if case=="far":q*=20
            if case=="correlated":n+=.07
            if case=="hetero":n=np.diag(r.uniform(.001,.3,12))
            if case=="prior_near_singular":p[-1,-1]=1e-13
            if case=="extreme":n*=1e-13
            if case=="empty":x=x[:0];n=n[:0,:0];y=y[:0]
            a=qr_predict(x,y,q,mu,p,n,"svd")
            for name in ("QR","precision","observation"):
                try:
                    if name=="QR":b=qr_predict(x,y,q,mu,p,n)
                    else:
                        f=gaussian_update if name=="precision" else covariance_reference
                        b=f.predict(x,y,q,mu,p,n,np.ones(len(y),bool))
                    md=np.max(abs(a[0]-b[0])); cd=np.max(abs(a[1]-b[1]))
                    rows.append(dict(case=case,task=i,solver=name,mean_abs=md,cov_abs=cd,relative_cov=cd/max(np.max(abs(a[1])),1e-30),
                                     residual=b[2] if len(b)>2 else "",condition=a[3],jitter=0,passed=max(md,cd)<=1e-8,status="computed"))
                except np.linalg.LinAlgError:
                    rows.append(dict(case=case,task=i,solver=name,condition=a[3],jitter=0,passed=False,status="factorization_failed"))
    write("numerical_stability.csv",rows)

def f2():
    src=ROOT.parent/"phase1f2/synthetic_stress_metrics.csv"
    t=pd.read_csv(src).pivot(index=["case","seed","shot","target"],columns="model",values="MAE").reset_index()
    rng=np.random.default_rng(CFG["bootstrap_seed"]); pairs=[]; stats=[]
    for label,u,v in (("prior","process16","generic16"),("shared","process16","factors0")):
        a=t[["case","seed","shot","target"]].copy();a["delta"]=t[u]-t[v];a["relative"]=a.delta/t[v];a["pair"]=label
        for key,g in [(("all",0),a),*a.groupby(["case","shot"])]:
            agg=g.groupby(["case","seed"]).delta.mean().to_numpy()
            bs=rng.choice(agg,size=(CFG["bootstrap_replicates"],len(agg))).mean(1)
            worst=g.nlargest(max(1,int(np.ceil(.1*len(g)))),"delta")
            stats.append(dict(pair=label,case=key[0],shot=key[1],n=len(g),median=g.delta.median(),
                              mean=g.delta.mean(),relative_median=g.relative.median(),worse=(g.delta>1e-10).mean(),
                              ci_low=np.quantile(bs,.025),ci_high=np.quantile(bs,.975),worst10_delta=worst.delta.mean()))
        a["worst10"]=a.index.isin(a.nlargest(int(np.ceil(len(a)*.1)),"delta").index)
        pairs.extend(a.to_dict("records"))
    write("f2_matched_ablation.csv",pairs);write("f2_matched_summary.csv",stats)

def bases():
    from .simulation import generate
    rows=[]
    for i in range(20):
        batch,_=generate(2107+i,"conditional_independent")
        unique=np.arange(0,len(batch.y),5)[:8]
        raw=batch.raw[unique];phy=batch.physical[unique]
        for d in CFG["basis_dimensions"]:
            g=Basis(raw,"P2",d);p=Basis(phy,"P3",d)
            for label,b,x in (("generic",g,raw),("process",p,phy),("process_df_matched",Basis(phy,"P3",d,g.df()),phy)):
                phi=b.features(x);s=b.spec*b.scale
                prob=s/s.sum() if s.sum() else s
                rows.append(dict(task=i,dimension=d,kind=label,complete_count=b.expand(x).shape[1],retained=phi.shape[1],
                              numerical_rank=np.linalg.matrix_rank(phi),effective_rank=np.exp(-np.sum(prob[prob>0]*np.log(prob[prob>0]))),
                              spectrum="|".join(map(str,np.sqrt(s))),kernel_eigs="|".join(map(str,s)),
                              average_diag=np.mean(np.sum(phi**2,axis=1)),effective_df=b.df()))
    write("basis_complexity_audit.csv",rows)

if __name__=="__main__":
    numerical(); f2(); bases()
