"""Run parallel, mutually exclusive replay folds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dataset",required=True)
    p.add_argument("--folds",type=int,nargs="+",required=True)
    args=p.parse_args()
    def run(fold):
        directory=f"reports/phase1/run-active-shard-{args.dataset}-{fold}"
        call=[sys.executable,"-m","heav8","active-replay","--out",directory,
              "--datasets",args.dataset,"--folds",str(fold)]
        result=subprocess.run(call,capture_output=True,text=True)
        (Path(directory)/"process.txt").write_text(
            f"{result.returncode}\n{result.stdout}\n{result.stderr}",encoding="utf-8")
        print(directory,result.returncode,flush=True)
    with ThreadPoolExecutor(max_workers=len(args.folds)) as pool:
        list(pool.map(run,args.folds))

if __name__=="__main__":
    main()
