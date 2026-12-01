"""Eligibility and fit for the conditional mass-balance residual branch."""
import numpy as np

from .models import fit

REQUIRED=("rho_g_mm3","feed_g_s","v_mm_s","A_add_mm2")

def eligibility(frame):
    missing=[c for c in REQUIRED if c not in frame]
    if missing:
        return "Missing sourced columns: "+", ".join(missing)
    a=frame.loc[:,list(REQUIRED)].to_numpy(float)
    if not np.isfinite(a).all() or np.any(a<=0):
        return "Nonpositive or missing density, mass flow, speed or added area"
    return None

def nominal(frame):
    return frame.feed_g_s.to_numpy()/(frame.rho_g_mm3.to_numpy()*frame.v_mm_s.to_numpy())

def residual_fit(train,query,x,xq,config,seed):
    if reason:=eligibility(train):
        raise ValueError(reason)
    nominal_train=nominal(train)
    area=train.A_add_mm2.to_numpy(float)
    eta=float(np.clip(nominal_train@area/(nominal_train@nominal_train),1e-8,1-1e-8))
    residual=np.log(area/(eta*nominal_train))
    gp=fit(x,residual,"M6",config,seed)
    mean,sd=gp.predict(xq)
    b=nominal(query)
    return {"median_area":eta*b*np.exp(mean),"log_observation_sd":sd,
            "mass_only_area":eta*b,"eta_train":eta,
            "above_nominal":eta*np.exp(mean)>1,"model":gp}
