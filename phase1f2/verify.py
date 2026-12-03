"""Cross-verify Cholesky solvers and retain all extreme conditioning trials."""
import numpy as np
from .common import write
from .structured_inference import gaussian_update as a,covariance_reference as b

CASES=("ordinary","collinear","near_collinear","far_query","anisotropic_known","heteroscedastic",
       "correlated_noise","empty","extreme")


def run():
    rows=[]
    for j,case in enumerate(CASES):
        rng=np.random.default_rng(7119+j)
        for i in range(416 if j<8 else 64):
            x=rng.normal(size=(12,5));q=rng.normal(size=(7,5))
            mean=rng.normal(size=5); prior=np.eye(5)
            mask=rng.random(12)>.2
            r=np.eye(12)*.2
            jitter=0.
            if case in ("collinear","near_collinear","extreme"):
                x[:,1]=x[:,0] + (1e-7*rng.normal(size=12) if case=="near_collinear" else 0)
            if case=="far_query": q*=10
            if case=="anisotropic_known": prior=np.diag([.01,.05,1,4,12])
            if case=="heteroscedastic": r=np.diag(rng.uniform(.002,.6,12))
            if case=="correlated_noise": r+=.14*np.ones((12,12))
            if case=="empty": mask[:]=False
            if case=="extreme": r*=1e-14
            y=x@mean + rng.normal(size=12)
            z=x[mask];ro=r[np.ix_(mask,mask)]
            s=z@prior@z.T+ro
            cond=float(np.linalg.cond(s)) if len(z) else None
            values={}
            for solver,mod in (("precision",a),("covariance",b)):
                try:
                    values[solver]=mod.predict(x,y,q,mean,prior,r,mask)
                except np.linalg.LinAlgError:
                    values[solver]=None
            failed=any(v is None for v in values.values())
            orig=values.copy()
            if case=="extreme":
                jitter=max(1e-9*np.trace(s)/len(s),1e-10)
                rr=r+np.eye(12)*jitter
                values={k:mod.predict(x,y,q,mean,prior,rr,mask)
                        for k,mod in (("precision",a),("covariance",b))}
            (m,v),(n,w)=values.values()
            d=float(np.max(abs(m-n))); e=float(np.max(abs(v-w)))
            rows.append(dict(case=case,task=i,n_observed=int(mask.sum()),observation_condition=cond,
                             original_failure=failed,
                             original_cov_delta=float(np.max(abs(orig["precision"][1]-orig["covariance"][1]))) if not failed else None,
                             jitter=jitter,mean_max_abs=d,cov_max_abs=e,reference_pass=max(d,e)<=1e-8))
    write("analytic_solver_verification.csv",rows)
    normal=[r for r in rows if r["case"]!="extreme"]
    assert len(normal)==3328 and all(r["reference_pass"] for r in normal)
    print(len(normal), max(r["mean_max_abs"] for r in normal), max(r["cov_max_abs"] for r in normal))


if __name__=="__main__":
    run()
