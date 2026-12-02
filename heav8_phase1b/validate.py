"""Compare clean-run OOF to the original run and audit fit provenance."""
from collections import Counter
import json
from pathlib import Path
import subprocess

from .data import DEV, PROTOCOL_SHA, digest, write_json

PHASE_I = "382e94c4c530749b9ec3b98137340b30b1fa482e"
V3 = "73e6ec75f4f31afedb19792c59fad8fbee9ca6f1"


def rows(run):
    schedule=json.loads((run/"schedule.json").read_text(encoding="utf-8"))
    for key in schedule["job_ids"]:
        yield json.loads((run/(key+".json")).read_text(encoding="utf-8"))


def validation(local, tests_passed):
    benchmark=local/"runs/benchmark"
    fresh=local/"runs/reproduce"
    raw=list(rows(benchmark))
    replay=list(rows(fresh))
    test_pairs = {"C0":0,"SELECT":0}
    delta = dict.fromkeys(test_pairs,0.)
    faults=[]
    def predictions(records):
        values={}
        for record in records:
            job=record["job"]
            if job["seed"]!=42:
                continue
            for y in record["oof"]:
                if y["model"] in test_pairs:
                    values[(job["study"],job["fold"],y["recipe_id"],y["model"])]=y["predicted"]
        return values
    left,right=predictions(raw),predictions(replay)
    if set(left)!=set(right):
        faults.append("Clean replay coverage differs")
    for key in sorted(set(left)&set(right)):
        name=key[-1]
        test_pairs[name]+=1
        delta[name]=max(delta[name],abs(left[key]-right[key]))
    if set(test_pairs.values())!={69} or max(delta.values())>1e-6:
        faults.append("Clean replay exceeds 1e-6 or 69 group predictions per model missing")
    if len(raw)!=100 or any(j["status"]!="OK" for j in raw):
        faults.append("Development fold coverage incomplete")
    checked_fits=0
    meta=Counter()
    for entry in raw:
        outer_test={e["group"] for e in entry["oof"]}
        models={e["model"] for e in entry["oof"]}
        expected={"BASE","C0","C1","C2","C3","SELECT","Btab","Bmean","BRSM","Bsvr","Blinear"}
        if expected-models:
            faults.append(f"{entry['run_id']}: {sorted(expected-models)}")
        for fit in entry["fits"]:
            checked_fits+=1
            train=set(fit["groups"])
            inner=fit["scope"]
            if train & (outer_test | set(inner.get("validation_groups",[])) | set(inner.get("heldout",[]))):
                faults.append(entry["run_id"]+": training/validation group overlap")
            meta[fit["status"]]+=1
    if digest("protocols/PHASE_IB_v1.1.md")!=PROTOCOL_SHA:
        faults.append("Protocol bytes differ")
    targets=["README.md","data","heav8","reports/phase1","phase1b_literature"]
    if subprocess.check_output(["git","diff","--name-only",V3,"HEAD","--",*targets],text=True).strip():
        faults.append("Frozen Phase I or V3 paths changed")
    if subprocess.check_output(["git","diff","--name-only",PHASE_I,V3,"--","data","heav8","reports/phase1"],
                               text=True).strip():
        faults.append("V3 did not inherit the Phase I code/data as expected")
    status="PASS" if not faults and tests_passed>=19 else "FAIL"
    message=(f"{tests_passed} offline tests; {len(raw)} outer-fold executions; "
             f"{checked_fits} fit provenance checks; clean runtime OOF {test_pairs}, max |delta| {delta}.")
    write_json(local/"validation.json",{"G0":status,"detail":message,"failures":faults,
                                      "max_abs_delta":delta,"fit_status_counts":dict(meta),"pair_count":test_pairs})
    print(status,message,faults)
