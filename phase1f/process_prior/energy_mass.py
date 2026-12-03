"""Synthetic normalized process proxies with explicit conservation assumptions."""
import numpy as np


def line_budgets(power, speed, feed, absorption, capture):
    power, speed, feed, absorption, capture = map(np.asarray,(power,speed,feed,absorption,capture))
    if np.any(speed <= 0) or np.any(power < 0) or np.any(feed < 0):
        raise ValueError("Invalid nominal inputs")
    if np.any((absorption < 0)|(absorption > 1)) or np.any((capture < 0)|(capture > 1)):
        raise ValueError("Fractions must be in [0, 1]")
    return power/speed, power*absorption/speed, feed/speed, feed*capture/speed
