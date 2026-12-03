"""Mass balance applies only to a declared steady captured-material case."""
import numpy as np


def section_proxy(captured_mass, density, log_discrepancy, steady):
    if density <= 0 or np.any(np.asarray(captured_mass) < 0):
        raise ValueError("Invalid density or captured mass")
    return np.where(steady, captured_mass/density*np.exp(log_discrepancy), np.nan)
