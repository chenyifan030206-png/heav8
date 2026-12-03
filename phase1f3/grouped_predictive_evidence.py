import numpy as np
from scipy.special import softmax
from .model import Model

CANDIDATES=("zero","fixed","f2neg","strength","elongation","signed","rank2","shrink")

def predict(context,query,mode,grid,candidates=CANDIDATES):
    return [Model().fit(context,mode,{"nodes":grid,"sharing":s}).predict(query,mode) for s in candidates]

def scores(context,mode,grid):
    feats=context.take((context.response>=2)&np.isfinite(context.y))
    groups=np.unique(feats.recipe)
    result=[]
    # Every complete held-out recipe is removed by the API. Conditional
    # observations are returned only when its mode makes them available.
    for g in groups:
        q=feats.take(feats.recipe==g)
        preds=predict(context,q,mode,grid)
        result.append([p.log_density(q.y)/len(q.y) for p in preds])
    return groups,np.asarray(result)

def weights(evidence,temp):
    return softmax(evidence.sum(0)*temp)
