import numpy as np
from .model import Rows
CASES=("independent","conditional_independent","strong_positive","strong_negative","response_specific","local_sign",
       "scale_mismatch","missing_link","outside_family","non_gaussian","repeats","informative_missing")
def features(raw):
    p,v,f,d,h=raw.T
    return np.column_stack([np.log(p/v),np.log(f/v),np.log(d/v),h,np.log(p/v)*np.log(f/v)])
def generate(seed,case):
    r=np.random.default_rng(seed); n=15
    raw=r.uniform(.6,1.45,(n,5)); p=features(raw)
    a=r.normal(size=(n,2)); eps=r.normal(size=(n,5))*.2
    latent=np.sin(2*p[:,0])+p[:,1]
    other=np.cos(3*p[:,2])+raw[:,4]
    q=np.column_stack([latent,other])+a*.45
    y=np.column_stack([.6*latent,.24*other,-.45*latent])+eps[:,2:]
    if case=="independent":
        q=r.normal(size=(n,2));y=r.normal(size=(n,3))
    elif case=="strong_positive":y+=a[:,:1]*.8
    elif case=="strong_negative":y-=a[:,:1]*.8
    elif case=="response_specific":y+=a[:,:1]*[.8,.1,-.85]
    elif case=="local_sign":y+=np.tanh(6*p[:,0,None])*a[:,:1]*.9
    elif case=="scale_mismatch":y+=a[:,1:]*[-.7,.2,.75]
    elif case=="missing_link":y+=a[:,:1]*.65
    elif case=="outside_family":y=np.column_stack([np.maximum(raw[:,0]+raw[:,3]-2,0)*4,
                                                    np.sign(raw[:,3]-1),
                                                    np.exp(-((raw[:,1]-.85)/.12)**2)*2])+eps[:,2:]
    elif case=="non_gaussian":y+=r.standard_t(3,size=y.shape)*.4
    elif case=="repeats":
        b=r.normal(size=n)*.45
        q+=b[:,None];y+=b[:,None]
    values=np.column_stack([q,y]); masked=values.copy()
    if case=="missing_link":masked[r.random(n)<.6,:2]=np.nan
    if case=="informative_missing":masked[q[:,0]>.5,0]=np.nan
    if case=="repeats":
        # Rows share the recipe ID, including across repeat observations.
        recipe=np.r_[np.repeat(np.arange(n),5),np.repeat(np.arange(n),2)]
        targets=np.r_[np.tile(np.arange(5),n),np.tile([0,1],n)]
        vals=np.r_[masked.ravel(),(q+r.normal(size=q.shape)*.09).ravel()]
    else:
        recipe=np.repeat(np.arange(n),5);targets=np.tile(np.arange(5),n);vals=masked.ravel()
    modes=np.array(["POST_TRACK","POST_BUILD","PRE_PROCESS","PRE_PROCESS","PRE_PROCESS"])[targets]
    return Rows(raw[recipe],p[recipe],recipe,targets,vals,modes),values
