"""Phase I-F analytic gate. The exit report marks each downstream blocked stage."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter

import torch

from .gaussian import episode
from .model import GaussianPFN

ROOT = Path(__file__).resolve().parent


def config():
    return json.loads((ROOT/"config.json").read_text(encoding="utf-8"))


def table(name, rows):
    with (ROOT/name).open("w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def kl(m, v, mean, var):
    return 0.5*(torch.log(v/var) + (var+(m-mean).square())/v-1).mean()


def data(cfg, key, per_shot, mode="ordinary"):
    return {n:episode(n, per_shot, cfg[key]+n, cfg["noise_sd"], mode) for n in cfg["shots"]}


@torch.inference_mode()
def assess(model, suites, mode):
    model.eval()
    rows = []
    for n, (x, y, obs, q, label, m, v) in suites.items():
        start = perf_counter()
        pred, var = model(x, y, obs, q)
        elapsed = perf_counter()-start
        for method, (a, b) in {"pfn":(pred, var), "exact":(m,v)}.items():
            diff, rel = (a-m).abs(), (b-v).abs()/v
            z = (label-a)/b.sqrt()
            cdf = 0.5*(1+torch.erf(z/math.sqrt(2)))
            crps = b.sqrt()*(z*(2*cdf-1)+math.sqrt(2/math.pi)*torch.exp(-z.square()/2)-1/math.sqrt(math.pi))
            total = (label-label.mean()).square().sum()
            rows.append(dict(suite=mode, shots=n, model=method, episodes=len(x), queries=label.numel(),
                             mean_rmse=float(diff.square().mean().sqrt()), mean_error_p50=float(diff.quantile(.5)),
                             mean_error_p95=float(diff.quantile(.95)), mean_error_max=float(diff.max()),
                             variance_relative_mean=float(rel.mean()), variance_relative_p50=float(rel.quantile(.5)),
                             variance_relative_p95=float(rel.quantile(.95)), variance_relative_max=float(rel.max()),
                             MAE=float((a-label).abs().mean()), RMSE=float((a-label).square().mean().sqrt()),
                             R2=float(1-(a-label).square().sum()/total),
                             prediction_NLL=float((.5*(torch.log(2*math.pi*b)+z.square())).mean()),
                             CRPS=float(crps.mean()), coverage90=float((z.abs()<=1.6448536).float().mean()),
                             width90=float((b.sqrt()*3.2897072).mean()),
                             KL=float(kl(a,b,m,v)), inference_seconds=elapsed if method=="pfn" else ""))
    return rows


def train(cfg):
    torch.set_num_threads(cfg["threads"])
    torch.manual_seed(cfg["seed_train"])
    generator = torch.Generator().manual_seed(cfg["seed_train"]+7)
    model = GaussianPFN(cfg)
    train_data = data(cfg,"seed_train",cfg["unique_train_episodes"]//len(cfg["shots"]))
    dev = data(cfg,"seed_dev",64)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"])
    curve, best, state = [], float("inf"), None
    for epoch in range(1,cfg["max_epochs"]+1):
        started = perf_counter()
        inds = {n: torch.randperm(len(arr[0]),generator=generator).split(cfg["batch_size"])
                for n,arr in train_data.items()}
        jobs = [(n, batch) for n,chunks in inds.items() for batch in chunks]
        losses = []
        model.train()
        for j in torch.randperm(len(jobs),generator=generator):
            n, indexes = jobs[j]
            x,y,obs,q,_,m,v = (item[indexes] for item in train_data[n])
            a,b = model(x,y,obs,q)
            loss = kl(a,b,m,v)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg["clip"])
            opt.step()
            losses.append(float(loss.detach()))
        dr = [r for r in assess(model,dev,"dev") if r["model"]=="pfn"]
        score = sum(r["KL"] for r in dr)/len(dr)
        if score < best:
            best = score
            state = {k:v.clone() for k,v in model.state_dict().items()}
        row=dict(epoch=epoch, updates=len(jobs), unique_episodes=cfg["unique_train_episodes"],
                 train_KL=sum(losses)/len(losses), dev_KL=score,
                 dev_mean_rmse=(sum(r["mean_rmse"]**2 for r in dr)/len(dr))**.5,
                 dev_variance_relative=sum(r["variance_relative_mean"] for r in dr)/len(dr),
                 seconds=perf_counter()-started, selected=int(score==best))
        curve.append(row)
        print(row, flush=True)
    model.load_state_dict(state)
    table("training_curves.csv",curve)
    return model, curve


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--benchmark",action="store_true")
    args=parser.parse_args()
    cfg=config()
    if args.benchmark:
        cfg["max_epochs"]=1
    model,curve=train(cfg)
    if args.benchmark:
        return
    local=ROOT/"local"
    local.mkdir(exist_ok=True)
    weights=local/"gaussian_pfn.pt"
    torch.save(model.state_dict(), weights)
    tests=assess(model,data(cfg,"seed_test",256),"ordinary")
    stress=[]
    for mode in ("far_query","collinear_context","anisotropic_prior"):
        stress.extend(assess(model,data(cfg,"seed_stress",128,mode),mode))
    table("synthetic_prior_stress_tests.csv",stress)
    table("probability_calibration.csv",tests+stress)
    selected=[r for r in tests if r["model"]=="pfn"]
    mean_rmse=(sum(r["mean_rmse"]**2 for r in selected)/len(selected))**.5
    var_rel=sum(r["variance_relative_mean"] for r in selected)/len(selected)
    sd = math.sqrt(2*(1-4*math.exp(-2)/math.sqrt(2*math.pi)
                      +3*math.erfc(2/math.sqrt(2)))+cfg["noise_sd"]**2)
    status=dict(mean_rmse=mean_rmse, standardized_mean_rmse=mean_rmse/sd,
                prior_predictive_sd=sd, variance_relative_mean=var_rel,
                passed=mean_rmse/sd<=cfg["mean_rmse_reference"] and var_rel<=cfg["variance_relative_reference"],
                parameters=sum(x.numel() for x in model.parameters()),
                seconds=sum(r["seconds"] for r in curve), selected_epoch=min(curve,key=lambda x:x["dev_KL"])["epoch"],
                torch=torch.__version__, weight_sha256=hashlib.sha256(weights.read_bytes()).hexdigest())
    (ROOT/"analytic_gate.json").write_text(json.dumps(status,indent=2)+"\n",encoding="utf-8")
    print(status)


if __name__=="__main__":
    main()
