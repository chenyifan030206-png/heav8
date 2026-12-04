import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"reports"
CFG=json.loads((ROOT/"configs/development_v1.json").read_text())
def write(name,items):
    items=list(items);OUT.mkdir(exist_ok=True)
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for row in items for k in row)),lineterminator="\n")
        w.writeheader();w.writerows(items)
