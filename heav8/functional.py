"""Whole-track prediction of normalized above-substrate geometry."""
import json
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import legvander
from scipy.integrate import trapezoid
from scipy.linalg import eigh
from scipy.optimize import minimize
from scipy.spatial.distance import cdist
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .benchmark import Log,load_dataset,metadata
from .features import transform
from .models import fit

U = np.linspace(-.5,.5,21)
BASIS = legvander(2*U,3)
PARAMS = {"ard":False,"shape":"m32"}

def reference_profiles(frame):
    coeff = frame[[f"C{i}" for i in range(9)]].to_numpy()
    x = frame.W_mm.to_numpy()[:,None]*U
    return np.stack([np.polynomial.polynomial.polyval(row,c) for row,c in zip(x,coeff,strict=True)])

def score(actual,pred):
    return trapezoid(np.abs(actual-pred),x=U,axis=1)

def m32(distance,length):
    normalized = np.sqrt(3)*distance/length
    return (1+normalized)*np.exp(-normalized)

def separable(train,y,query,u_length):
    xs = StandardScaler().fit(train)
    train,query = xs.transform(train),xs.transform(query)
    mean,sd = y.mean(),max(y.std(),1e-12)
    y = (y-mean)/sd
    de = cdist(train,train)
    u_vals,u_vecs = eigh(m32(cdist(U[:,None],U[:,None]),u_length))
    temporal = y@u_vecs

    def decompose(theta):
        length, amp, track, noise = np.exp(theta)
        eig,vec = eigh(m32(de,length))
        eigenvalues = (amp*eig[:,None]+track)*u_vals + noise + 1e-8
        return eigenvalues,vec,vec.T@temporal

    def objective(theta):
        values,_,rotated = decompose(theta)
        return .5*(np.log(values)+rotated**2/values).sum()

    bounds = np.log([(0.2,10),(.05,20),(1e-4,.5),(1e-4,.5)])
    optimum = minimize(objective,np.log([1,1,.03,.03]),bounds=bounds,method="L-BFGS-B")
    values,vec,rotated = decompose(optimum.x)
    length,amp,track,noise = np.exp(optimum.x)
    cross = amp*m32(cdist(query,train),length)@vec
    pred = (cross@(rotated/values)*u_vals)@u_vecs.T
    eig_var = (amp+track)*u_vals + noise - (cross**2)@(u_vals**2/values)
    variance = eig_var@(u_vecs**2).T
    return pred*sd+mean,np.sqrt(np.clip(variance,0,None))*sd

def predict(method,x,y,q,seed,length=None):
    if method=="mean":
        mean = np.tile(y.mean(axis=0),(len(q),1))
        return mean,np.full_like(mean,np.nan)
    if method=="separable":
        return separable(x,y,q,length)
    if method=="legendre":
        coeff = np.linalg.lstsq(BASIS,y.T,rcond=None)[0].T
        predictions = [fit(x,column,"M6",PARAMS,seed).predict(q)[0] for column in coeff.T]
        mean = np.column_stack(predictions)@BASIS.T
        return mean,np.full_like(mean,np.nan)
    return tuple(map(np.column_stack,zip(*(fit(x,column,"M6",PARAMS,seed).predict(q) for column in y.T))))

def run(directory):
    log = Log(Path(directory))
    (log.directory/"execution.json").write_text(json.dumps(metadata(),indent=2)+"\n")
    try:
        with threadpool_limits(1):
            frame,targets = load_dataset("IN71820")
            for fold,split in enumerate(targets["W_mm"]["42"]):
                train,test = frame.loc[split["train"]],frame.loc[split["test"]]
                actual = reference_profiles(test)
                for method in ("mean","pointwise","legendre","separable"):
                    scores = []
                    for feature in (("F1",) if method=="mean" else ("F1","F2")):
                        for length in ((.2,.5,1.) if method=="separable" else (None,)):
                            errors=[]
                            if method!="mean":
                                for inner_fold,inner in enumerate(split["inner"]):
                                    tr,va = train.loc[inner["train"]],train.loc[inner["test"]]
                                    prediction,_ = predict(method,transform(tr,feature),reference_profiles(tr),
                                                           transform(va,feature),split["inner_seed"],length)
                                    loss=score(reference_profiles(va),prediction)
                                    errors.extend(loss)
                                    log.write("profile_trials",dict(dataset="IN71820",fold=fold,method=method,
                                        feature=feature,u_length=length,inner_fold=inner_fold,mae=loss.mean(),
                                        n_train=len(tr),n_test=len(va),status="OK"))
                            scores.append((np.mean(errors) if errors else 0,feature,length))
                    best = min(x[0] for x in scores)
                    _,feature,length = next(item for item in scores if item[0]<=1.01*best)
                    x,q = transform(train,feature),transform(test,feature)
                    pred,sd = predict(method,x,reference_profiles(train),q,split["inner_seed"],length)
                    width,_ = fit(x,train.W_mm.to_numpy(),"M6",PARAMS,split["inner_seed"]).predict(q)
                    for i,track in enumerate(test.index):
                        log.write("profile_metrics",dict(dataset="IN71820",fold=fold,method=method,
                            feature=feature,track_id=track,mae=score(actual,pred)[i],
                            rmse=np.sqrt(trapezoid((actual[i]-pred[i])**2,x=U)),
                            max_abs_error=np.max(np.abs(actual[i]-pred[i])),predicted_height=np.max(pred[i]),
                            measured_height=test.H_mm.iloc[i],predicted_area=trapezoid(pred[i],x=U)*width[i],
                            published_area=test.A_add_mm2.iloc[i],predicted_width=width[i],
                            negative_count=int((pred[i]<0).sum()),n_train=len(train),n_test=len(test),status="OK"))
                        for u,observed,estimated,sigma in zip(U,actual[i],pred[i],sd[i],strict=True):
                            log.write("profile_predictions",dict(dataset="IN71820",fold=fold,method=method,
                                feature=feature,track_id=track,u=u,y=observed,yhat=estimated,sd=sigma,
                                n_train=len(train),n_test=len(test),status="OK"))
    finally:
        log.close()
