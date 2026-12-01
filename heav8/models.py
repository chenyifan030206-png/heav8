"""Locked finite grids and train-local fitting."""
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import json
import os
import warnings

import numpy as np
import yaml
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern, RBF, WhiteKernel
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.svm import SVR

from .data import digest

GRID = yaml.safe_load(Path("configs/models.yaml").read_text())
def configurations(model):
    grid = GRID[model]
    return [dict(zip(grid,values,strict=True)) for values in product(*grid.values())]

class ProjectedMatern(Matern):
    def __init__(self, dimensions, length_scale=1.0, length_scale_bounds=(0.2,10)):
        self.dimensions = dimensions
        super().__init__(length_scale,length_scale_bounds,nu=1.5)

    def __call__(self, X, Y=None, eval_gradient=False):
        return super().__call__(X[:,self.dimensions], None if Y is None else Y[:,self.dimensions],
                                eval_gradient)

def gp_kernel(model, params, dimension):
    if model.startswith("M9"):
        w, i = params["w"], params["interaction"]
        additive = w*ProjectedMatern((0,2)) + (1-w)*ProjectedMatern((1,2))
        k = (0.75*additive + 0.25*ProjectedMatern((0,1,2))) if i else additive
        # Fixed kernel multipliers carry no free amplitude parameters.
        def fix(kernel):
            if isinstance(kernel, ConstantKernel):
                kernel.constant_value_bounds = "fixed"
            for attr in ("k1","k2"):
                if hasattr(kernel,attr):
                    fix(getattr(kernel,attr))
        fix(k)
    else:
        scale = np.ones(dimension) if params["ard"] else 1.0
        if params["shape"] == "rbf":
            k = RBF(scale,(0.2,10))
        else:
            k = Matern(scale,(0.2,10),nu={"m32":1.5,"m52":2.5}[params["shape"]])
    return ConstantKernel(1,(0.05,20))*k + WhiteKernel(0.03,(1e-4,0.5))

class ModelBlocked(RuntimeError):
    pass

def tabpfn(model,seed):
    catalog = Path("data/manifests/checkpoints.json")
    tag = {"M7":"v2","M8-Fast":"fast","M8":"full"}[model]
    if not catalog.exists():
        raise ModelBlocked("No official checkpoint manifest")
    entries = {item["tag"]:item for item in json.loads(catalog.read_text(encoding="utf-8-sig"))}
    entry = entries[tag]
    path = Path("data/raw/weights")/entry["name"]
    if entry["status"] != "DOWNLOADED" or not path.is_file():
        raise ModelBlocked(entry["status"])
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TABPFN_DISABLE_TELEMETRY"] = "1"
    try:
        from tabpfn import TabPFNRegressor
        from tabpfn.constants import ModelVersion
    except ImportError as error:
        raise ModelBlocked(f"Official TabPFN dependency unavailable: {error}") from error
    version = {"M7":"V2","M8-Fast":"V3_5_FAST","M8":"V3_5"}[model]
    return TabPFNRegressor.create_default_for_version(
        getattr(ModelVersion,version),model_path=path,
        device=os.environ.get("HEAV8_TABPFN_DEVICE","cpu"),random_state=seed)

def estimator(model, params, seed):
    if model == "M0":
        return DummyRegressor()
    if model == "M1":
        return Ridge(**params)
    if model == "M2":
        return make_pipeline(PolynomialFeatures(2,include_bias=False),Ridge(**params))
    if model == "M3":
        return SVR(**params)
    if model == "M4":
        return RandomForestRegressor(n_estimators=300,n_jobs=1,random_state=seed,**params)
    if model == "M5":
        from xgboost import XGBRegressor
        return XGBRegressor(tree_method="hist",objective="reg:squarederror",n_jobs=1,random_state=seed,**params)
    return tabpfn(model,seed)

@dataclass
class Fitted:
    x_scaler: StandardScaler
    y_scaler: StandardScaler
    keep: np.ndarray
    model: object
    gaussian: bool
    warnings: list
    jitter: float | None
    quantiles: np.ndarray | None = None
    structured: bool = False

    def predict(self,x):
        xt = self.x_scaler.transform(x)
        if self.structured:
            xt[:,~self.keep] = 0
        else:
            xt = xt[:,self.keep]
        if self.gaussian:
            mean,sd = self.model.predict(xt,return_std=True)
            sd *= self.y_scaler.scale_[0]
        else:
            if type(self.model).__module__.startswith("tabpfn"):
                levels = [.05,.10,.25,.75,.90,.95]
                output = self.model.predict(xt,output_type="main",quantiles=levels)
                mean = output["mean"]
                self.quantiles = np.column_stack(output["quantiles"])*self.y_scaler.scale_[0]+self.y_scaler.mean_[0]
            else:
                mean = self.model.predict(xt)
            sd = np.full(len(xt),np.nan)
        return self.y_scaler.inverse_transform(mean.reshape(-1,1)).ravel(), sd

def fit(x,y,model,params,seed):
    xs = StandardScaler().fit(x)
    ys = StandardScaler().fit(np.asarray(y).reshape(-1,1))
    keep = xs.var_ > 0
    # Keep canonical indexing while removing constant dimensions from the covariance.
    xt = xs.transform(x)[:,keep]
    structured = model.startswith("M9")
    if structured:
        xt = xs.transform(x)
        xt[:,~keep] = 0
    if not keep.any() and model != "M0":
        raise ValueError("No nonconstant training predictors")
    yt = ys.transform(np.asarray(y).reshape(-1,1)).ravel()
    gp = model == "M6" or model.startswith("M9")
    jitter = None
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        if gp:
            for jitter in (1e-8,1e-7,1e-6,1e-5):
                reg = GaussianProcessRegressor(gp_kernel(model,params,xt.shape[1]),
                                               alpha=jitter,n_restarts_optimizer=3,random_state=seed)
                try:
                    reg.fit(xt,yt)
                    break
                except np.linalg.LinAlgError as error:
                    warnings.warn(str(error),RuntimeWarning)
                    if jitter == 1e-5:
                        raise
        else:
            reg = estimator(model,params,seed)
            reg.fit(xt,yt)
    return Fitted(xs,ys,keep,reg,gp,[str(w.message) for w in captured],jitter,structured=structured)

def checkpoint_audit():
    path = Path("data/manifests/checkpoints.json")
    if path.exists():
        for item in json.loads(path.read_text(encoding="utf-8-sig")):
            if item["status"] == "DOWNLOADED":
                checkpoint = Path("data/raw/weights") / item["name"]
                if checkpoint.exists() and digest(checkpoint) != item["sha256"]:
                    raise ValueError(f"Checkpoint hash mismatch: {checkpoint.name}")




