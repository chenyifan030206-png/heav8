"""Separate dimensionless latent channels from simulated observation units."""
import numpy as np
from scipy.special import expit


def physical(values):
    z=np.asarray(values,dtype=float)
    result=z.copy()
    result[...,0]=np.exp(z[...,0]) # normalized positive geometry proxy
    result[...,1:3]=expit(z[...,1:3]) # fractions
    result[...,3:5]=np.exp(5.5+.15*z[...,3:5]) # synthetic scale, not physical calibration
    result[...,5]=expit(z[...,5])
    result[...,6]=np.exp(6.7+z[...,6])
    result[...,7]=result[...,6]*expit(z[...,7])
    result[...,8]=np.exp(2.5+z[...,8])
    return result


def transformed_tensile(ys,uts,el,compatible_yield):
    """Return valid target labels and reason for any missing ratio."""
    values=np.full(3,np.nan)
    if np.isfinite(uts) and uts>0:
        values[0]=np.log(uts)
    if np.isfinite(el) and el>0:
        values[2]=np.log(el)
    if not compatible_yield:
        ratio_status="incompatible_yield_definition"
    elif not np.isfinite(ys) or not np.isfinite(uts):
        ratio_status="missing_YS_or_UTS"
    elif not 0<ys<uts:
        ratio_status="invalid_ratio_boundary"
    else:
        values[1]=np.log(ys/(uts-ys))
        ratio_status="OK"
    return values,ratio_status
