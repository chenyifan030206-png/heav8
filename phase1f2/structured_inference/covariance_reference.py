"""Independent observation-space path and generic Gaussian conditioning."""
import numpy as np
from scipy.linalg import cholesky, solve_triangular


def condition(y, obs_mean, query_mean, k_obs, cross, k_query):
    if len(y)==0:
        return query_mean.copy(),k_query.copy()
    l=cholesky(k_obs,lower=True)
    v=solve_triangular(l,cross.T,lower=True)
    r=solve_triangular(l,y-obs_mean,lower=True)
    cov=k_query-v.T@v
    return query_mean+v.T@r,(cov+cov.T)/2


def predict(x,y,q,mean,prior,noise,mask):
    x,y,q,mean,prior,noise=map(lambda a:np.asarray(a,dtype=np.float64),(x,y,q,mean,prior,noise))
    idx=np.flatnonzero(mask)
    x=x[idx]
    return condition(y[idx],x@mean,q@mean,x@prior@x.T+noise[np.ix_(idx,idx)],
                     q@prior@x.T,q@prior@q.T)
