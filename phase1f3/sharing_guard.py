import numpy as np
from .common import CFG
from .grouped_predictive_evidence import weights
def guarded(evidence,distance,temp=.5):
    g=CFG["guard"]
    if len(evidence)<g["minimum_paired_groups"]:return np.eye(evidence.shape[1])[0],"few_groups"
    best=1+np.argmax(evidence[:,1:].sum(0))
    d=evidence[:,best]-evidence[:,0]
    if (d>0).mean()<g["minimum_positive_fraction"] or np.min(d.sum()-d)<=0:
        return np.eye(evidence.shape[1])[0],"direction_or_delete"
    if distance>g["maximum_standardized_nearest_distance"]:
        return np.eye(evidence.shape[1])[0],"support"
    w=weights(evidence,temp)*(1-g["minimum_independent_weight"])
    w[0]+=g["minimum_independent_weight"]
    return w,"shrink"
