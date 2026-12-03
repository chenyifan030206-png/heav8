"""Reduced normalized thermal state. Each build is reset explicitly."""
import numpy as np


def memory(energy, delay, time_constant):
    energy, delay = np.broadcast_arrays(energy, delay)
    if energy.ndim != 1 or np.any(delay < 0) or time_constant <= 0:
        raise ValueError("Expected a nonnegative delay vector and positive decay time")
    state = 0.0
    proxy = []
    for e, dt in zip(energy, delay):
        state = state*np.exp(-dt/time_constant)+e
        proxy.append(state)
    return np.asarray(proxy)
