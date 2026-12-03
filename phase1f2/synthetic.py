"""Matched-information synthetic mechanism comparisons."""
import numpy as np
from scipy.special import logsumexp
from scipy.spatial.distance import cdist
from scipy.stats import norm
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PolynomialFeatures
from .common import write
from .prior import MECHS, basis, paired, simulate
from .structured import MECHANISMS, noise_matrix, predict
from .structured_inference.joint_prediction import mechanical_draws
from .structured_inference.likelihood import logpdf


def point_metrics(y,m,v):
    err=m-y
    sd=np.sqrt(np.diag(v))
    z=(y-m)/sd
    return dict(MAE=np.mean(abs(err)),RMSE=np.sqrt(np.mean(err**2)),
                R2=1-np.sum(err**2)/np.sum((y-y.mean())**2),
                NLL=-logpdf(y,m,v)/len(y),
                CRPS=np.mean(sd*(z*(2*norm.cdf(z)-1)+2*norm.pdf(z)-1/np.sqrt(np.pi))),
                coverage90=np.mean(abs(z)<=norm.ppf(.95)),width90=np.mean(sd*2*norm.ppf(.95)))


def mixture_calibration(y,weights,means,variances):
    sigma=np.sqrt(variances)
    def expected_abs(d,sd):
        z=d/sd
        return 2*sd*norm.pdf(z)+d*(2*norm.cdf(z)-1)
    term=weights@expected_abs(y-means,sigma)
    ds=means[:,None,:]-means[None,:,:]
    ss=np.sqrt(variances[:,None,:]+variances[None,:,:])
    pair=np.einsum("i,j,ijk->k",weights,weights,expected_abs(ds,ss))
    limits=[]
    for probability in (.05,.95):
        lo=np.min(means-9*sigma,axis=0)
        hi=np.max(means+9*sigma,axis=0)
        for _ in range(30):
            mid=(lo+hi)/2
            cdf=weights@norm.cdf((mid-means)/sigma)
            lo,hi=np.where(cdf<probability,mid,lo),np.where(cdf<probability,hi,mid)
        limits.append((lo+hi)/2)
    lower,upper=limits
    return dict(mixture_CRPS=np.mean(term-.5*pair),mixture_coverage90=np.mean((lower<=y)&(y<=upper)),
                mixture_width90=np.mean(upper-lower))


def run():
    metrics=[]; audits=[]; joints=[]; negative=[]; generators=[]
    settings=[("generic16","generic",16,1,"conditional",True,None),
              ("process16","process",16,1,"conditional",True,None),
              ("process8","process",8,1,"conditional",True,None),
              ("process32","process",32,1,"conditional",True,None),
              ("no_heat","process",16,1,"conditional",False,None),
              ("no_energy_mass","process",16,1,"conditional",True,None),
              ("factors2","process",16,2,"conditional",True,None),
              ("factors0","process",16,0,"conditional",True,None),
              ("fixed_positive","process",16,1,"fixed",True,[0,1,0,0]),
              ("independent","process",16,1,"fixed",True,[1,0,0,0]),
              ("joint_weight","process",16,1,"joint",True,None),
              ("prior_independent","process",16,1,"conditional",True,[.7,.1,.1,.1]),
              ("multioutput_GP","rbf",16,1,"fixed",True,[0,1,0,0]),
              ("independent_GP","rbf",16,0,"fixed",True,[1,0,0,0])]
    for j,case in enumerate(MECHS):
        for seed in range(910+j*100,918+j*100):
            x,y,mask,sigma,lengths=simulate(seed,case)
            a,b=paired(seed)
            generators.append(dict(case=case,seed=seed,length_min=min(lengths),length_max=max(lengths),
                                   mask_rate=mask.mean(),noise_min=min(sigma),noise_max=max(sigma),
                                   pair_energy_delta=b[0]-a[0],pair_mass_delta=b[1]-a[1],
                                   pair_time_delta=b[2]-a[2],UTS_EL_corr=np.corrcoef(y[:,6],y[:,8])[0,1]))
            for shot in (4,8):
                rng=np.random.default_rng(seed)
                order=rng.permutation(len(x))
                test=order[8:]
                q_rows,q_tasks=np.where(mask[:,:6])
                t_rows,t_task=np.where(mask[order[:shot],6:])
                # A fixed full query triplet is revealed to the scorer only.
                row=np.r_[q_rows,order[t_rows],np.repeat(test,3)]
                t=np.r_[q_tasks,t_task+6,np.tile([6,7,8],len(test))]
                n_low=len(q_rows); bound=n_low+len(t_rows)
                obs=y[row[:bound],t[:bound]]
                truth=y[row[bound:],t[bound:]]
                ctx=np.log(x[row,0]/x[row,1])
                noise=noise_matrix(sigma[t]+.18,row,.0)
                errors={}
                for name,kind,d,factors,policy,heat,pr in settings:
                    if kind=="rbf":
                        z=x[row]
                        base=np.exp(-cdist(z,z,"sqeuclidean")/2)
                    else:
                        z=basis(x,kind,d,heat)[row]
                        if name=="no_energy_mass": z[:,3]=0
                        base=z@z.T*4
                    m,v,ms,vs,w,lc,lj,lq=predict(base,t,ctx,noise,obs,n_low,bound,pr,factors,policy)
                    test_tasks=t[bound:]
                    for k in (6,7,8):
                        select=test_tasks==k
                        ix=np.ix_(select,select)
                        yy=truth[select]; mm=m[select]; vv=v[ix]
                        density=np.array([logpdf(yy,mi[select],vi[ix]) for mi,vi in zip(ms,vs)])
                        mix_nll=-logsumexp(density,b=w)/len(yy)
                        z=point_metrics(yy,mm,vv)
                        errors[name,k]=z["MAE"]
                        metrics.append(dict(case=case,seed=seed,shot=shot,model=name,target=k,mixture_NLL=mix_nll,**mixture_calibration(yy,w,ms[:,select],np.diagonal(vs,axis1=1,axis2=2)[:,select]),**z))
                    if name not in ("process16","joint_weight","prior_independent"):
                        continue
                    for i,mech in enumerate(MECHANISMS):
                        audits.append(dict(case=case,seed=seed,shot=shot,model=name,mechanism=mech,
                                           conditional_log_likelihood=lc[i],joint_log_likelihood=lj[i],
                                           low_cost_marginal=lq[i],weight=w[i],n_low=n_low,n_tensile=bound-n_low))
                    if name=="process16":
                        for i,r in enumerate(test):
                            idx=slice(3*i,3*i+3)
                            means=ms[:,idx]+np.array([6.7,0,2.5])
                            samples=mechanical_draws(rng,w,means,vs[:,idx,idx],256)
                            joints.append(dict(case=case,seed=seed,shot=shot,recipe=r,draws=len(samples),
                                               YS_mean=samples[:,0].mean(),UTS_mean=samples[:,1].mean(),EL_mean=samples[:,2].mean(),
                                               EL_p05=np.quantile(samples[:,2],.05),EL_p95=np.quantile(samples[:,2],.95),
                                               UTS_EL_corr=np.corrcoef(samples[:,1],samples[:,2])[0,1],
                                               invalid=int(np.count_nonzero((samples[:,0]>=samples[:,1])|(samples[:,2]<=0)))))
                for k in (6,7,8):
                    for order_name,maker in [("Ridge",lambda z:z),("RSM",lambda z:PolynomialFeatures(2).fit_transform(z))]:
                        xx=maker(x)
                        idx=order[:shot][mask[order[:shot],k]]
                        if len(idx)==0: continue
                        fit=Ridge(alpha=1).fit(xx[idx],y[idx,k])
                        pred=fit.predict(xx[test])
                        mae=np.mean(abs(pred-y[test,k]))
                        metrics.append(dict(case=case,seed=seed,shot=shot,model=order_name,target=k,MAE=mae,
                                            RMSE=np.mean((pred-y[test,k])**2)**.5,
                                            R2=1-np.sum((pred-y[test,k])**2)/np.sum((y[test,k]-y[test,k].mean())**2)))
                for (model,k),err in errors.items():
                    delta=err-errors["factors0",k]
                    negative.append(dict(case=case,seed=seed,shot=shot,model=model,target=k,delta_MAE=delta,negative=int(delta>1e-10)))
    write("synthetic_stress_metrics.csv",metrics)
    write("conditional_evidence_audit.csv",audits)
    write("mechanical_joint_prediction.csv",joints)
    write("negative_transfer_audit.csv",negative)
    write("prior_generator_diagnostics.csv",generators)
    write("module_ablation.csv",[r for r in metrics if r["model"] in
          ("process16","generic16","process8","process32","no_heat","no_energy_mass","factors0","factors2","fixed_positive","joint_weight","prior_independent")])


if __name__=="__main__":
    run()
