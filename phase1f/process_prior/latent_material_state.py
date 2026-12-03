"""Synthetic mechanisms share coordinates but have deliberately different response laws."""
import numpy as np

TRAIN_FAMILIES = ("linear", "smooth", "threshold")
HELD_OUT = ("localized", "hinge_interaction")


def latent(x, family, length, rng):
    if family not in TRAIN_FAMILIES+HELD_OUT:
        raise ValueError(f"Unknown mechanism: {family}")
    w = rng.normal(size=x.shape[1])
    z = x@w
    if family == "linear":
        return z
    if family == "smooth":
        return np.sin(z/length)
    if family == "threshold":
        return np.tanh((z-rng.normal())/length)
    if family == "localized":
        return np.exp(-((x-rng.normal(size=x.shape[1]))**2).sum(axis=1)/(2*length**2))
    return np.maximum(z,0)*np.maximum(x@rng.normal(size=x.shape[1]),0)
