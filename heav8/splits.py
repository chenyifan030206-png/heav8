"""Deterministic grouped partitions. Splits are stored as sorted track IDs."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .data import digest, PROCESSED
from .protocol import PROTOCOL

TARGETS = {
    "HEA25": ["W_mm","H_mm","dilution_fraction","HV"],
    "HEA16": ["aspect_ratio","dilution_fraction","HV"],
    "IN71820": ["W_mm","H_mm","A_add_mm2"],
    "SS316L45": ["W_mm","H_mm","A_add_mm2","catchment_percent"],
}
SEEDS = tuple(PROTOCOL["outer_seeds"])

def partition(frame, folds, seed):
    sizes = frame.groupby("split_group_id",sort=True).size()
    if len(sizes) < folds:
        raise ValueError(f"{len(sizes)} groups cannot form {folds} folds")
    order = np.random.Generator(np.random.PCG64(seed)).permutation(sizes.index)
    totals = [0] * folds
    allocation = {}
    for group in order:
        index = min(range(folds), key=totals.__getitem__)
        allocation[group] = index
        totals[index] += int(sizes[group])
    assignments = frame.split_group_id.map(allocation)
    return [{"train": sorted(frame.loc[assignments != i,"track_id"]),
             "test": sorted(frame.loc[assignments == i,"track_id"])} for i in range(folds)]

def inner_seed(seed, fold):
    return int(np.random.SeedSequence([seed,fold]).generate_state(1)[0])

def freeze():
    output = Path("configs/splits")
    output.mkdir(exist_ok=True)
    manifest = {}
    for dataset, targets in TARGETS.items():
        source = PROCESSED / f"{dataset}.csv"
        frame = pd.read_csv(source)
        index = frame.set_index("track_id",drop=False)
        record = {"source_sha256": digest(source), "targets": {}}
        for target in targets:
            valid = frame.dropna(subset=[target])
            result = {}
            for seed in SEEDS:
                outer = partition(valid,PROTOCOL["outer_folds"],seed)
                for fold, split in enumerate(outer):
                    split["inner_seed"] = inner_seed(seed,fold)
                    split["inner"] = partition(index.loc[split["train"]],PROTOCOL["inner_folds"],split["inner_seed"])
                result[seed] = outer
            record["targets"][target] = result
        path = output / f"{dataset}.json"
        with path.open("x",encoding="utf-8",newline="\n") as file:
            json.dump(record,file,separators=(",",":"))
            file.write("\n")
        manifest[path.as_posix()] = digest(path)
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8",newline="\n")


