import json
from pathlib import Path
from heav8.benchmark import load_dataset
from heav8.residual import eligibility
from heav8.splits import TARGETS

result={}
for dataset in TARGETS:
    frame,_=load_dataset(dataset)
    reason=eligibility(frame)
    result[dataset]={"status":"NOT_APPLICABLE" if reason else "ELIGIBLE","details":reason}
Path("reports/phase1/residual_eligibility.json").write_text(json.dumps(result,indent=2)+"\n")
