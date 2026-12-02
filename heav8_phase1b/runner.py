"""Run isolated fold jobs with deterministic manifests and resumable outputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from hashlib import sha256
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np
import pandas as pd

from .data import (AUX, CONFIRM, DEV, STRESS, PROTOCOL_SHA, audit_dev, confirmation_guard,
                   digest, open_confirm, write_json)
from .models import features
from .selection import Engine, execute
from .splits import SEEDS, derive, folds, grouped_values, split_manifest


@dataclass(frozen=True)
class Job:
    stage: str
    study: str
    seed: int
    fold: int
    tr: tuple
    te: tuple
    feature: str = "F1"
    budget: str = ""
    order: int = -1
    permutation: int = -1

    @property
    def key(self):
        data = json.dumps(asdict(self), sort_keys=True).encode()
        return self.stage + "-" + self.study + "-" + sha256(data).hexdigest()[:16]


def clean_json(item):
    if isinstance(item, dict):
        return {str(key): clean_json(value) for key, value in item.items()}
    if isinstance(item, (tuple, list, np.ndarray)):
        return [clean_json(value) for value in item]
    if isinstance(item, (np.integer, np.bool_)):
        return item.item()
    if isinstance(item, (float, np.floating)):
        return float(item) if np.isfinite(item) else None
    return item


def source_file(local, study):
    folder = "dev" if study in DEV else "stress" if study in STRESS else "confirm"
    if folder == "confirm":
        verified_confirmation(local)
    return local / folder / (study + ".csv")


@lru_cache(maxsize=2)
def verified_confirmation(local):
    confirmation_guard(local)


def source_frame(local, study):
    return pd.read_csv(source_file(local, study)).sort_values("recipe_id").reset_index(drop=True)


def index_of(groups, list_of_groups):
    return tuple(int(i) for i in np.flatnonzero(np.isin(groups, list_of_groups)))


def build_jobs(stage, local, studies, seed_filter=None):
    manifest = json.loads(Path("phase1b/configs/splits/dev.json").read_text(encoding="utf-8"))
    jobs = []
    for study in studies:
        frame = source_frame(local,study)
        groups = frame.split_group_id.to_numpy()
        assignments = manifest[study] if study in DEV else split_manifest(frame)
        if study in DEV and assignments != split_manifest(frame):
            raise ValueError("Current DEV data differ from the frozen split manifest")
        if stage in {"benchmark","confirm","baselines","reproduce","stress"}:
            seeds = SEEDS if not seed_filter else seed_filter
            for seed in seeds:
                for f, partition in enumerate(assignments[str(seed)]):
                    jobs.append(Job(stage, study, seed, f, index_of(groups,partition["train"]),
                                    index_of(groups,partition["test"])))
            continue
        if stage == "pressure":
            for column in ("power","feed"):
                levels = sorted(frame[column].unique())
                if len(levels) < 3:
                    continue
                for f, number in enumerate(levels):
                    heldout = frame[column] == number
                    testgroups = set(groups[heldout])
                    train = tuple(int(i) for i in np.flatnonzero(~np.isin(groups, list(testgroups))))
                    test = tuple(int(i) for i in np.flatnonzero(heldout))
                    jobs.append(Job(stage, study, 42, f, train, test, budget=column + "=" + str(number)))
            continue
        for f, partition in enumerate(assignments["42"]):
            train = index_of(groups,partition["train"])
            test = index_of(groups,partition["test"])
            if stage == "learning":
                for order in range(100,110):
                    shuffled = np.random.default_rng(derive(order,f)).permutation(sorted(partition["train"]))
                    for size in (4,6,8,10,14):
                        if size > len(shuffled):
                            continue
                        chosen = index_of(groups,shuffled[:size])
                        jobs.append(Job(stage, study, 42, f, chosen, test, budget=str(size), order=order))
                jobs.append(Job(stage, study, 42, f, train, test, budget="full"))
            elif stage in ("target-permute","aux-permute"):
                for permutation in (range(20) if stage == "target-permute" else range(1000,1020)):
                    jobs.append(Job(stage,study,42,f,train,test,permutation=permutation))
            elif stage == "sensitivity":
                for feature in ("Fraw","F2"):
                    jobs.append(Job(stage,study,42,f,train,test,feature))
            elif stage == "calibrate":
                jobs.append(Job(stage,study,42,f,train,test))
            else:
                raise ValueError(stage)
    return jobs


def permute_targets(y, groups, job):
    ids, counts = np.unique(groups, return_counts=True)
    rng = np.random.default_rng(derive(job.permutation, 6))
    y = y.copy()
    columns = slice(0,1) if job.stage == "target-permute" else slice(1,None)
    for count in sorted(set(counts)):
        keys = ids[counts == count]
        source = rng.permutation(keys)
        values = y.copy()
        for dest, src in zip(keys, source):
            y[groups == dest, columns] = values[groups == src, columns]
    return y


def recording(pred, decisions, frame, idx, y_test, job, calibration=None):
    test = frame.iloc[list(idx)]
    records = []
    for name, item in pred.items():
        for i, row in enumerate(test.itertuples(index=False)):
            extra = {key: values[i] for key, values in item.extra.items()
                     if isinstance(values, (list, np.ndarray)) and len(values)==len(test)}
            if "auxiliary_predictions" in extra:
                if name.startswith("C3"):
                    extra["original_auxiliary_targets"] = y_test[i,1:].tolist()
            record = {"model":name, "recipe_id":row.recipe_id, "group":row.split_group_id,
                      "observed":float(y_test[i,0]), "predicted":item.mean[i], "sd":item.sd[i],
                      "lower90":item.mean[i]-1.6448536269514722*item.sd[i],
                      "upper90":item.mean[i]+1.6448536269514722*item.sd[i],
                      "config":decisions.get(name), **extra}
            if calibration is not None and name in calibration:
                for level, radius in calibration[name].items():
                    record.update({f"cal_lower{level}":item.mean[i]-radius,
                                   f"cal_upper{level}":item.mean[i]+radius})
            records.append(record)
    return records


def calibration_paths(engine,x,y,groups,outer_seed,outer):
    folded = list(folds(groups,3,derive(outer_seed,outer,4)))
    n = len(set(groups))
    residuals = {}
    valid = {}
    names = ("BASE","C0","C1","C2","C3","SELECT")
    for calfold,(a,b) in enumerate(folded):
        if len(set(groups[a])) < 3:
            continue
        engine.cache.clear()
        cal_seed = derive(outer_seed,outer,4,calfold)
        result,_ = execute(engine,x[a],y[a],groups[a],x[b],cal_seed,outer,phase=f"calibration_{calfold}")
        for name in names:
            if name not in result:
                continue
            residuals.setdefault(name,np.full(len(groups),np.nan))[b] = abs(y[b,0]-result[name].mean)
    for name,error in residuals.items():
        if not np.isfinite(error).all():
            continue
        rs = np.sort(grouped_values(error,groups))
        valid[name] = {str(int(100*l)):(rs[rank-1] if rank<=n else np.inf)
                       for l in (.5,.8,.9) for rank in (int(np.ceil((n+1)*l)),)}
    return valid


def process_job(work):
    job, parent, local, run, tab = work
    path = run / (job.key+".json")
    if path.is_file():
        return job.key,"RESUMED"
    start = time.perf_counter()
    engine = Engine(parent, job.study, tab=tab)
    payload = {"job":asdict(job),"run_id":job.key}
    try:
        frame = source_frame(local, job.study)
        x = features(frame, job.study, job.feature)
        groups = frame.split_group_id.to_numpy()
        y = frame[["HV",*AUX[job.study]]].to_numpy()
        if job.study == "D04":
            y = np.column_stack([y,frame.porosity.to_numpy()])
        if job.permutation >= 0:
            y = permute_targets(y,groups,job)
        tr,te = list(job.tr),list(job.te)
        if set(groups[tr]) & set(groups[te]):
            raise AssertionError("Training and outer testing overlap")
        phase = job.stage
        if phase in ("benchmark","reproduce"):
            oracle = (y[tr,1:], y[te,1:]) if phase=="benchmark" else None
        else:
            oracle = None
        result, decisions = execute(engine,x[tr],y[tr],groups[tr],x[te],job.seed,job.fold,phase=phase,
                                    oracles=oracle,details=phase in {"benchmark","confirm"},
                                    baseline_only=phase=="baselines" or job.study=="D10",four=job.budget=="4",
                                    ablations=phase=="benchmark" and job.seed==42,
                                    with_full=phase=="benchmark" and job.seed==42,
                                    auxiliary_control=phase=="aux-permute")
        calibr = calibration_paths(engine,x[tr],y[tr],groups[tr],job.seed,job.fold) if phase=="calibrate" else None
        payload.update(status="OK" if result else "FAILED", decisions=decisions, n_train=len(set(groups[tr])),
                       n_test=len(set(groups[te])),
                       oof=recording(result,decisions,frame,te,y[te],job,calibr), calibration=calibr)
    except Exception as error:
        payload.update(status="FAILED",error=f"{type(error).__name__}: {error}",oof=[])
    payload.update(trials=engine.trials,fits=engine.fit_log,seconds=time.perf_counter()-start)
    write_json(path,clean_json(payload))
    return job.key,payload["status"]


def equivalent_jobs(jobs):
    """A repeated ordering can produce exactly the same training partition."""
    blocks = {}
    for job in jobs:
        key = ((job.study, job.seed, job.fold, job.tr, job.te, job.budget == "4")
               if job.stage == "learning" else job.key)
        blocks.setdefault(key, []).append(job)
    return list(blocks.values())


def copy_schedule_aliases(run, aliases):
    for block in aliases:
        source, *remaining = block
        if not remaining:
            continue
        payload = json.loads((run / (source.key + ".json")).read_text(encoding="utf-8"))
        for alias in remaining:
            path = run / (alias.key + ".json")
            if not path.exists():
                updated = dict(payload, job=asdict(alias), run_id=alias.key, exact_fit_reuse=source.key)
                write_json(path, updated)


def run_jobs(args):
    allowed = CONFIRM if args.action=="confirm" else STRESS if args.action=="stress" else DEV
    studies = args.studies or allowed
    if any(s not in allowed for s in studies):
        raise ValueError("Dataset role inconsistent with this execution stage")
    if args.action == "confirm":
        if not (args.local/"confirm_open_log.json").is_file():
            open_confirm(args.parent,args.local)
        info = json.loads((args.local/"confirm_open_log.json").read_text(encoding="utf-8"))
        studies = [s for s in studies if info["sources"][s]["status"] == "OPENED"]
        if not studies:
            raise ValueError("No blocked confirmation dataset may enter numerical evaluation")
    if args.action == "stress":
        from .stress import extract
        extract(args.parent/"phase1b_literature",args.local)
    run = args.local / "runs" / (args.run_name or args.action)
    run.mkdir(parents=True,exist_ok=True)
    jobs = build_jobs(args.action,args.local,studies,args.seeds)
    if args.limit:
        jobs = jobs[:args.limit]
    record = {"protocol":PROTOCOL_SHA,"stage":args.action,"tab_cpu":not args.no_tab,
              "job_ids":[j.key for j in jobs],
              "source_hashes":{s:digest(source_file(args.local,s)) for s in studies}}
    path = run/"schedule.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != record:
        raise ValueError("Existing run name has a distinct schedule; choose a new immutable run name")
    write_json(path,record)
    blocks = equivalent_jobs(jobs)
    work = [(block[0],args.parent,args.local,run,not args.no_tab) for block in blocks]
    print(f"{args.action}: {len(jobs)} jobs, {len(work)} distinct fits, {args.workers} workers",flush=True)
    if args.workers == 1:
        for item in work:
            print(*process_job(item),flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(process_job,item) for item in work]
            for f in as_completed(futures):
                print(*f.result(),flush=True)
    copy_schedule_aliases(run, blocks)


def freeze_dev(local):
    if (local/"dev_freeze.json").exists():
        confirmation_guard(local)
        raise FileExistsError("DEV has already been frozen")
    files = {}
    for stage in ("benchmark","learning","calibrate","sensitivity","pressure","target-permute","aux-permute"):
        run = local/"runs"/stage
        manifest = run/"schedule.json"
        spec = json.loads(manifest.read_text(encoding="utf-8"))
        expected = [j.key for j in build_jobs(stage, local, DEV)]
        if set(spec["source_hashes"]) != set(DEV) or not spec["tab_cpu"] or spec["job_ids"] != expected:
            raise ValueError("Development stage is not complete: " + stage)
        selection = [manifest,*(run/(name+".json") for name in spec["job_ids"])]
        for file in selection:
            files[file.relative_to(local).as_posix()] = digest(file)
    for study in DEV:
        p = source_file(local,study)
        files[p.relative_to(local).as_posix()] = digest(p)
    commit = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    configs = {"phase1b/configs/"+name:digest(Path("phase1b/configs")/name)
               for name in ("protocol.yaml","models.yaml","roles.csv","dev_audit.json","splits/dev.json")}
    write_json(local/"dev_freeze.json",{"protocol_sha":PROTOCOL_SHA,"commit":commit,
                                       "configuration_sha256":configs,"files":files})


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["audit","freeze","benchmark","baselines","learning","calibrate",
                                      "sensitivity","pressure","target-permute","aux-permute",
                                      "confirm","reproduce","stress","report"])
    cli.add_argument("--parent",type=Path,required=True,help="Local HEA repository containing authorized originals")
    cli.add_argument("--local",type=Path,default=Path("phase1b/local"))
    cli.add_argument("--workers",type=int,default=1)
    cli.add_argument("--seeds",type=int,nargs="+",choices=SEEDS)
    cli.add_argument("--studies",nargs="+")
    cli.add_argument("--run-name")
    cli.add_argument("--limit",type=int)
    cli.add_argument("--no-tab",action="store_true",help="Explicitly blocked TabPFN for restricted smoke testing")
    return cli


def main():
    args = parser().parse_args()
    args.parent = args.parent.resolve()
    args.local = args.local.resolve()
    if digest(Path("protocols/PHASE_IB_v1.1.md")) != PROTOCOL_SHA:
        raise SystemExit("Locked protocol SHA mismatch")
    if args.action == "audit":
        print(json.dumps(audit_dev(args.parent,args.local),indent=2))
    elif args.action == "freeze":
        freeze_dev(args.local)
    elif args.action == "report":
        from .report import report
        report(args.local)
    else:
        run_jobs(args)


if __name__ == "__main__":
    main()
