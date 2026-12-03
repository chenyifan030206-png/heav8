"""Bounded independent audits for the stopped development stage."""
import csv
import hashlib
import json

import numpy as np
import torch

from .gaussian import episode
from .model import GaussianPFN
from .process_prior.task_sampler import sample
from .run import ROOT, config, table


def frozen_metrics():
    base = ROOT.parent
    checks = []
    for file, kind in [(base/"phase1c/reports/response_learnability.csv","PHASE_IC_DEV_FROZEN"),
                       (base/"phase1e/pilot_metrics.csv","PHASE_IE_FROZEN")]:
        with file.open(encoding="utf-8-sig", newline="") as fp:
            for r in csv.DictReader(fp):
                if kind == "PHASE_IE_FROZEN" and r["evidence"] == "SYNTHETIC":
                    continue
                checks.append(dict(evidence=kind, dataset=r.get("domain",r.get("case")),
                                   target=r.get("target",r.get("outcome")), seed=r["seed"],
                                   groups=r.get("n_groups",""), shots=r.get("n_train",""), model=r["model"],
                                   coordinates=r.get("input",r.get("coordinates")), MAE=r["MAE"],
                                   RMSE=r["RMSE"], R2=r["R2"], source=file.relative_to(base).as_posix(),
                                   hp_pfn_status="NOT_RUN_ANALYTIC_GATE"))
    table("real_data_metrics.csv",checks)


def sampler_audit():
    results = []
    for offset, split in enumerate(("train","dev","stress")):
        items = [sample(offset*100000+i,split) for i in range(256)]
        for family in sorted({r["family"] for r in items}):
            b = [r for r in items if r["family"]==family]
            yr = [o for r in b for o in r["observations"]]
            results.append(dict(split=split, family=family, tasks=len(b), tokens=len(yr),
                                coupling_zero=sum(r["coupling"]==0 for r in b),
                                coupling_negative=sum(r["coupling"]<0 for r in b),
                                heteroscedastic=sum(r["heteroscedastic"] for r in b),
                                eligible_measurements=sum(o.observed_mask for o in yr),
                                min_length=min(r["length"] for r in b), max_length=max(r["length"] for r in b),
                                min_noise=min(r["noise"] for r in b), max_noise=max(r["noise"] for r in b),
                                evidence="GENERATOR_ONLY"))
    table("process_generator_audit.csv",results)


@torch.inference_mode()
def checkpoint():
    cfg=config()
    model=GaussianPFN(cfg).eval()
    torch.set_num_threads(cfg["threads"])
    file=ROOT/"local/gaussian_pfn.pt"
    gate_path=ROOT/"analytic_gate.json"
    gate=json.loads(gate_path.read_text())
    if hashlib.sha256(file.read_bytes()).hexdigest() != gate["weight_sha256"]:
        raise ValueError("Checkpoint digest differs")
    model.load_state_dict(torch.load(file, weights_only=True))
    x,y,obs,q,label,*_=episode(8,32,379)
    obs[:,2:4]=False
    y2=y.clone()
    y2[:,2:4]=float("nan")
    order=torch.arange(7,-1,-1)
    query=q.clone()
    query[:,1:]+=7
    a,v=model(x,y,obs,q)
    b,w=model(x[:,order],y2[:,order],obs[:,order],q)
    c,u=model(x,y,obs,query)
    max_order=max(float((a-b).abs().max()),float((v-w).abs().max()))
    max_query=max(float((a[:,0]-c[:,0]).abs().max()),float((v[:,0]-u[:,0]).abs().max()))
    assert max_order < 1e-5 and max_query < 1e-6
    gate.update(max_context_order_and_hidden_value_delta=max_order,max_unrelated_query_delta=max_query)
    gate_path.write_text(json.dumps(gate,indent=2)+"\n",encoding="utf-8")
    print(gate)


if __name__ == "__main__":
    frozen_metrics()
    sampler_audit()
    checkpoint()
