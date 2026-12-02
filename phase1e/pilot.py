"""Run fixed few-shot splits with independent source and target label access."""
import argparse
import csv
import json
import time
import traceback
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from .model import coordinates, evaluate

SEEDS = (419, 1423, 2339, 3761, 5261)
ROOT = Path(__file__).resolve().parent
CASES = ("compatible", "absolute_shift", "reversed", "unrelated", "low_support", "noisy_anchor")


def partition(groups, seed):
    order = np.random.default_rng(seed).permutation(np.unique(groups))
    if len(order) <= 8:
        raise ValueError("At least nine independent groups required")
    return {n: (np.isin(groups, order[:n]), np.isin(groups, order[8:])) for n in (4, 8)}


def score(pred, y):
    err = pred-y
    return dict(MAE=float(np.mean(abs(err))), RMSE=float(np.sqrt(np.mean(err**2))),
                R2=float(1 - (err @ err) / np.sum((y-y.mean())**2)) if y.std() else None,
                spearman=float(spearmanr(pred, y).statistic) if pred.std() and y.std() else None)


def synthetic(case):
    rng = np.random.default_rng(193)
    target = rng.uniform(.65, 1.35, (24, 4))
    source = rng.uniform(1.8, 2.8, (36, 4)) if case == "low_support" else rng.uniform(.61, 1.39, (36, 4))
    def f(x):
        return 3*np.sin(2*np.log(x[:, 0]/x[:, 1])) + np.log(x[:, 3]/x[:, 1])
    response = f(source)
    if case == "absolute_shift":
        response += 30
    if case == "reversed":
        response = -response
    if case == "unrelated":
        response = rng.normal(0, 1, len(source))
    return target, f(target), np.arange(len(target)), [(source, response)]


def predict_split(x, y_train, query, sources, seed, aligned, anchor_noise=0, source_factory=None):
    return evaluate(coordinates(x, aligned), y_train, coordinates(query, aligned),
                    [(coordinates(sx, aligned), sy) for sx, sy in sources], seed, anchor_noise, source_factory)


def rows(case, target, outcome, groups, sources, tab, run_type, label="function"):
    # Only this evaluator owns y_test. All learners receive labelled train groups and evaluation inputs.
    for seed in SEEDS:
        for n, (train, test) in partition(groups, seed).items():
            if set(groups[train]) & set(groups[test]):
                raise AssertionError("Group leakage")
            for aligned in (False, True):
                x, q, y = target[train], target[test], outcome[train].copy()
                with_noise = 0
                if case == "noisy_anchor":
                    from sklearn.preprocessing import StandardScaler
                    z = StandardScaler().fit_transform(coordinates(x, aligned))
                    anchor = np.argmin(np.sum(z*z, axis=1))
                    y[anchor] += 2.5
                    with_noise = 2.5
                started = time.perf_counter()
                results, meta = predict_split(x, y, q, sources, seed, aligned, with_noise)
                if tab is not None and sources:
                    try:
                        with_pfn, pfn_meta = predict_split(x, y, q, sources, seed, aligned, with_noise, tab)
                        results["pfn_anchor_probability"] = with_pfn["pfn_anchor_probability"]
                        meta.update(pfn_no_transfer=pfn_meta["pfn_no_transfer"])
                    except Exception:
                        (ROOT/"local"/"tabpfn_failures.log").open("a", encoding="utf-8").write(traceback.format_exc())
                        results["pfn_anchor_probability"] = None
                elapsed = time.perf_counter()-started
                anchor_id = str(groups[train][meta["anchor_index"]])
                if tab is not None:
                    try:
                        started = time.perf_counter()
                        fitted = tab(seed).fit(coordinates(x, aligned), y)
                        results["independent_tabpfn"] = fitted.predict(coordinates(q, aligned))
                        tab_time = time.perf_counter()-started
                    except Exception:
                        (ROOT/"local"/"tabpfn_failures.log").open("a", encoding="utf-8").write(traceback.format_exc())
                        results["independent_tabpfn"] = None
                        tab_time = time.perf_counter()-started
                baseline = score(results["independent_gp"], outcome[test])["MAE"]
                for model, pred in results.items():
                    measures = score(pred, outcome[test]) if pred is not None else dict.fromkeys(("MAE","RMSE","R2","spearman"))
                    yield dict(evidence=run_type, case=case, outcome=label, seed=seed, n_train=n,
                               n_test=int(test.sum()), coordinates="physical" if aligned else "raw",
                               model=model, status="OK" if pred is not None else "BLOCKED",
                               anchor_group=anchor_id, p_no_transfer={"anchor_probability":meta["p_no_transfer"],
                                              "pfn_anchor_probability":meta.get("pfn_no_transfer", "")}.get(model, ""),
                               rgpe_target_weight=meta["rgpe_target_weight"] if model=="rgpe_local" else "",
                               delta_MAE=None if pred is None else measures["MAE"]-baseline,
                               seconds=tab_time if model=="independent_tabpfn" else elapsed,
                               **measures), None if pred is None else (groups[test], outcome[test], pred)


def write(name, data):
    with (ROOT/name).open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def summarize(metrics):
    buckets = {}
    for r in metrics:
        key = tuple(r[k] for k in ("evidence", "case", "outcome", "coordinates", "model", "n_train"))
        buckets.setdefault(key, []).append(r)
    curve = []
    for key, values in buckets.items():
        maes = [r["MAE"] for r in values if r["MAE"] is not None]
        curve.append(dict(zip(("evidence","case","outcome","coordinates","model","n_train"), key),
                          seeds_ok=len(maes), median_MAE=np.median(maes) if maes else None,
                          min_MAE=min(maes) if maes else None, max_MAE=max(maes) if maes else None))
    return curve


def pilot(tab=None, real=None):
    (ROOT/"local").mkdir(exist_ok=True)
    metrics, predictions = [], []
    jobs = [(case, *synthetic(case), "SYNTHETIC", "function") for case in CASES]
    if real is not None:
        jobs.extend(real)
    for case, x, y, groups, sources, run_type, label in jobs:
        for metric, values in rows(case, x, y, groups, sources, tab, run_type, label):
            metrics.append(metric)
            if values is not None:
                predictions.extend(dict(evidence=run_type, case=case, outcome=label,
                                        coordinates=metric["coordinates"], seed=metric["seed"],
                                        n_train=metric["n_train"], model=metric["model"],
                                        group=group, observed=a, prediction=b)
                                   for group, a, b in zip(*values))
    write("pilot_metrics.csv", metrics)
    write("local/predictions.csv", predictions)
    write("few_shot_learning_curves.csv", summarize(metrics))
    write("negative_transfer.csv", [dict(r, negative_transfer=int(r["delta_MAE"]>0))
                                    for r in metrics
                                    if r["delta_MAE"] is not None and r["model"] in ("anchor_probability","pfn_anchor_probability","absolute_probability","anchor_no_fallback","ordinary_residual","rgpe_local")])
    return len(metrics), len(predictions)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights-root", type=Path)
    parser.add_argument("--real", action="store_true")
    args = parser.parse_args()
    tab = None
    if args.weights_root:
        from heav8_phase1b.models import tab_model, verified_checkpoint
        verified_checkpoint(args.weights_root, "fast")
        def tab(seed):
            model = tab_model(args.weights_root, seed, "fast")
            model.set_params(n_estimators=2)
            return model
    real = None
    if args.real:
        from .sources import real_jobs
        real = real_jobs()
    metrics, predictions = pilot(tab, real)
    print(json.dumps({"metrics": metrics, "predictions": predictions}))


if __name__ == "__main__":
    main()
