"""Prospective features. Only this module maps recorded settings into X."""
import numpy as np

RAW = ("P_W","v_mm_s","feed_g_s")
SS = ("P_W","diameter_mm","D10_um","D90_um","carrier_L_min")

def transform(frame, family):
    if family in {"SS-raw","SS-physics"}:
        values = frame.loc[:,list(SS)].to_numpy(float)
        if family == "SS-physics":
            values[:,0] /= np.pi * (values[:,1]/2)**2
        return values
    settings = (*RAW[:2],"feeder_rpm") if "feeder_rpm" in frame else RAW
    x = frame.loc[:,list(settings)].to_numpy(float)
    if not np.isfinite(x).all() or (x <= 0).any():
        raise ValueError("Process settings must be finite and positive")
    p,v,q = np.log(x).T
    families = {"F0": [p-v], "F1":[p,v,q], "F2":[p-v,q-v,v], "F3":[p-v,q-v]}
    return np.column_stack(families[family])

def inverse_f2(x):
    e,m,t = np.asarray(x).T
    return np.exp(np.column_stack((e+t,t,m+t)))
