import csv
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def write(name,items):
    items=list(items)
    cols=list(dict.fromkeys(k for row in items for k in row))
    with (ROOT/name).open("w",encoding="utf-8",newline="") as fp:
        w=csv.DictWriter(fp,cols,lineterminator="\n")
        w.writeheader()
        w.writerows(items)
