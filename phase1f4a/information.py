"""Gaussian information conditional on fixed historical T and allowed Q."""
import numpy as np
from scipy.linalg import cholesky,solve_triangular
from scipy.linalg import block_diag

def logdet(k):
    return 2*np.log(cholesky(k,lower=True).diagonal()).sum()
def condition_matrix(c,keep,context):
    if len(context)==0:return c[np.ix_(keep,keep)].copy()
    l=cholesky(c[np.ix_(context,context)],lower=True)
    a=solve_triangular(l,c[np.ix_(context,keep)],lower=True)
    return c[np.ix_(keep,keep)]-a.T@a
def gain(a,b,c):
    if not len(b):return a.copy(),np.zeros_like(a)
    l=cholesky(b,lower=True)
    g=solve_triangular(l,c.T,lower=True)
    delta=g.T@g
    return a-delta,delta
def information(latent,noise,query,historical,auxiliary):
    k=len(query)
    # Keep prior joint intact while historical and Q rows are noisy.
    all_obs=latent+np.diag(noise**2)
    joint=condition_matrix(all_obs,np.r_[query,auxiliary],historical)
    a=joint[:k,:k]; b=joint[k:,k:]; c=joint[:k,k:]
    p,d=gain(a,b,c)
    az=a-np.diag(noise[query]**2)
    pz=p-np.diag(noise[query]**2)
    return a,b,c,p,d,az,pz
def stratum(g):
    if g<=1e-12:return "none"
    if g<=.01:return "low"
    if g<=.05:return "medium"
    return "high"
def moments(mixture):
    mean=mixture.mean()
    centered=mixture.m-mean
    within=np.einsum("i,ijk->jk",mixture.w,mixture.c)
    between=(centered.T*mixture.w)@centered
    return mean,within,between,within+between
