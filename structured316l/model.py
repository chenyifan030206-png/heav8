"""Structured ridge and its joint Gaussian residual extension."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.spatial.distance import cdist
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


def coordinate(x, mode):
    log=np.log(x)
    if mode=="raw":
        return x
    if mode=="log":
        return log
    p,v,m=log[:,:3].T
    ems=np.c_[p-v,m-v,v,log[:,3:]]
    if mode=="ems":
        return ems
    if mode=="compact":
        return np.c_[p-v,m-v,v] if x.shape[1]==3 else np.c_[p-v-log[:,3],m-v,v-log[:,3],log[:,3]]
    if mode=="no_spot":
        return log[:,:3]
    raise ValueError(mode)


def matern(a,b,length):
    r=np.sqrt(3)*cdist(a,b)/length
    return (1+r)*np.exp(-r)


def predict(x,y,q,mode,penalty,amplitude=0.,length=1.,compact_basis=False):
    x,q=coordinate(x,mode),coordinate(q,mode)
    keep=x.std(0)>1e-12
    zx=StandardScaler().fit(x[:,keep])
    a,b=zx.transform(x[:,keep]),zx.transform(q[:,keep])
    poly=PolynomialFeatures(2,include_bias=False).fit(a)
    powers=poly.powers_
    main=powers.sum(1)==1
    square=powers.max(1)==2
    selected=np.ones(len(powers),dtype=bool)
    if compact_basis:
        # Keep squares and interactions involving a line energy or
        # line mass coordinate. Keep a varying spot only as a main effect.
        original=np.flatnonzero(keep)
        energy_mass=np.flatnonzero(original<2)
        interacts=(powers[:,energy_mass]>0).any(1)
        selected=main|square|interacts
        spot=np.flatnonzero(original==3)
        if len(spot):
            selected &= main|(powers[:,spot[0]]==0)
    ta=poly.transform(a)
    tb=poly.transform(b)
    # With two discrete levels, a centered squared term can be exactly
    # constant. Numerical roundoff is not a trainable direction.
    selected &= ta.std(0)>1e-10
    terms=StandardScaler()
    f=terms.fit_transform(ta[:,selected])
    fq=terms.transform(tb[:,selected])
    alpha=np.where(main,penalty[0],np.where(square,penalty[1],penalty[2]))[selected]
    center=y.mean()
    yscale=max(y.std(),1e-12)
    noise=.1
    u=f*np.sqrt(noise/alpha)
    uq=fq*np.sqrt(noise/alpha)
    k_signal=1+u@u.T
    cross=1+uq@u.T
    variance=1+(uq**2).sum(1)
    if amplitude:
        k_signal+=amplitude*matern(a,a,length)
        cross+=amplitude*matern(b,a,length)
        variance+=amplitude
    fact=cho_factor(k_signal+noise*np.eye(len(y)),lower=True)
    mean=center+yscale*cross@cho_solve(fact,(y-center)/yscale)
    post=yscale**2*np.maximum(variance-(cross*cho_solve(fact,cross.T).T).sum(1),0)
    edf=np.trace(cho_solve(fact,k_signal))
    return mean,np.sqrt(post+noise*yscale**2),float(edf),int(len(alpha)+1)
