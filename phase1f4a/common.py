import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CFG=json.loads((ROOT/"config.json").read_text())
OUT=ROOT/"reports"
LOCAL=ROOT/"local"
def write(name,rows):
    rows=list(rows);OUT.mkdir(exist_ok=True)
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)),lineterminator="\n")
        w.writeheader();w.writerows(rows)
