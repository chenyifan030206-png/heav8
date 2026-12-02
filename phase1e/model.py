"""Small-data estimators with training-only scaling and calibrated source hypotheses."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import softmax
from scipy.spatial.distance import cdist
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, WhiteKernel
from sklearn.preprocessing import StandardScaler


def gp(x, y):
    return GaussianProcessRegressor(
        kernel=Matern(length_scale=1.5, nu=1.5) + WhiteKernel(0.08),
        optimizer=None, normalize_y=True,
    ).fit(x, y)


def coordinates(x, aligned):
    if x.shape[1] == 6:
        # Ti Table 1: P, v, hatch, layer, post-heat Celsius, hours. Beam size unavailable.
        if not np.isfinite(x).all() or np.any(x[:, :4] <= 0) or np.any(x[:, 4:] < 0):
            raise ValueError("Invalid LPBF conditions")
        if not aligned:
            return x
        power, speed, hatch, layer, temp, hours = x.T
        return np.column_stack([np.log(power/(speed*hatch*layer)), np.log(speed), temp, hours])

    # Canonical inputs P (W), v (mm/s), d (mm), h and t (mm) or q (g/min).
    route = 4 if x.shape[1] == 7 else x.shape[1]
    if route not in (4, 5) or not np.isfinite(x).all() or np.any(x[:, :route] <= 0):
        raise ValueError("Incomplete or non-positive process coordinates")
    if not aligned:
        return x
    power, speed, spot, *rest = x[:, :route].T
    if route == 5:
        hatch, layer = rest
        return np.log(np.column_stack([power/(speed*hatch*layer), spot/speed, hatch/spot, layer/spot]))
    (feed,) = rest
    proxy = np.log(np.column_stack([power/speed, feed/(60*speed), spot/speed, power/(np.pi*spot**2/4)]))
    return np.column_stack([proxy, x[:, route:]])


def kernel(x, z):
    return Matern(length_scale=1.5, nu=1.5)(x, z)


def bayes_component(x, y, q, source, query_source, alpha, anchor_noise):
    k = kernel(x, x) + 4 + np.outer(source, source)
    covariance = k + np.eye(len(x))*0.08
    covariance[alpha, alpha] += anchor_noise**2
    cross = kernel(q, x) + 4 + np.outer(query_source, source)
    solver = cho_factor(covariance)
    error = y - source
    pred = query_source + cross @ cho_solve(solver, error)
    variance = 5 + query_source**2 - np.sum(cross * cho_solve(solver, cross.T).T, axis=1)
    evidence = -0.5 * error @ cho_solve(solver, error) - np.log(np.diag(solver[0])).sum()
    return pred, np.maximum(variance, 0), evidence


def rank_weights(source_draws, loo, y, target_draws):
    """RGPE ranking loss, target LOO by focal point, uniform tie splitting."""
    signs = y[:, None] < y[None, :]
    distinct = y[:, None] != y[None, :]
    losses = []
    for sample in source_draws:
        ranks = sample[:, :, None] < sample[:, None, :]
        losses.append(np.count_nonzero((ranks != signs) & distinct, axis=(1, 2)))
    target_signs = loo[:, :, :, 0] < loo[:, :, :, 1]
    losses.append(np.count_nonzero((target_signs != signs) & distinct, axis=(1, 2)))
    candidates = np.column_stack(losses)
    wins = candidates == candidates.min(axis=1, keepdims=True)
    weights = (wins / wins.sum(axis=1, keepdims=True)).mean(axis=0)
    return weights @ np.asarray(target_draws), weights


def evaluate(x, y, q, sources, seed, anchor_noise=0, source_factory=None):
    scale = StandardScaler().fit(x)
    x, q = scale.transform(x), scale.transform(q)
    center, spread = y.mean(), max(y.std(), 1e-8)
    y = (y-center)/spread
    # Choose the train point nearest the training feature centroid.
    anchor = np.argmin(np.sum(x*x, axis=1))
    zero, query_zero = np.zeros(len(x)), np.zeros(len(q))
    pred, _, ev = bayes_component(x, y, q, zero, query_zero, anchor, anchor_noise/spread)
    components, log_likelihoods = [pred], [ev]
    raw_adjustments, source_samples, source_means = [], [], []
    unanchored, unanchored_log_likelihoods = [pred], [ev]
    pfn_components, pfn_log_likelihoods = [pred], [ev]
    rng = np.random.default_rng(seed)
    for sx, sy in sources:
        sx = scale.transform(sx)
        expert = gp(sx, sy)
        source_mean, source_cov = expert.predict(x, return_cov=True)
        source_queries = expert.predict(q)
        source_samples.append(rng.multivariate_normal(source_mean, source_cov + np.eye(len(x))*1e-10, size=128))
        source_means.append(source_queries)
        discrepancy = y - (source_mean-center)/spread
        raw_adjustments.append((source_queries-center)/spread + gp(x, discrepancy).predict(q))
        support = np.exp(-0.5 * np.min(cdist(sx, x), axis=0)**2)
        q_support = np.exp(-0.5 * np.min(cdist(sx, q), axis=0)**2)
        at_anchor = source_mean[anchor]
        f = (source_mean-at_anchor)*support/spread
        fq = (source_queries-at_anchor)*q_support/spread
        pred, _, ev = bayes_component(x, y, q, f, fq, anchor, anchor_noise/spread)
        components.append(pred)
        log_likelihoods.append(ev)
        f = (source_mean-center)*support/spread
        fq = (source_queries-center)*q_support/spread
        pred, _, ev = bayes_component(x, y, q, f, fq, anchor, anchor_noise/spread)
        unanchored.append(pred)
        unanchored_log_likelihoods.append(ev)
        if source_factory is not None:
            pfn = source_factory(seed).fit(sx, sy)
            predictions = pfn.predict(np.vstack([x, q]))
            at_anchor = predictions[anchor]
            f = (predictions[:len(x)]-at_anchor)*support/spread
            fq = (predictions[len(x):]-at_anchor)*q_support/spread
            pred, _, ev = bayes_component(x, y, q, f, fq, anchor, anchor_noise/spread)
            pfn_components.append(pred)
            pfn_log_likelihoods.append(ev)
    direct = gp(x, y).predict(q)
    result = {"independent_gp": direct, "bayes_no_transfer": components[0]}
    meta = {"anchor_index": int(anchor), "p_no_transfer": 1.0, "rgpe_target_weight": 1.0}
    if sources:
        priors = np.array([0.5] + [0.5/len(sources)]*len(sources))
        weights = softmax(np.log(priors) + log_likelihoods)
        result["anchor_probability"] = weights @ np.array(components)
        result["absolute_probability"] = softmax(np.log(priors) + unanchored_log_likelihoods) @ np.array(unanchored)
        if source_factory is not None:
            pfn_weights = softmax(np.log(priors) + pfn_log_likelihoods)
            result["pfn_anchor_probability"] = pfn_weights @ np.array(pfn_components)
            meta["pfn_no_transfer"] = float(pfn_weights[0])
        result["anchor_no_fallback"] = softmax(log_likelihoods[1:]) @ np.array(components[1:])
        result["ordinary_residual"] = np.mean(raw_adjustments, axis=0)
        # Draw joint predictions at each focal LOO fold. Use consistent ranks within draws.
        loo = np.empty((128, len(x), len(x), 2))
        for i in range(len(x)):
            keep = np.arange(len(x)) != i
            m, covariance = gp(x[keep], y[keep]).predict(x, return_cov=True)
            draws = rng.multivariate_normal(m, covariance + np.eye(len(x))*1e-10, size=128)
            loo[:, i, :, 0], loo[:, i, :, 1] = draws[:, i, None], draws
        rgpe, w = rank_weights(source_samples, loo, y, source_means + [direct*spread+center])
        result["rgpe_local"] = (rgpe-center)/spread
        meta.update(p_no_transfer=float(weights[0]), rgpe_target_weight=float(w[-1]))
    return {k: v*spread+center for k, v in result.items()}, meta
