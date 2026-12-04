"""Numerical cross-audit recreates fixed cases without touching frozen results."""
import numpy as np
from phase1f3.diagnostics import qr_predict
from phase1f2.structured_inference.gaussian_update import predict as chol
from .common import write,CFG
def run():
    rows=[]
    for regime in ("ordinary","collinear","extreme","far"):
        rng=np.random.default_rng(2026)
        for i in range(96):
            x=rng.normal(size=(12,5));q=rng.normal(size=(8,5));y=rng.normal(size=12)
            if regime in ("collinear","extreme"):x[:,1]=x[:,0]
            if regime=="far":q*=20
            r=np.eye(len(y))*(1e-14 if regime=="extreme" else .15)
            args=(x,y,q,np.zeros(5),np.eye(5),r)
            ref=qr_predict(*args,method="svd")
            for path in ("cholesky","QR"):
                try:
                    z=chol(*args,np.ones(len(y),bool)) if path=="cholesky" else qr_predict(*args)
                    md=np.max(abs(z[0]-ref[0]));cd=np.max(abs(z[1]-ref[1]))
                    base=dict(mean_abs=md,cov_abs=cd,
                              residual=z[2] if len(z)>2 else "",status="OK")
                    good=max(md,cd)<=CFG["reference_gate"]
                except np.linalg.LinAlgError:
                    base=dict(status="ERROR");good=False
                rows.append(dict(regime=regime,task=i,path=path,condition=ref[-1],jitter=0,passed=good,**base))
    assert all(r["passed"] for r in rows if r["regime"]!="extreme")
    write("solver_and_marginal_tests.csv",rows)
if __name__=="__main__":run()
