"""Fold-local feature transformations and small-sample regressors."""
import numpy as np
from scipy.special import expit
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, DotProduct, Matern, RBF, WhiteKernel
from sklearn.kernel_ridge import KernelRidge
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.svm import SVR


def features(x, mode):
    p,v,m=x[:,:3].T
    extra=x[:,3:]
    if mode=="raw":
        return x[:,:3]
    if mode=="log":
        return np.log(x[:,:3])
    if mode=="log_spot":
        return np.log(x)
    if mode=="ems":
        return np.c_[p/v,m/v,v]
    if mode=="specific":
        return np.c_[p/v,m/v,p/m]
    if mode=="spot":
        return x
    if mode=="spot_phys":
        diameter=extra[:,0]
        return np.c_[p/v,m/v,v,p/m,diameter,diameter/v,p/(v*diameter)]
    if mode=="planned":
        h,t=extra[:,:2].T/1000
        return np.c_[p/v,m/v,v,p/m,h,t,p/(v*h*t),m/(v*h*t)]
    raise ValueError(mode)


GRIDS={
    "Ridge":(.01,.3,3.), "RSM":(.01,.1,1.,10.),
    "SVR":((3,.1),(10,.4),(30,.15)),
    "KRR":((.01,.1),(.1,.3),(1,.1)),
    "GP":((.8,.05),(1.8,.1),(3.,.2)),
    "TrendGP":((1.,.08),(2.,.12),(3.,.2)),
    "RF":((2,.8),(3,1.)),
    "XGBoost":((2,60),(3,90)),
}
CORE=("raw","log","ems","specific")


def regressor(model,param):
    if model=="Ridge":
        return make_pipeline(StandardScaler(),Ridge(alpha=param))
    if model=="RSM":
        return make_pipeline(StandardScaler(),PolynomialFeatures(2,include_bias=False),
                             StandardScaler(),Ridge(alpha=param))
    if model=="SVR":
        return make_pipeline(StandardScaler(),SVR(C=param[0],gamma=param[1],epsilon=.1))
    if model=="KRR":
        return make_pipeline(StandardScaler(),KernelRidge(alpha=param[0],gamma=param[1],kernel="rbf"))
    if model in ("GP","TrendGP"):
        kernel=ConstantKernel(1.)*Matern(param[0],nu=1.5)+WhiteKernel(param[1])
        if model=="TrendGP":
            kernel=kernel+DotProduct(1.)
        return make_pipeline(StandardScaler(),GaussianProcessRegressor(kernel=kernel,optimizer=None))
    if model=="RF":
        return RandomForestRegressor(n_estimators=48,min_samples_leaf=param[0],max_features=param[1],
                                     random_state=873,n_jobs=1)
    if model=="XGBoost":
        from xgboost import XGBRegressor
        return XGBRegressor(max_depth=param[0],n_estimators=param[1],learning_rate=.06,
                            n_jobs=1,random_state=873,verbosity=0)
    raise ValueError(model)


def ordinary(x,y,q,model,param,mode):
    center=np.mean(y)
    scale=max(np.std(y),1e-10)
    fitted=regressor(model,param).fit(features(x,mode),(y-center)/scale)
    return center+scale*fitted.predict(features(q,mode))


def ye_reproduction(x,y,q,meta,model):
    if model=="PaperRidge":
        # The article states degree and alpha, but does not fully specify scaling.
        return make_pipeline(StandardScaler(),PolynomialFeatures(2,include_bias=False),
                             Ridge(alpha=.01)).fit(x[:,:3],y).predict(q[:,:3])
    ccd=meta=="A.3"
    from sklearn.linear_model import LinearRegression
    rsm=make_pipeline(StandardScaler(),PolynomialFeatures(2,include_bias=False),LinearRegression())
    rsm.fit(x[ccd,:3],y[ccd])
    out=rsm.predict(q[:,:3])
    if model=="PaperCCD":
        return out
    rho=ccd.mean() if model=="PaperGP_eq6" else 1.
    residual=y-rho*rsm.predict(x[:,:3])
    gp=make_pipeline(StandardScaler(), GaussianProcessRegressor(
         kernel=ConstantKernel(1.)*RBF([1.5]*3)+DotProduct(1.)+WhiteKernel(.12),
         normalize_y=True,optimizer=None))
    gp.fit(x[:,:3],residual)
    return rho*out+gp.predict(q[:,:3])


def state_predict(x,y,q,density,model,alpha,seed):
    """Cross-fit both stages on current history; query contains process inputs only."""
    g=np.empty(len(y))
    trend=np.empty(len(y))
    for a,b in KFold(3,shuffle=True,random_state=seed).split(x):
        g[b]=ordinary(x[a],density[a],x[b],"TrendGP",(2.,.12),"planned")
        trend[b]=ordinary(x[a],y[a],x[b],"Ridge",alpha,"planned")
    gd=ordinary(x,density,q,"TrendGP",(2.,.12),"planned")
    direct=ordinary(x,y,q,"Ridge",alpha,"planned")
    z=StandardScaler().fit(features(x,"planned"))
    a,b=z.transform(features(x,"planned")),z.transform(features(q,"planned"))
    if model=="Cascade":
        return Ridge(alpha=alpha).fit(np.c_[a,g-99],y).predict(np.c_[b,gd-99])
    gate=expit((99-g)/.5) if model=="SoftState" else (g<99).astype(float)
    gate_q=expit((99-gd)/.5) if model=="SoftState" else (gd<99).astype(float)
    design=np.column_stack([gate,gate[:,None]*a])
    shift=Ridge(alpha=alpha,fit_intercept=False).fit(design,y-trend)
    return direct+shift.predict(np.column_stack([gate_q,gate_q[:,None]*b]))
