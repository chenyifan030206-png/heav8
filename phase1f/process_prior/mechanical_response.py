"""Decode latent tensile triplets without reconciling incompatible real definitions."""
import numpy as np


def decode(z):
    log_uts, ratio_logit, log_el = np.moveaxis(np.asarray(z), -1, 0)
    uts = np.exp(log_uts)
    fraction = np.exp(-np.logaddexp(0, -ratio_logit))
    return np.stack((uts*fraction, uts, np.exp(log_el)), axis=-1)


def encode(ys, uts, el, compatible):
    # Bad or missing values remain unavailable. UTS and EL retain their own availability.
    strength = np.log(uts) if np.isfinite(uts) and uts > 0 else np.nan
    ductility = np.log(el) if np.isfinite(el) and el > 0 else np.nan
    ratio = np.log(ys/(uts-ys)) if compatible and 0 < ys < uts < np.inf else np.nan
    return np.array([strength, ratio, ductility])
