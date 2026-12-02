"""Exact low-rank multi-output GP with independent task residuals."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import minimize
from scipy.spatial.distance import cdist
from sklearn.preprocessing import StandardScaler

from .models import ST, fit_scalar


def matern(distance, length):
    z = np.sqrt(3.0) * distance / length
    exp = np.exp(-z)
    return (1.0 + z) * exp, z**2 * exp


def components(theta, distance, task, n_tasks):
    independent = np.exp(theta[1:1 + 3 * n_tasks].reshape(n_tasks, 3))
    loading = theta[1 + 3 * n_tasks:]
    shared, shared_gradient = matern(distance, np.exp(theta[0]))
    outer = np.outer(loading[task], loading[task])
    return independent, loading, shared, shared_gradient, outer


def covariance(theta, distance, task, n_tasks, jitter):
    independent, loading, shared, shared_gradient, outer = components(theta, distance, task, n_tasks)
    cov = outer * shared
    cov.flat[::len(cov) + 1] += independent[task, 2] + jitter
    blocks = []
    for i, (variance, length, noise) in enumerate(independent):
        idx = np.flatnonzero(task == i)
        block = np.ix_(idx, idx)
        correlation, dl = matern(distance[block], length)
        k = variance * correlation
        cov[block] += k
        blocks.append((idx, block, k, variance * dl, noise))
    return cov, blocks, loading, shared, outer * shared_gradient


def objective(theta, distance, task, n_tasks, values, jitter, penalty):
    cov, blocks, loading, shared, shared_grad = covariance(theta, distance, task, n_tasks, jitter)
    chol = cho_factor(cov, lower=True, check_finite=False)
    gain = cho_solve(chol, values, check_finite=False)
    inverse = cho_solve(chol, np.eye(len(values)), check_finite=False)
    adj = 0.5 * (inverse - np.outer(gain, gain))
    loss = float(0.5 * values @ gain + np.log(chol[0].diagonal()).sum() +
                 len(values) * np.log(2 * np.pi) / 2 + penalty * loading @ loading)
    grad = [float(np.sum(adj * shared_grad))]
    for idx, block, k, dl, noise in blocks:
        grad.extend([np.sum(adj[block] * k), np.sum(adj[block] * dl), noise * adj[idx, idx].sum()])
    by_row = 2 * ((adj * shared) @ loading[task])
    grad.extend(np.bincount(task, weights=by_row, minlength=n_tasks) + 2 * penalty * loading)
    return loss, np.asarray(grad)


@dataclass
class Independent:
    models: list

    def predict(self, x):
        predictions = [model.predict(x) for model in self.models]
        return tuple(np.column_stack(items) for items in zip(*predictions))

    @property
    def info(self):
        return {"per_task": [model.info for model in self.models], "s": 0}


@dataclass
class MultiGP:
    scaler: StandardScaler
    keep: np.ndarray
    means: np.ndarray
    scales: np.ndarray
    train: np.ndarray
    tasks: np.ndarray
    theta: np.ndarray
    chol: tuple
    gain: np.ndarray
    info: dict

    def predict(self, x):
        xt = self.scaler.transform(x)[:, self.keep]
        distances = cdist(xt, self.train)
        n_tasks = len(self.means)
        shared = matern(distances, np.exp(self.theta[0]))[0]
        values, deviations = [], []
        for i, (amp, length, noise) in enumerate(np.exp(self.theta[1:1+3*n_tasks].reshape(n_tasks,3))):
            load = self.theta[1+3*n_tasks:]
            cross = shared * load[i] * load[self.tasks]
            belongs = self.tasks == i
            cross[:, belongs] += amp * matern(distances[:, belongs], length)[0]
            variance = amp + noise + load[i]**2 - np.sum(cross * cho_solve(self.chol, cross.T).T, axis=1)
            values.append(cross @ self.gain * self.scales[i] + self.means[i])
            deviations.append(np.sqrt(np.maximum(variance, 0)) * self.scales[i])
        return np.column_stack(values), np.column_stack(deviations)


def fit_multi(x, y, s, penalty, seed, root):
    if s == 0:
        models = []
        for col in y.T:
            keep = np.isfinite(col)
            models.append(fit_scalar(x[keep], col[keep], ST, seed, root))
        return Independent(models)
    scaler = StandardScaler().fit(x)
    keep = scaler.var_ > 0
    if not keep.any():
        raise ValueError("No varying GP predictors")
    scaled = scaler.transform(x)[:, keep]
    means = np.nanmean(y, axis=0)
    scales = np.nanstd(y, axis=0)
    if not np.isfinite(means).all():
        raise ValueError("An output has no training observations")
    scales[scales == 0] = 1
    standardized = (y - means) / scales
    samples, task = np.where(np.isfinite(standardized))
    xt = scaled[samples]
    values = standardized[samples, task]
    n_tasks = y.shape[1]
    distances = cdist(xt, xt)
    bounds = np.asarray([(np.log(0.2), np.log(10))] +
                        [(np.log(0.05), np.log(20)), (np.log(0.2), np.log(10)),
                         (np.log(0.0001), np.log(0.5))] * n_tasks + [(-np.sqrt(s), np.sqrt(s))] * n_tasks)
    initial = np.r_[0., np.tile([0., 0., np.log(0.03)], n_tasks), np.full(n_tasks, min(0.1, np.sqrt(s)))]
    filled = np.nan_to_num(standardized, nan=0.)
    design = np.c_[np.ones(len(x)), scaled]
    residual = filled - design @ np.linalg.lstsq(design, filled, rcond=None)[0]
    direction = np.linalg.eigh(residual.T @ residual)[1][:, -1]
    direction *= -1 if direction[0] < 0 else 1
    rng = np.random.default_rng(seed)
    starts = [initial]
    for restart in range(3):
        pars = initial.copy()
        pars[:1+3*n_tasks] = rng.uniform(bounds[:1+3*n_tasks, 0], bounds[:1+3*n_tasks, 1])
        pars[-n_tasks:] = (0.15 * direction if restart == 0
                          else np.full(n_tasks, -0.1) if restart == 1
                          else np.where(np.arange(n_tasks) % 2, -0.1, 0.1))
        starts.append(pars)
    for jitter in (1e-8, 1e-5):
        solutions = []
        for pars in starts:
            try:
                sol = minimize(objective, pars, args=(distances, task, n_tasks, values, jitter, penalty),
                               method="L-BFGS-B", jac=True, bounds=bounds, options={"maxiter": 200})
                if np.isfinite(sol.fun):
                    solutions.append(sol)
            except (np.linalg.LinAlgError, FloatingPointError):
                continue
        if solutions:
            best = min(solutions, key=lambda sol: sol.fun)
            cov = covariance(best.x, distances, task, n_tasks, jitter)[0]
            chol = cho_factor(cov, lower=True, check_finite=False)
            gain = cho_solve(chol, values, check_finite=False)
            info = {"s": s, "penalty": penalty, "theta": best.x.tolist(), "objective": float(best.fun),
                    "success": bool(best.success), "restart_status": [int(sol.status) for sol in solutions],
                    "boundary_count": int(np.isclose(best.x[:,None], bounds, atol=1e-5).any(axis=1).sum()),
                    "jitter": jitter}
            return MultiGP(scaler, keep, means, scales, xt, task, best.x, chol, gain, info)
    raise np.linalg.LinAlgError("All exact MOGP factorizations failed")
