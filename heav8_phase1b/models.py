"""Fold-local transformations and the frozen scalar model families."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os

import numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern, RBF, WhiteKernel
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.svm import SVR

from .data import INPUTS, digest

ALPHAS = (0.01, 0.1, 1, 10, 100)
GPS = tuple(("gp", kernel, shape) for kernel in ("matern15", "matern25", "rbf") for shape in ("iso", "ard"))
ST = GPS[0]
FAMILIES = {
    "Bmean": (("mean",),),
    "Blinear": tuple(("ridge", alpha) for alpha in ALPHAS[::-1]),
    "BRSM": tuple(("rsm", alpha) for alpha in ALPHAS[::-1]) + (("ols",),),
    "C0": GPS,
    "Bsvr": tuple(("svr", c, epsilon, gamma) for c in (0.3, 1, 3, 10)
                  for epsilon in (0.15, 0.05) for gamma in ("scale", 0.3, 1)),
    "Btab": (("tab", "fast"),),
}
FAST_SHA = "14e0b81285bca7a6d1ef121169f27f651f76dff49cad6c0b8779d5c836018550"
FULL_SHA = "ece4d67eadfea42eb0e610df5189bea60cb7f31073d81e9c7a019b76eacf0be3"


class ModelBlocked(RuntimeError):
    pass


def features(frame, study, kind="F1"):
    values = frame.loc[:, INPUTS[study]].to_numpy(dtype=np.float64)
    log_count = 3 if study == "D09" else values.shape[1]
    if not np.isfinite(values).all() or (values[:, :log_count] <= 0).any():
        raise ValueError("Expected finite positive process settings")
    if kind == "Fraw":
        return values
    result = values.copy()
    result[:, :log_count] = np.log(values[:, :log_count])
    if kind == "F2":
        result[:, 0] -= result[:, 1]
        result[:, 2] -= result[:, 1]
    elif kind != "F1":
        raise ValueError("Unknown process representation")
    return result


@dataclass
class Standardized:
    model: object
    x: StandardScaler
    y: StandardScaler
    varying: np.ndarray
    rank: int | None = None

    def predict(self, features):
        matrix = self.x.transform(features)[:, self.varying]
        if isinstance(self.model, GaussianProcessRegressor):
            mean, sd = self.model.predict(matrix, return_std=True)
        else:
            mean = self.model.predict(matrix)
            sd = np.full(len(matrix), np.nan)
        return self.y.inverse_transform(np.asarray(mean).reshape(-1, 1)).ravel(), sd * self.y.scale_[0]

    @property
    def info(self):
        if isinstance(self.model, GaussianProcessRegressor):
            return {"theta": self.model.kernel_.theta.tolist(),
                    "log_likelihood": float(self.model.log_marginal_likelihood_value_),
                    "jitter": self.model.alpha}
        if self.rank is not None:
            return {"rank": self.rank}
        return {}


@lru_cache(maxsize=4)
def verified_checkpoint(root, tag):
    name = "tabpfn-v3.5" + ("-fast" if tag == "fast" else "") + "-20260909.safetensors"
    path = Path(root) / "data/raw/weights" / name
    if not path.is_file():
        raise ModelBlocked(f"Missing official TabPFN weight: {name}")
    if digest(path) != (FAST_SHA if tag == "fast" else FULL_SHA):
        raise ModelBlocked("Official TabPFN SHA-256 mismatch")
    return path


def tab_model(root, seed, tag):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TABPFN_DISABLE_TELEMETRY"] = "1"
    try:
        import torch
        from tabpfn import TabPFNRegressor
        from tabpfn.constants import ModelVersion
    except ImportError as error:
        raise ModelBlocked("Official TabPFN runtime unavailable") from error
    torch.set_num_threads(1)
    path = verified_checkpoint(root, tag)
    version = ModelVersion.V3_5_FAST if tag == "fast" else ModelVersion.V3_5
    return TabPFNRegressor.create_default_for_version(version, model_path=path, device="cpu", random_state=seed)


def fit_scalar(x, y, cfg, seed, root):
    xscale = StandardScaler().fit(x)
    keep = xscale.var_ > 0
    if not keep.any():
        if cfg[0] != "mean":
            raise ValueError("No varying predictors in the training partition")
        keep[0] = True
    xt = xscale.transform(x)[:, keep]
    yscale = StandardScaler().fit(np.asarray(y).reshape(-1, 1))
    yt = yscale.transform(np.asarray(y).reshape(-1, 1)).ravel()
    kind = cfg[0]
    rank = None
    if kind == "gp":
        length = np.ones(xt.shape[1]) if cfg[2] == "ard" else 1.0
        covariance = (RBF(length, (0.2, 10)) if cfg[1] == "rbf"
                      else Matern(length, (0.2, 10), nu=1.5 if cfg[1] == "matern15" else 2.5))
        kernel = ConstantKernel(1.0, (0.05, 20)) * covariance + WhiteKernel(0.03, (0.0001, 0.5))
        for jitter in (1e-8, 1e-5):
            model = GaussianProcessRegressor(kernel=kernel, alpha=jitter, n_restarts_optimizer=3, random_state=seed)
            try:
                model.fit(xt, yt)
                return Standardized(model, xscale, yscale, keep)
            except np.linalg.LinAlgError:
                if jitter == 1e-5:
                    raise
    elif kind == "mean":
        model = DummyRegressor(strategy="mean")
    elif kind == "ridge":
        model = Ridge(alpha=cfg[1])
    elif kind == "ols" or kind == "rsm":
        poly = PolynomialFeatures(2, include_bias=False)
        terms = poly.fit_transform(xt)
        rank = int(np.linalg.matrix_rank(np.column_stack([np.ones(len(xt)), terms])))
        model = make_pipeline(poly, LinearRegression() if kind == "ols" else Ridge(alpha=cfg[1]))
    elif kind == "svr":
        model = SVR(C=cfg[1], epsilon=cfg[2], gamma=cfg[3])
    elif kind == "tab":
        model = tab_model(root, seed, cfg[1])
    else:
        raise ValueError(f"Unknown scalar model {cfg}")
    model.fit(xt, yt)
    return Standardized(model, xscale, yscale, keep, rank)
