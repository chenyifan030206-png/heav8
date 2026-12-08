"""Fixed regressors and training-only bivariate error scenarios."""
from itertools import combinations

import numpy as np
from sklearn.model_selection import KFold
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import Ridge

from specific316l.models import features, regressor


def inputs(x, mode):
    if mode == "ems":
        p, v, m = x[:, :3].T
        return np.column_stack((p/v, m/(60*v), v))
    if mode == "ems_spot":
        p, v, m, d = x.T
        return np.column_stack((p/(v*d), m/(60*v), d/v, d))
    return features(x, mode)


def predict(x, y, query, model, mode, config):
    x, query = inputs(x, mode), inputs(query, mode)
    if model == "RSM":
        scaler = StandardScaler().fit(x)
        poly = PolynomialFeatures(2, include_bias=False)
        a = poly.fit_transform(scaler.transform(x))
        b = poly.transform(scaler.transform(query))
        keep = a.std(axis=0) > 1e-12
        if not keep.any():
            return np.full(len(query), np.mean(y))
        scaler = StandardScaler().fit(a[:, keep])
        return Ridge(alpha=config["rsm"]).fit(scaler.transform(a[:, keep]), y).predict(
            scaler.transform(b[:, keep]))
    param = config["gp"] if model == "TrendGP" else config["hardness_krr"]
    center = y.mean()
    scale = max(y.std(), 1e-10)
    return center + scale * regressor(model, tuple(param)).fit(x, (y-center)/scale).predict(query)


def joint_mean(x, y, query, model, mode, config):
    return np.column_stack([predict(x, col, query, model, mode, config) for col in y.T])


def crossfit_errors(x, y, model, mode, config, seed):
    residuals = np.empty_like(y)
    for train, held_out in KFold(3, shuffle=True, random_state=seed).split(x):
        residuals[held_out] = y[held_out] - joint_mean(
            x[train], y[train], x[held_out], model, mode, config)
    return residuals


def feasible(y, bounds):
    h, low, high = bounds
    return (y[..., 0] >= h) & (y[..., 1] >= low) & (y[..., 1] <= high)


def scenarios(mean, residuals, bounds, config):
    sd = residuals.std(axis=0, ddof=1)
    # The same held-out recipe supplies both residuals of each observation scenario.
    prob = feasible(mean[:, None, :] + residuals, bounds).mean(axis=1)
    yield "point", 0., feasible(mean, bounds), prob
    for mult in config["margin_sd"]:
        h, lo, hi = bounds
        yield "margin", mult, feasible(mean, (h+mult*sd[0], lo+mult*sd[1], hi-mult*sd[1])), prob
    for threshold in config["joint_probability"]:
        yield "joint_probability", threshold, prob >= threshold, prob


def random_reference(hv, ok, n, fit_best, pool_best):
    """Exact uniform subset expectations at the model's per-task recommendation count."""
    if not n:
        return 0., 0., 0., np.nan, np.nan
    subsets = np.array(list(combinations(range(len(hv)), n)))
    selected = ok[subsets]
    best = np.where(selected, hv[subsets], -np.inf).max(axis=1)
    valid = np.isfinite(best)
    regret = np.mean(pool_best - best[valid]) if valid.any() else np.nan
    gain = np.mean(best[valid] - fit_best) if valid.any() and np.isfinite(fit_best) else np.nan
    return float(selected.sum(axis=1).mean()), float((valid & (best > fit_best)).mean()), float(valid.mean()), regret, gain

