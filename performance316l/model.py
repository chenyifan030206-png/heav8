import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.spatial.distance import pdist
from sklearn.preprocessing import StandardScaler


def ranked_ridge(x,y,q,weight,policy,repeat_sd):
    """Ridge plus a smooth direction penalty on distinct training recipes."""
    scale=StandardScaler().fit(np.log(x[:,:3]))
    a,b=scale.transform(np.log(x[:,:3])),scale.transform(np.log(q[:,:3]))
    target_sd=max(y.std(),1e-10)
    z=(y-y.mean())/target_sd
    i,j=np.triu_indices(len(y),1)
    delta=z[i]-z[j]
    pair=(a[i]-a[j])*np.sign(delta)[:,None]
    weights=(delta!=0).astype(float)
    if policy=="distance_repeat":
        dist=pdist(a)
        noise=np.sqrt(repeat_sd[i]**2+repeat_sd[j]**2)
        weights *= np.exp(-dist**2/6)*abs(delta)/(abs(delta)+noise/target_sd+.1)
    weights/=max(weights.sum(),1e-12)
    n=len(z)

    def objective(beta):
        residual=a@beta-z
        margin=pair@beta
        loss=residual@residual/n+beta@beta/n+weight*(weights@np.logaddexp(0.,-margin))
        grad=2*(a.T@residual+beta)/n-weight*pair.T@(weights*expit(-margin))
        return loss,grad

    result=minimize(objective,np.zeros(a.shape[1]),jac=True,method="BFGS",options={"gtol":1e-8})
    if not result.success and np.linalg.norm(result.jac)>1e-6:
        raise RuntimeError(result.message)
    return y.mean()+target_sd*(b@result.x)
