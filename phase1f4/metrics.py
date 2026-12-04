import numpy as np
from phase1f3.posterior_mixture import Mixture
def merge(posteriors,w):
    return Mixture(np.concatenate([a.w*v for a,v in zip(posteriors,w)]),
                   np.concatenate([a.m for a in posteriors]),np.concatenate([a.c for a in posteriors]))
