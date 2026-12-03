import csv,json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
CFG=json.loads((ROOT/"config.json").read_text())
OUT=ROOT/"reports"
OUT.mkdir(exist_ok=True)
def write(name,rows):
    rows=list(rows)
    with (OUT/name).open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)),lineterminator="\n")
        w.writeheader();w.writerows(rows)
