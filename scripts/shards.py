"""Run independent fold or target shards using the same frozen protocol."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

CLEAN_ENV = os.environ | {"OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1"}
def run(task):
    python,cmd,out,dataset,target,seeds,models,fold = task
    args = [python,"-m","heav8",cmd,"--out",str(out),"--datasets",dataset,
            "--targets",target,"--models",*models]
    if fold is not None:
        args.extend(["--folds",str(fold)])
    if seeds:
        args.extend(["--seeds",*map(str,seeds)])
    proc = subprocess.run(args,env=CLEAN_ENV,capture_output=True,text=True)
    out.mkdir(parents=True,exist_ok=True)
    (out/"process.json").write_text(json.dumps({"returncode":proc.returncode,
        "stdout":proc.stdout,"stderr":proc.stderr},indent=2)+"\n",encoding="utf-8")
    print(out,proc.returncode,flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["benchmark","learning-curves"])
    p.add_argument("--output",required=True)
    p.add_argument("--python",default=sys.executable)
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--seeds",type=int,nargs="+")
    p.add_argument("--folds",type=int,nargs="+")
    p.add_argument("--datasets",nargs="+",required=True)
    p.add_argument("--models",nargs="+",required=True)
    a=p.parse_args()
    tasks=[]
    for dataset in a.datasets:
        catalog=json.loads(Path(f"configs/splits/{dataset}.json").read_text())
        for target in catalog["targets"]:
            for fold in a.folds or [None]:
                suffix = "" if fold is None else f"-fold{fold}"
                out = Path("reports/phase1")/f"run-{a.output}-{dataset}-{target}{suffix}"
                tasks.append((a.python,a.command,out,dataset,target,a.seeds,a.models,fold))
    with ThreadPoolExecutor(max_workers=a.jobs) as workers:
        list(workers.map(run,tasks))

if __name__=="__main__":
    main()

