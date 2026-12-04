"""Check immutable source files and candidate CI evidence without re-running old jobs."""
import hashlib,json,subprocess
import pandas as pd
from .common import CFG,OUT,ROOT
def run():
    base=CFG["f4_head"]
    paths=("agent.md","AGENTS.md",".github/workflows/phase1f4.yml","phase1f4/synthetic.py","phase1f4/models.py",
           "phase1f4/README.md","phase1f4/reports/matched_baselines.csv","phase1f4/reports/real_dev_metrics.csv",
           "phase1f4/reports/joint_tensile_metrics.csv")
    digests={}
    for path in paths:
        frozen=subprocess.check_output(["git","rev-parse",f"{base}:{path}"]).decode().strip()
        head=subprocess.check_output(["git","rev-parse",f"HEAD:{path}"]).decode().strip()
        assert frozen==head
        b=subprocess.check_output(["git","show",f"{base}:{path}"])
        digests[path]={"blob":head,"sha256":hashlib.sha256(b).hexdigest()}
    history=ROOT.parent/"phase1f4/reports"
    count={"synthetic_tasks":pd.read_csv(history/"matched_baselines.csv").groupby(["case","seed"]).ngroups,
           "real_response_rows":len(pd.read_csv(history/"real_dev_metrics.csv")),
           "real_joint_rows":len(pd.read_csv(history/"joint_tensile_metrics.csv"))}
    assert count==dict(synthetic_tasks=320,real_response_rows=5055,real_joint_rows=78)
    OUT.mkdir(exist_ok=True)
    (OUT/"frozen_evidence.json").write_text(json.dumps(dict(baseline=base,counts=count,files=digests),indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":run()
