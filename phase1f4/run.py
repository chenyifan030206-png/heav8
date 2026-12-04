import argparse,json,subprocess,sys
from pathlib import Path
from .common import ROOT
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",choices=("audit","smoke","synthetic","real","contrasts","verify","all"),default="all")
    p.add_argument("--config",type=Path,default=ROOT/"configs/development_v1.json")
    p.add_argument("--parent",type=Path,required=True)
    p.add_argument("--resume",action="store_true")
    a=p.parse_args()
    if json.loads(a.config.read_text(encoding="utf-8"))!=json.loads((ROOT/"configs/development_v1.json").read_text()):
        p.error("Supply a separately registered revision for changed parameters")
    steps=[("audit","data_audit",[str(a.parent)],"data_pairing_registry.csv"),
           ("verify","numerics",[],"solver_and_marginal_tests.csv"),
           ("smoke","synthetic",["--smoke"],"smoke_matched_baselines.csv"),
           ("synthetic","synthetic",[],"matched_baselines.csv"),
           ("real","real",[str(a.parent)],"real_dev_metrics.csv"),
           ("contrasts","contrast_run",[str(a.parent)],"contrast_functional_real.csv")]
    for stage,mod,args,file in steps:
        if a.stage not in (stage,"all") or a.resume and (ROOT/"reports"/file).is_file():continue
        subprocess.run([sys.executable,"-m","phase1f4."+mod,*args],check=True)
if __name__=="__main__":main()
