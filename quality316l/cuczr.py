"""Recover the open CuCrZr publisher tables and run a source-internal quality comparison."""
import argparse
import hashlib
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd

from specific316l.run import splits
from .model import predict
from .run import CONFIG, HERE, holdout_metrics, save

XML_SHA256 = "b327406e4acc5336b355f5d2664110f15cae77d5e15eea6e7c78127f68dd414e"
TABLE_PAGES = {5: 7, 6: 9, 7: 12, 9: 15}
COLUMNS = ["source_row", "P_W", "feed_rpm", "v_mm_min", "width_um",
           "height_um", "depth_um", "shape", "dilution_pct"]


def extract(raw):
    if hashlib.sha256(raw).hexdigest() != XML_SHA256:
        raise ValueError("Unexpected publisher XML bytes")
    root = ElementTree.fromstring(raw)
    rows = []
    for table, page in TABLE_PAGES.items():
        node = root.find(f".//table-wrap[@id='materials-19-03887-t{table:03}']")
        expanded = {}
        for tr in node.findall(".//tbody/tr"):
            values = []
            column = 0
            for td in tr:
                while column in expanded:
                    values.append(expanded[column])
                    column += 1
                value = "".join(td.itertext()).strip()
                values.append(value)
                if "rowspan" in td.attrib:
                    expanded[column] = value
                column += 1
            if len(values) != len(COLUMNS):
                raise ValueError(f"Unexpected row layout in Table {table}: {values}")
            row = dict(zip(COLUMNS, [int(values[0].rstrip("#")), *map(float, values[1:])], strict=True))
            rows.append(dict(table=table, page=page, **row))
    data = pd.DataFrame(rows)
    data["recipe"] = data[["P_W","v_mm_min","feed_rpm"]].astype(str).agg("|".join,axis=1)
    return data


def validation(data):
    d = data[data.table == 9].reset_index(drop=True)
    x = d[["P_W","v_mm_min","feed_rpm"]].to_numpy()
    results = []
    for protocol, seed, fold, a, b in splits(d,x):
        for model in ("TrendGP","RSM"):
            for mode in ("raw","log"):
                for target in ("width_um","height_um","depth_um","dilution_pct"):
                    y = d[target].to_numpy()
                    predictions = predict(x[a],y[a],x[b],model,mode,CONFIG)
                    for j, p in zip(b,predictions,strict=True):
                        results.append(dict(domain="CuCrZr_T9",protocol=protocol,seed=seed,fold=fold,
                            budget="full",n_train=len(a),model=model,mode=mode,target=target,
                            recipe=d.recipe.iloc[j],actual=y[j],predicted=p))
    return pd.DataFrame(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xml", type=Path)
    parser.add_argument("--output", type=Path, default=HERE/"results")
    args = parser.parse_args()
    if args.xml:
        data = extract(args.xml.read_bytes())
        save(data,args.output,"cuczr_published_values.csv")
    else:
        data = pd.read_csv(HERE/"results/cuczr_published_values.csv")
    val = validation(data)
    save(val,args.output,"cuczr_heldout.csv.gz")
    save(holdout_metrics(val),args.output,"cuczr_quality_metrics.csv")


if __name__ == "__main__":
    main()


