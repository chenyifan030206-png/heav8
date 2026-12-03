import numpy as np
from scipy.special import softmax
from .structured_inference.covariance_reference import condition
from .structured_inference.likelihood import logpdf
from .structured_inference.joint_prediction import mixture

MECHANISMS=("independent","positive","negative","changing")


def loadings(tasks, context, mechanism, factors):
    tasks=np.asarray(tasks)
    q=tasks<6
    w1=np.where(q,.65,{"independent":0.,"positive":.65,"negative":-.65,"changing":.65}[mechanism])
    if mechanism=="changing":
        w1=np.where(q,w1,w1*np.tanh(4*context))
    w2=np.where(q,.30,.3 if mechanism!="independent" else 0)*np.where(tasks%2,1,-1)
    return np.column_stack([w1,w2])[:,:factors]


def covariance(base,tasks,context,mechanism,factors=1):
    w=loadings(tasks,context,mechanism,factors)
    residue=np.sqrt(1-(w*w).sum(1))
    same=np.equal.outer(tasks,tasks)
    return base*(w@w.T+same*np.outer(residue,residue))


def noise_matrix(sd,groups,component=.0):
    sd=np.asarray(sd)
    return np.diag(sd**2) + component**2*np.equal.outer(groups,groups)


def predict(base,tasks,context,noise,y,n_low,n_fit,prior=None,factors=1,policy="conditional"):
    if prior is None:
        prior=np.ones(4)/4
    prior=np.asarray(prior)
    means=[]; covs=[]; c=[]; whole=[]; marginal=[]
    low=slice(0,n_low)
    tensile=slice(n_low,n_fit)
    obs=slice(0,n_fit); pred=slice(n_fit,None)
    for mech in MECHANISMS:
        k=covariance(base,tasks,context,mech,factors)
        ko=k[obs,obs]+noise[obs,obs]
        means_cov=condition(y,np.zeros(n_fit),np.zeros(len(tasks)-n_fit),ko,k[pred,obs],k[pred,pred])
        means.append(means_cov[0]); covs.append(means_cov[1]+noise[pred,pred])
        tm,tc=condition(y[low],np.zeros(n_low),np.zeros(n_fit-n_low),
                        ko[low,low],ko[tensile,low],ko[tensile,tensile])
        c.append(logpdf(y[tensile],tm,tc))
        whole.append(logpdf(y,np.zeros(n_fit),ko))
        marginal.append(logpdf(y[low],np.zeros(n_low),ko[low,low]))
    if policy=="conditional":
        w=softmax(np.log(prior)+c)
    elif policy=="joint":
        w=softmax(np.log(prior)+whole)
    else:
        w=np.asarray(prior)
    m,v=mixture(w,means,covs)
    return m,v,np.asarray(means),np.asarray(covs),w,np.asarray(c),np.asarray(whole),np.asarray(marginal)
