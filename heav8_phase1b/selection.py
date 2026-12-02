"""Nested comparison, guarded sharing and fit provenance."""
from dataclasses import dataclass
from collections import OrderedDict
from hashlib import sha256
import time
import warnings

import numpy as np

from .data import AUX
from .models import FAMILIES, ST, ModelBlocked, fit_scalar
from .mogp import fit_multi
from .splits import derive, folds, mae

_SCALAR_FIT_CACHE = OrderedDict()


@dataclass
class Prediction:
    mean: np.ndarray
    sd: np.ndarray
    extra: dict


class Engine:
    def __init__(self, root, study, tab=True):
        self.root = root
        self.study = study
        self.tab = tab
        self.fit_log = []
        self.trials = []
        self.cache = {}

    def fit(self, fn, x, y, cfg, seed, groups, scope):
        digest = sha256(np.ascontiguousarray(x).tobytes() + np.ascontiguousarray(y).tobytes()).hexdigest()
        key = (fn.__name__, cfg, seed, tuple(groups), digest)
        item = {"scope": scope, "cfg": repr(cfg), "seed": seed, "groups": sorted(set(groups)),
                "input_sha256": digest, "n": len(x)}
        start = time.perf_counter()
        try:
            cache = _SCALAR_FIT_CACHE if fn.__name__ == "scalar" and cfg[0] == "gp" else self.cache
            if key in cache:
                model = cache[key]
                item["cached"] = True
            else:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    model = fn(x, y, cfg, seed)
                item["warnings"] = sorted({str(w.message) for w in caught})
                if cfg[0] != "tab":
                    cache[key] = model
                    if cache is _SCALAR_FIT_CACHE and len(cache) > 600:
                        cache.popitem(last=False)
                    elif cache is self.cache and len(cache) > 250:
                        cache.pop(next(iter(cache)))
            item.update(status="FIT", **model.info)
            return model
        except Exception as error:
            item.update(status="MODEL_BLOCKED" if isinstance(error, ModelBlocked) else "FAILED",
                        error=f"{type(error).__name__}: {error}")
            raise
        finally:
            self.fit_log.append(dict(item, seconds=time.perf_counter() - start))

    def scalar(self, x, y, cfg, seed):
        return fit_scalar(x, y, cfg, seed, self.root)

    def multi(self, x, y, cfg, seed):
        return fit_multi(x, y, cfg[1], cfg[2], seed, self.root)

    def cascade(self, x, y, groups, test, cfg, seed, cross_seed, scope, details=False):
        _, indices, downstream, upstream_cfg = cfg
        if len(set(groups)) < 3:
            raise ValueError("INFEASIBLE: fewer than three groups for cascade cross-fit")
        z = np.empty((len(x), len(indices)))
        forecast = np.empty((len(test), len(indices)))
        deviations = np.empty_like(forecast)
        for col, target in enumerate(indices):
            for k, (tr, va) in enumerate(folds(groups, 3, cross_seed)):
                if set(groups[tr]) & set(groups[va]):
                    raise AssertionError("Overlapping groups in cross-fit")
                part = self.fit(self.scalar, x[tr], y[tr, target], upstream_cfg,
                                derive(seed, 1, k), groups[tr],
                                dict(scope, role="cross_fit", target=int(target),
                                     heldout=sorted(set(groups[va]))))
                z[va, col] = part.predict(x[va])[0]
            upstream = self.fit(self.scalar, x, y[:, target], upstream_cfg, derive(seed, 2), groups,
                                dict(scope, role="full_upstream", target=int(target)))
            forecast[:, col], deviations[:, col] = upstream.predict(test)
        stage = self.fit(self.scalar, np.column_stack([x, z]), y[:, 0], downstream,
                         derive(seed, 3), groups, dict(scope, role="downstream"))
        mean, conditional_sd = stage.predict(np.column_stack([test, forecast]))
        extra = {"auxiliary_predictions": forecast.tolist()}
        if details and np.all(np.isfinite(deviations)):
            rng = np.random.default_rng(derive(seed, 256))
            latent = rng.normal(forecast, deviations, size=(256, *forecast.shape))
            xx = np.tile(test, (256, 1))
            mc_mean, mc_sd = stage.predict(np.column_stack([xx, latent.reshape(-1, len(indices))]))
            sampled = mc_mean if not np.all(np.isfinite(mc_sd)) else rng.normal(mc_mean, mc_sd)
            sampled = sampled.reshape(256, len(test))
            extra.update(mc_mean=sampled.mean(axis=0).tolist(),
                         mc_lo=np.quantile(sampled, .05, axis=0).tolist(),
                         mc_hi=np.quantile(sampled, .95, axis=0).tolist())
        return Prediction(mean, np.full(len(test), np.nan), extra)

    def predict(self, x, y, groups, test, cfg, seed, cross_seed, scope, details=False):
        scope = dict(scope)
        if cfg[0] == "cascade":
            return self.cascade(x, y, groups, test, cfg, seed, cross_seed, scope, details)
        if cfg[0] == "mogp":
            indices = [0, *cfg[3]]
            model = self.fit(self.multi, x, y[:, indices], cfg, seed, groups, scope)
            mean, sd = model.predict(test)
            return Prediction(mean[:, 0], sd[:, 0], {"auxiliary_predictions": mean[:, 1:].tolist()})
        if cfg[0] == "oracle":
            _, use, scalar = cfg
            tx, vx = test
            reduced = y[:, 1:2] if use == "O1" else np.column_stack([x, y[:, 1:]])
            x_test = vx[:, :1] if use == "O1" else np.column_stack([tx, vx])
            fitted = self.fit(self.scalar, reduced, y[:, 0], scalar, seed, groups, scope)
            mean, sd = fitted.predict(x_test)
            return Prediction(mean, sd, {})
        if cfg[0] == "tab" and not self.tab:
            raise ModelBlocked("TabPFN intentionally disabled for this execution")
        model = self.fit(self.scalar, x, y[:, 0], cfg, seed, groups, scope)
        mean, sd = model.predict(test)
        if cfg[0] == "ols":
            return Prediction(mean, sd, {"rank": model.rank,
                                         "terms": (model.varying.sum() + 1) * (model.varying.sum() + 2) // 2})
        return Prediction(mean, sd, {})

    def inner(self, x, y, groups, configs, seed, outer, phase, oracle=None):
        values = {}
        partitions = list(folds(groups, 3, derive(seed, outer, 1)))
        for cfg in configs:
            oof = np.full(len(x), np.nan)
            errors = []
            eligible = True
            for index, (tr, va) in enumerate(partitions):
                inner_seed = derive(seed, outer, 5, index)
                val = x[va] if cfg[0] != "oracle" else (x[va], oracle[va])
                columns = y[tr] if cfg[0] != "oracle" else np.column_stack([y[tr, 0], oracle[tr]])
                scope = {"phase":phase, "outer":outer, "inner":index, "validation_groups":sorted(set(groups[va]))}
                try:
                    pred = self.predict(x[tr], columns, groups[tr], val, cfg, inner_seed,
                                        derive(seed, outer, 2, index), scope)
                    oof[va] = pred.mean
                    error = mae(y[va, 0], pred.mean, groups[va])
                    diagnostic = cfg[0] == "ols" and pred.extra["rank"] < pred.extra["terms"]
                    eligible &= not diagnostic
                    self.trials.append(dict(scope, cfg=repr(cfg), status="RANK_DIAGNOSTIC" if diagnostic else "OK",
                                            mae=error, **pred.extra) if cfg[0]=="ols" else
                                       dict(scope, cfg=repr(cfg), status="OK", mae=error))
                except Exception as error:
                    status = "MODEL_BLOCKED" if isinstance(error, ModelBlocked) else (
                        "INFEASIBLE" if "INFEASIBLE" in str(error) else "FAILED")
                    errors.append(str(error))
                    self.trials.append(dict(scope, cfg=repr(cfg), status=status,
                                            error=f"{type(error).__name__}: {error}"))
            if not errors and np.isfinite(oof).all():
                values[cfg] = (mae(y[:,0], oof, groups), oof, eligible)
        return values


def winner(order, values, require_eligible=True):
    valid = [cfg for cfg in order if cfg in values and (values[cfg][2] or not require_eligible)]
    if not valid:
        return None
    best = min(values[cfg][0] for cfg in valid)
    return next(cfg for cfg in valid if values[cfg][0] <= best * 1.01 + 1e-12)


def improves(candidate, baseline):
    return baseline > 0 and (baseline - candidate) / baseline >= 0.03 - 1e-12


def mixture(c0, c1, weight):
    if weight == 0:
        return c0
    extra = {}
    for field in ("mc_mean", "mc_lo", "mc_hi"):
        if field in c1.extra:
            extra[field] = ((1-weight)*c0.mean + weight*np.asarray(c1.extra[field])).tolist()
    return Prediction((1-weight)*c0.mean + weight*c1.mean, np.full(len(c0.mean), np.nan), extra)


def shared_configs(indices, upstream=ST):
    cascades = [("cascade", ix, shape, upstream) for ix in indices
                for shape in (("ridge", .1), ("ridge", 1), ("ridge", 10), ST)]
    joint = [("mogp", s, penalty, ix) for s, penalty in
             ((0, 0), (.25, 10), (1, 10), (.25, 1), (1, 1)) for ix in indices]
    return cascades, joint


def execute(engine, x, y, groups, xt, seed, outer, *, phase="main", oracles=None, details=False,
            baseline_only=False, four=False, ablations=False, with_full=False, auxiliary_control=False):
    scope = {"phase":phase, "outer":outer, "inner":None}
    final_seed = derive(seed, outer, 5)
    cross_seed = derive(seed, outer, 3)
    results = {}
    decisions = {}
    if four:
        for name, cfg in (("Blinear",("ridge",1)), ("C0",ST)):
            results[name] = engine.predict(x, y, groups, xt, cfg, final_seed, cross_seed, scope)
            decisions[name] = repr(cfg)
        results["BASE"] = results["Blinear"]
        for name in ("C2","C3","SELECT"):
            results[name] = results["C0"]
            decisions[name] = "DEFAULT_NO_SELECTION"
        try:
            cfg = ("cascade", (1,), ("ridge", 1), ST)
            results["C1"] = engine.predict(x, y, groups, xt, cfg, final_seed, cross_seed, scope)
            decisions["C1"] = repr(cfg)
        except Exception as error:
            decisions["C1"] = f"INFEASIBLE_OR_FAILED:{error}"
        return results, decisions
    baseline_order = [cfg for configs in FAMILIES.values() for cfg in configs]
    if auxiliary_control:
        baseline_order = list(FAMILIES["C0"])
    indices = [(1,), tuple(range(1, len(AUX[engine.study]) + 1))]
    indices = list(dict.fromkeys(indices))
    cascades, joint = shared_configs(indices)
    if auxiliary_control:
        joint = []
    chosen_ablations = []
    if ablations:
        chosen_ablations += [("C1_ridge_upstream", shared_configs(indices, ("ridge", 1))[0])]
        if engine.study == "D04":
            chosen_ablations += [("C2_porosity", shared_configs([(1, 2, 3)])[0])]
    extra_cfg = [cfg for _, configs in chosen_ablations for cfg in configs]
    extra_tab = [("tab","full")] if with_full else []
    candidates = baseline_order + extra_tab + ([] if baseline_only else cascades + joint + extra_cfg)
    values = engine.inner(x, y, groups, candidates, seed, outer, phase)
    choices = {name: winner(configs, values, require_eligible=name != "BRSM")
               for name, configs in FAMILIES.items()}
    choices["BRSM_OLS"] = ("ols",) if ("ols",) in values else None
    choices["BRSM_Ridge"] = winner(FAMILIES["BRSM"][:-1], values)
    choices["BASE"] = winner(baseline_order, values)
    if with_full:
        choices["Btab_full"] = ("tab","full") if ("tab","full") in values else None
    fitted = {}

    def predict(cfg):
        if cfg not in fitted:
            try:
                fitted[cfg] = engine.predict(x, y, groups, xt, cfg, final_seed, cross_seed, scope, details)
            except Exception as error:
                decisions["fit_failed_" + repr(cfg)] = f"{type(error).__name__}:{error}"
                fitted[cfg] = None
        return fitted[cfg]

    for name, cfg in choices.items():
        if cfg is not None and (p := predict(cfg)) is not None:
            results[name] = p
        decisions[name] = repr(cfg) if cfg else "MODEL_BLOCKED_OR_INFEASIBLE"
    if baseline_only:
        return results, decisions
    c0_cfg = choices["C0"]
    if c0_cfg not in values or "C0" not in results or choices["BASE"] not in values or "BASE" not in results:
        return results, decisions
    c0_score, c0_fit, _ = values[c0_cfg]
    c0 = results["C0"]
    c1_cfg = winner(cascades, values)
    if c1_cfg is not None and (p := predict(c1_cfg)) is not None:
        results["C1"] = p
    decisions["C1"] = repr(c1_cfg) if c1_cfg else "INFEASIBLE"

    def gate_cascade(configs, name):
        comparisons = [(c0_score, 0.0, None)]
        for weight in (.25,.5,.75,1.):
            for cfg in configs:
                if cfg in values:
                    score = mae(y[:,0], (1-weight)*c0_fit + weight*values[cfg][1], groups)
                    engine.trials.append(dict(scope, cfg=repr(cfg), status="GATE_VALIDATION",
                                              family=name, weight=weight, mae=score))
                    comparisons.append((score, weight, cfg))
        best_score = min(row[0] for row in comparisons)
        selected = next(row for row in comparisons if row[0] <= best_score*1.01+1e-12)
        score, weight, cfg = selected
        if not improves(score, c0_score) or (weight and predict(cfg) is None):
            score, weight, cfg = c0_score, 0.0, None
        results[name] = mixture(c0, predict(cfg) if cfg else None, weight)
        decisions[name] = {"lambda":weight, "cfg":repr(cfg), "mae":score,
                           "reason":"shared" if weight else "fallback_or_tie"}
        return score

    c2_score = gate_cascade(cascades, "C2")
    if auxiliary_control:
        return {name: result for name, result in results.items() if name in {"C0", "C1", "C2"}}, decisions
    if ablations:
        for i, ix in enumerate(indices):
            gate_cascade([cfg for cfg in cascades if cfg[1] == ix], f"C2_aux{i+1}")
        for name, configs in chosen_ablations:
            if name == "C2_porosity":
                gate_cascade(configs, name)
            else:
                cfg = winner(configs, values)
                if cfg is not None and (p := predict(cfg)) is not None:
                    results[name] = p
                    decisions[name] = repr(cfg)

    for name, cfgs in (("C3_raw", joint), ("C3_ST", [c for c in joint if not c[1]]),
                       ("C3_nogate", [c for c in joint if c[1]])):
        cfg = winner(cfgs, values)
        if cfg is not None and (p := predict(cfg)) is not None:
            results[name] = p
        decisions[name] = repr(cfg) if cfg else "INFEASIBLE_OR_FAILED"
    c3_cfg = winner(joint, values)
    c3_score = c0_score
    results["C3"] = c0
    decisions["C3"] = {"fallback":True, "cfg":repr(c3_cfg), "mae":c0_score}
    if c3_cfg is not None and c3_cfg[1] > 0 and improves(values[c3_cfg][0], c0_score) and "C3_raw" in results:
        c3_score = values[c3_cfg][0]
        results["C3"] = results["C3_raw"]
        decisions["C3"] = {"fallback":False, "cfg":repr(c3_cfg), "mae":c3_score}
    base_score = values[choices["BASE"]][0]
    ordered = [("BASE", base_score), ("C2", c2_score), ("C3", c3_score)]
    best = min(score for _, score in ordered)
    chosen, score = next(row for row in ordered if row[1] <= best*1.01+1e-12)
    if not improves(score, base_score):
        chosen, score = "BASE", base_score
    results["SELECT"] = results[chosen]
    decisions["SELECT"] = {"family":chosen, "mae":score, "baseline_mae":base_score}

    if oracles is not None:
        observed_train, observed_test = oracles
        for name in ("O1","O2","O2_A3") if engine.study == "D04" else ("O1","O2"):
            n = len(AUX[engine.study]) + (name == "O2_A3")
            for method, options in (("ridge",FAMILIES["Blinear"]), ("gp",(ST,))):
                cfgs = [("oracle", name, cfg) for cfg in options]
                observed = observed_train[:, :n]
                trials = engine.inner(x, y, groups, cfgs, seed, outer, phase, oracle=observed)
                cfg = winner(cfgs, trials)
                if cfg is not None:
                    p = engine.predict(x, np.column_stack([y[:,0], observed]), groups,
                                       (xt,observed_test[:, :n]), cfg, final_seed, cross_seed, scope)
                    results[name + "_" + method] = p
                    decisions[name + "_" + method] = repr(cfg)
        results["F1_gp_matched"] = predict(ST)
    return results, decisions
