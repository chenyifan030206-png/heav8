"""Frozen deterministic group splits and paired scores."""
import numpy as np

SEEDS = (42, 17, 73, 101, 2026)


def derive(*values):
    return int(np.random.SeedSequence(values).generate_state(1)[0])


def folds(groups, count, seed):
    groups = np.asarray(groups)
    ids, counts = np.unique(groups, return_counts=True)
    if len(ids) < count:
        raise ValueError(f"INFEASIBLE: {len(ids)} groups for {count} folds")
    rng = np.random.Generator(np.random.PCG64(seed))
    draw = rng.permutation(len(ids))
    order = sorted(draw, key=lambda i: -counts[i])
    assigned = [[] for _ in range(count)]
    load = np.zeros(count, dtype=int)
    for idx in order:
        fold = int(np.argmin(load))
        assigned[fold].append(ids[idx])
        load[fold] += counts[idx]
    for selected in assigned:
        test = np.isin(groups, selected)
        yield np.flatnonzero(~test), np.flatnonzero(test)


def grouped_values(values, groups):
    means = [np.asarray(values)[groups == group].mean() for group in np.unique(groups)]
    return np.asarray(means)


def mae(actual, estimate, groups):
    return float(grouped_values(np.abs(actual - estimate), groups).mean())


def split_manifest(frame):
    groups = frame.split_group_id.to_numpy()
    result = {}
    for seed in SEEDS:
        entries = []
        for number, (train, test) in enumerate(folds(groups, 5, seed)):
            inner = []
            for k, (tr, va) in enumerate(folds(groups[train], 3, derive(seed, number, 1))):
                tt = train[tr]
                oof = [{"train": sorted(set(groups[tt[a]])), "test": sorted(set(groups[tt[b]]))}
                       for a, b in folds(groups[tt], 3, derive(seed, number, 2, k))]
                inner.append({"train": sorted(set(groups[tt])), "test": sorted(set(groups[train[va]])),
                              "cascade_oof": oof})
            entries.append({"train": sorted(set(groups[train])), "test": sorted(set(groups[test])),
                            "inner": inner})
        result[str(seed)] = entries
    return result
