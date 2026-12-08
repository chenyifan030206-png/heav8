"""Reproduce frozen-input comparisons using the S02 first-publication order."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import r2_score

from performance316l.run import dataset
from specific316l.run import splits
from .model import crossfit_errors, feasible, joint_mean, predict, random_reference, scenarios

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE/"config.json").read_bytes())
COLS = ["P", "v", "M", "spot"]
TARGETS = ["height", "dilution", "HV"]
MODELS = ("TrendGP", "RSM")
MODES = ("raw", "log", "spot", "log_spot", "ems", "ems_spot")


def save(df, path, name):
    compression = {"method": "gzip", "mtime": 0} if name.endswith(".gz") else None
    df.to_csv(path/name, index=False, compression=compression)


def arrays(d):
    return d[COLS].to_numpy(), d[TARGETS].to_numpy()


def finite(value):
    return value if np.isfinite(value) else np.nan


def replay(d):
    trials, points = [], []
    for domain, frame, shots in (
        ("all", d, [CONFIG["replay_shot"]]),
        ("spot4", d[d.spot == 4].reset_index(drop=True), CONFIG["replay_fixed4_shots"]),
    ):
        x, y = arrays(frame)
        for shot in shots:
            for seed in range(*CONFIG["replay_seeds"]):
                idx = np.random.default_rng(seed).permutation(len(x))
                a, b = idx[:shot], idx[shot:]
                q = x[b]
                hv = predict(x[a], y[a, 2], q, "KRR", "log", CONFIG)
                rank = np.argsort(-hv, kind="stable")
                rank_positions = np.argsort(rank) + 1
                for model in MODELS:
                    for mode in ("log", "log_spot"):
                        mean = joint_mean(x[a], y[a, :2], q, model, mode, CONFIG)
                        res = crossfit_errors(x[a], y[a, :2], model, mode, CONFIG, seed)
                        cov = np.cov(res.T, ddof=1)
                        for name, bounds in CONFIG["constraints"].items():
                            ok = feasible(y[:, :2], bounds)
                            pool, truth = y[b, 2], ok[b]
                            best = np.max(y[a, 2][ok[a]], initial=-np.inf)
                            pool_best = np.max(pool[truth], initial=-np.inf)
                            meta = dict(domain=domain, shot=shot, seed=seed, model=model, mode=mode,
                                        constraint=name)
                            for rule, value, passed, prob in scenarios(mean, res, bounds, CONFIG):
                                chosen = rank[passed[rank]][:2]
                                chosen_mask = np.isin(np.arange(len(b)), chosen)
                                n, n_ok = len(chosen), truth[chosen].sum()
                                selected = np.max(pool[chosen][truth[chosen]], initial=-np.inf)
                                r_ok, r_imp, r_any, r_regret, r_gain = random_reference(pool, truth, n, best, pool_best)
                                row = dict(meta, rule=rule, value=value)
                                trials.append(dict(row, tp=(truth & passed).sum(), fp=(~truth & passed).sum(),
                                    fn=(truth & ~passed).sum(), tn=(~truth & ~passed).sum(),
                                    picks=n, feasible_picks=n_ok, refused=int(not n),
                                    no_feasible_pool=int(not truth.any()),
                                    opportunity=int(np.isfinite(best) and pool_best > best),
                                    improved=int(np.isfinite(best) and selected > best),
                                    any_feasible_pick=int(bool(n_ok)),
                                    gain=selected-best if np.isfinite(selected) and np.isfinite(best) else np.nan,
                                    regret=pool_best-selected if n_ok else np.nan,
                                    fit_best=finite(best), pool_best=finite(pool_best),
                                    random_feasible_picks=r_ok, random_improved=r_imp if np.isfinite(best) else 0.,
                                    random_any_feasible=r_any, random_regret=r_regret, random_gain=r_gain,
                                    train_groups=";".join(frame.recipe.iloc[a])))
                                for j, k in enumerate(b):
                                    points.append(dict(row, recipe=frame.recipe.iloc[k], rank_HV=rank_positions[j],
                                        predicted_HV=hv[j], actual_HV=pool[j], predicted_height=mean[j, 0],
                                        actual_height=y[k, 0], predicted_dilution=mean[j, 1], actual_dilution=y[k, 1],
                                        empirical_joint_probability=prob[j], variance_height=cov[0, 0],
                                        variance_dilution=cov[1, 1], covariance=cov[0, 1],
                                        passed=passed[j], chosen=chosen_mask[j], actual_feasible=truth[j]))
    return pd.DataFrame(trials), pd.DataFrame(points)


def replay_summary(t):
    grouped = t.groupby(["domain","shot","model","mode","constraint","rule","value"])
    g = grouped.agg(pools=("seed","size"), **{
        c: (c, "sum") for c in ("tp","fp","fn","tn","picks","feasible_picks","refused",
                               "no_feasible_pool","opportunity","improved","any_feasible_pick",
                               "random_feasible_picks","random_improved","random_any_feasible")},
        mean_achieved_gain=("gain","mean"), mean_achieved_regret=("regret","mean"))
    g["random_mean_regret"] = grouped.apply(
        lambda frame: weighted_valid(frame, "random_regret", "random_any_feasible"), include_groups=False)
    g["random_mean_gain"] = grouped.apply(
        lambda frame: weighted_valid(frame, "random_gain", "random_any_feasible"), include_groups=False)
    g["true_feasible_recall"] = g.tp / (g.tp+g.fn)
    g["false_positive_rate"] = g.fp / (g.fp+g.tn)
    g["feasible_rate"] = g.feasible_picks / g.picks
    g["random_feasible_rate"] = g.random_feasible_picks / g.picks
    g["cover"] = 1-g.refused/g.pools
    g["risk"] = 1-g.feasible_rate
    g["conditional_improvement"] = g.improved/g.opportunity
    g["random_conditional_improvement"] = g.random_improved/g.opportunity
    return g.reset_index()


def weighted_valid(frame, field, weights):
    valid = frame[field].notna()
    return np.average(frame.loc[valid, field], weights=frame.loc[valid, weights]) if valid.any() else np.nan


def holdout(d):
    points, memberships = [], []
    for domain, frame in (("all", d), ("spot4", d[d.spot == 4].reset_index(drop=True))):
        x, y = arrays(frame)
        outer = list(splits(frame, x))
        min_training = {
            name: min(len(item[3]) for item in outer if item[0] == name)
            for name in {item[0] for item in outer}
        }
        for protocol, seed, fold, train, test in outer:
            order = np.random.default_rng(seed+1009*fold).permutation(train)
            for budget in [*CONFIG["validation_shots"], "full"]:
                if budget != "full" and budget > min_training[protocol]:
                    continue
                a = train if budget == "full" else order[:budget]
                meta = dict(domain=domain, protocol=protocol, seed=seed, fold=fold, budget=str(budget), n_train=len(a))
                for idx in a:
                    memberships.append(dict(meta, recipe=frame.recipe.iloc[idx]))
                for model in MODELS:
                    for mode in MODES:
                        for target, ty in zip(TARGETS, y.T, strict=True):
                            prediction = predict(x[a], ty[a], x[test], model, mode, CONFIG)
                            for j, pred in zip(test, prediction, strict=True):
                                points.append(dict(meta, model=model, mode=mode, target=target,
                                                   recipe=frame.recipe.iloc[j], actual=ty[j], predicted=pred))
    return pd.DataFrame(points), pd.DataFrame(memberships)


def holdout_metrics(points):
    group = ["domain","protocol","seed","budget","model","mode","target"]
    def metrics(g):
        err = np.abs(g.actual-g.predicted)
        return pd.Series(dict(n=len(g), R2=r2_score(g.actual,g.predicted) if len(g)>1 and g.actual.std()>0 else np.nan,
                              MAE=err.mean(), RMSE=np.sqrt(np.mean(err**2)), P90=err.quantile(.9), max_error=err.max(),
                              folds=g.fold.nunique(), train_min=g.n_train.min(), train_max=g.n_train.max()))
    return points.groupby(group).apply(metrics, include_groups=False).reset_index()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE/"results")
    args = parser.parse_args()
    path = args.output
    path.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    d = dataset("publication")
    counts = pd.read_csv(HERE.parent/"specific316l/data/s02_track.csv").groupby("recipe").size()
    inv = d.assign(n_source_rows=d.recipe.map(counts))
    for name, bounds in CONFIG["constraints"].items():
        inv[name+"_feasible"] = feasible(d[TARGETS[:2]].to_numpy(), bounds)
    save(inv,path,"quality_feasibility_inventory.csv")
    trials, replay_points = replay(d)
    save(trials,path,"constrained_replay_trials.csv.gz")
    save(replay_points,path,"constrained_replay_candidates.csv.gz")
    summary = replay_summary(trials)
    save(summary,path,"constrained_replay_metrics.csv")
    save(summary[["domain","shot","model","mode","constraint","rule","value","cover","risk","picks","feasible_picks",
                  "true_feasible_recall","false_positive_rate","random_feasible_rate"]],path,"risk_coverage_curves.csv")
    validation, memberships = holdout(d)
    save(validation,path,"heldout_predictions.csv.gz")
    save(memberships,path,"training_membership.csv.gz")
    scores = holdout_metrics(validation)
    save(scores,path,"matched_feature_ablation.csv")
    fixed = replay_points.query("constraint == 'strict' and rule == 'point'")
    quality = scores[scores.target != "HV"].assign(evaluation="outer")
    replay_metrics = []
    for (domain, shot, model, mode), g in fixed.groupby(["domain","shot","model","mode"]):
        for target in ("height","dilution"):
            actual, pred = g["actual_"+target], g["predicted_"+target]
            err = np.abs(actual-pred)
            replay_metrics.append(dict(evaluation="replay_pooled_descriptive", domain=domain, budget=shot,
                model=model, mode=mode, target=target, n=len(g), R2=r2_score(actual,pred),
                MAE=err.mean(), RMSE=np.sqrt(np.mean(err**2)), P90=err.quantile(.9), max_error=err.max()))
    save(pd.concat([quality,pd.DataFrame(replay_metrics)], ignore_index=True),path,"quality_prediction_metrics.csv")
    files = [HERE/"config.json", HERE.parent/"specific316l/data/s02_track.csv",
             HERE/"run.py",HERE/"model.py",HERE.parent/"specific316l/models.py"]
    manifest = dict(run_code_commit=subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip(),
                    timings_seconds=time.perf_counter()-start, scikit_learn=sklearn.__version__,
                    numpy=np.__version__, pandas=pd.__version__,
                    hashes={str(f.relative_to(HERE.parent)).replace(chr(92),"/"):
                            hashlib.sha256(f.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for f in files},
                    hash_normalization="LF")
    (path/"run_manifest.json").write_text(json.dumps(manifest, indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()

