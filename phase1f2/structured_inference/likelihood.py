"""Joint log density with explicit observation covariance."""
import numpy as np
from scipy.linalg import cholesky, solve_triangular


def logpdf(y,mean,cov):
    if not len(y):
        return 0.0
    l=cholesky(cov,lower=True)
    r=solve_triangular(l,y-mean,lower=True)
    return float(-.5*(r@r+2*np.log(np.diag(l)).sum()+len(y)*np.log(2*np.pi)))
