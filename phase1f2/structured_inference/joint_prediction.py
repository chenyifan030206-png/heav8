import numpy as np


def predictive_observation(latent_cov, noise):
    return latent_cov + noise


def mixture(weights, means, covariances):
    weights,means,covariances=map(np.asarray,(weights,means,covariances))
    mean = weights@means
    centered=means-mean
    cov=np.einsum("i,ijk->jk",weights,covariances)+np.einsum("i,ij,ik->jk",weights,centered,centered)
    return mean,cov


def mechanical_draws(rng, weights, means, covariances, n):
    ids=rng.choice(len(weights),n,p=weights)
    z=np.empty((n,3))
    for i in np.unique(ids):
        z[ids==i]=rng.multivariate_normal(means[i],covariances[i],size=int(np.count_nonzero(ids==i)))
    u=np.exp(z[:,0]); e=np.exp(z[:,2])
    return np.column_stack([u*np.exp(-np.logaddexp(0,-z[:,1])),u,e])
