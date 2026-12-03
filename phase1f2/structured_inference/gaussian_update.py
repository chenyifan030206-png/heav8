"""Float64 conditioning in coefficient space."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve


def solve(cov, rhs):
    return cho_solve(cho_factor(np.asarray(cov, dtype=np.float64), lower=True), rhs)


def select(x, y, noise, mask):
    x, y, noise = (np.asarray(a, dtype=np.float64) for a in (x,y,noise))
    idx = np.flatnonzero(np.asarray(mask, bool))
    return x[idx], y[idx], noise[np.ix_(idx,idx)]


def predict(x, y, q, mean, prior, noise, mask):
    x,y,noise = select(x,y,noise,mask)
    q,mean,prior = map(lambda a: np.asarray(a,dtype=np.float64),(q,mean,prior))
    if not len(y):
        return q@mean, q@prior@q.T
    # Whiten coefficient prior. Posterior precision is I + Z' R^-1 Z.
    l = np.linalg.cholesky(prior)
    z, query = x@l, q@l
    weighted = solve(noise,z)
    precision = np.eye(len(mean)) + z.T@weighted
    factor = cho_factor(precision,lower=True)
    coeff = cho_solve(factor,weighted.T@(y-x@mean))
    cov = query@cho_solve(factor,query.T)
    return q@mean + query@coeff, (cov+cov.T)/2
