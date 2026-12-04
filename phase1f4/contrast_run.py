"""Finite directional functional diagnostics; no equipment recommendations."""
import numpy as np
import pandas as pd
from scipy.linalg import cho_factor,cho_solve
from phase1f2.real import datasets
from .common import CFG,OUT,write
from .contracts import Query,Context
from .models import Model,physical_directions
from .synthetic import NODE

def synthetic():
    out=[]
    for i in range(96):
        seed=97013+i;r=np.random.default_rng(seed)
        x=r.normal(0,.65,(8,3));dd=physical_directions()[i%3];nxt=dd/np.linalg.norm(dd)
        step=CFG["steps"][i%2]
        a,b=-step*nxt/2,step*nxt/2
        q=Query(np.repeat(np.r_[x,[a,b]],5,axis=0),np.repeat(np.arange(10),5),np.tile(np.arange(5),10))
        mask=q.recipe<8
        rho=.6 if i%2 else -.6
        truth=Model().fit(Context(q.take(mask),np.zeros(mask.sum())),"PRE_PROCESS",dict(nodes=[NODE],rhos=[rho],direction=dd,joint_t=True))
        k=truth._kernel(q,q,NODE,rho,(0,2))
        y=r.multivariate_normal(np.zeros(len(q.x)),k+np.eye(len(q.x))*.15**2)
        test=q.take((q.recipe>=8)&(q.response==2))
        actual=np.diff(y[(q.recipe>=8)&(q.response==2)])/step
        for name,d in [("zero",dd),("generic",np.eye(3)[1]),("physical",dd)]:
            model=Model().fit(Context(q.take(mask),y[mask]),"PRE_PROCESS",
                              dict(nodes=[NODE],rhos=[0.] if name=="zero" else CFG["rho"],
                                   rho_prob=[1.] if name=="zero" else CFG["rho_prob"],direction=d,joint_t=True))
            delta=np.array([[-1.,1.]])/step
            p=model.contrast_posterior(test,delta);obs=model.predict_observation(test)
            from phase1f3.posterior_mixture import Mixture
            v=Mixture(obs.w,obs.m@delta.T,np.einsum("ij,kjl,ml->kim",delta,obs.c,delta))
            # Optional future auxiliary measurement at one endpoint.
            qa=q.take((q.recipe>=8)&((q.response==2)|((q.response==0)&(q.recipe==9))))
            lat,ob=model.posterior(qa)
            red=[]
            for c,e in zip(lat.c,ob.c):
                # qa order T-, Q+, T+.
                q_t=np.array([0,2]);w=delta@c[np.ix_(q_t,[1])]
                red.append(float((w*w/ob.c[len(red),1,1])[0,0]))
            out.append(dict(seed=seed,axis=("E","M","S")[i%3],step=step,model=name,
                            latent_variance_model_average=np.sum(p.w*p.c[:,0,0]),
                            within_node_expected_variance_reduction=np.sum(p.w*red),
                            observed_slope=actual[0],observed_raw_delta=actual[0]*step,
                            predicted_slope=v.mean()[0],slope_predicted_sign=np.sign(v.mean()[0]),
                            sign_status="indeterminate" if abs(actual[0]) <= .15*np.sqrt(2)/step else "resolved_heuristic",
                            **v.scores(actual)))
    write("contrast_functional_synthetic.csv",out)

def real(parent):
    links=pd.read_csv(OUT/"contrast_coverage.csv")
    records=[]
    for name,frame,fields,targets,g,sha in datasets(parent):
        d=links[(links.domain==name)&(links.class_=="exact")]
        for row in d.itertuples():
            for t in targets:
                f=frame.dropna(subset=[t,*fields,g])
                groups=f[g].to_numpy().astype(str);a=np.isin(groups,[str(row.recipe_a),str(row.recipe_b)])
                if len(set(groups[a]))!=2 or len(set(groups[~a]))<3:continue
                response=f[t].to_numpy(float);x=f[fields].to_numpy(float)
                h=Query(x[~a],groups[~a],np.repeat(2,(~a).sum()))
                ya,yb=(response[groups==str(k)].mean() for k in (row.recipe_a,row.recipe_b))
                ends=np.vstack([x[groups==str(k)].mean(0) for k in (row.recipe_a,row.recipe_b)])
                q=Query(ends,np.array([str(row.recipe_a),str(row.recipe_b)]),np.array([2,2]))
                mod=Model().fit(Context(h,response[~a]),"PRE_PROCESS",{})
                p=mod.contrast_posterior(q,np.array([[-1,1]])/row.step)
                records.append(dict(domain=name,target=t,axis=row.axis,recipe_a=row.recipe_a,recipe_b=row.recipe_b,
                                    observed_raw_delta=yb-ya,step=row.step,observed_slope=(yb-ya)/row.step,
                                    latent_predicted_slope=p.mean()[0],latent_slope_MAE=abs(p.mean()[0]-(yb-ya)/row.step),
                                    same_source_dependence="diagnostic; pairs share recipes across rows",
                                    sign_status="NA--no independently calibrated endpoint noise"))
    write("contrast_functional_real.csv",records)
if __name__=="__main__":
    import sys
    from pathlib import Path
    synthetic();real(Path(sys.argv[1]))
