"""Source-table extraction and unit normalization for the locked registry."""
import csv
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

from bs4 import BeautifulSoup
import pandas as pd

RAW = Path("data/raw")
PROCESSED = Path("data/processed")
MANIFEST = Path("data/manifests")
BASE = "395cc5b2f861285545821217fde146f5576360a1"

def table(file, selector):
    soup = BeautifulSoup((RAW / file).read_bytes(), "html.parser")
    return [[cell.get_text(" ", strip=True) for cell in row.select("th,td")]
            for row in soup.select_one(selector).select("tr")]

def write_csv(path, header, rows):
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_pdf():
    def extract(name, mode, page):
        return subprocess.check_output(
            ["pdftotext", mode, "-f", str(page), "-l", str(page),
             str(RAW / f"{name}.pdf"), "-"], encoding="utf-8")
    parameters = re.findall(r"^\s*(\d{1,2}\s+\d{4}\s+\d{3}\s+[\d.]+)(?:\s+(\d{1,2}\s+\d{4}\s+\d{3}\s+[\d.]+))?\s*$",
                            extract("hea25", "-layout", 6), re.M)
    inputs = [item.split() for pair in parameters for item in pair if item]
    output = re.findall(r"^\s*(\d{1,2}\s+\d+\.\d{2}\s+\d+\.\d{2}\s+\d+\.\d{2}%\s+\d+%\s+\d{3})\s*$",
                        extract("hea25", "-layout", 9), re.M)
    hea16 = re.findall(r"^(\d{1,2}# 2\.\d \d+ \d+\.\d{2} \d{3} 0\.\d{3} \d\.\d{3})$",
                       extract("hea16", "-raw", 8), re.M)
    return inputs, [line.split() for line in output], [line.split() for line in hea16[-16:]]

def by_id(rows):
    result = {row[0]: row[1:] for row in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate source row IDs")
    return result

def review(primary, secondary, n, name):
    first, second = by_id(primary), by_id(secondary)
    if first != second or len(first) != n:
        raise ValueError(f"{name}: source table discrepancy or unexpected row count")
    return [[name, key, len(first[key]), "MATCH"] for key in first]

def connected_groups(rows, recipe):
    """Connect identical recipes and known same-coupon or same-batch tracks."""
    parent = {i: i for i in rows.track_id}
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for keys in (recipe, ["coupon_id"], ["batch_id"]):
        for _, group in rows.groupby(keys, sort=False, dropna=True):
            roots = sorted({root(i) for i in group.track_id})
            for component in roots[1:]:
                parent[component] = roots[0]
    return rows.track_id.map(root)

def release(name, header, rows, recipe):
    frame = pd.DataFrame(rows, columns=header)
    frame["source_id"] = name
    frame["coupon_id"] = None
    frame["batch_id"] = None
    frame["condition_id"] = frame.groupby(recipe, sort=True).ngroup().map(lambda i: f"{name}-C{i+1:03}")
    frame["split_group_id"] = connected_groups(frame, recipe)
    with (PROCESSED / f"{name}.csv").open("x", encoding="utf-8", newline="") as file:
        frame.to_csv(file, index=False, lineterminator="\n")
    return {"rows": len(frame), "distinct_conditions": frame.condition_id.nunique(),
            "condition_groups": frame.split_group_id.nunique(), "coupons": None,
            "duplicate_recipe_rows": int(frame.duplicated(recipe, keep=False).sum())}

def audit():
    html4 = table("hea25.html", "#table_body_display_materials-18-04463-t004 table")[1:]
    inputs = [part for row in html4 for part in (row[:4], row[4:]) if part and part[0]]
    out = table("hea25.html", "#table_body_display_materials-18-04463-t005 table")[1:]
    hea16 = table("hea16.html", "#table_body_display_materials-17-04243-t004 table")[2:]
    diff = []
    for html, pdf, n, locator in zip([inputs, out, hea16], verify_pdf(), [25,25,16],
                                     ["HEA25 T4", "HEA25 T5", "HEA16 T4"], strict=True):
        diff.extend(review(html, pdf, n, locator))
    write_csv(MANIFEST / "core-cell-review.csv", ["locator","source_id","matched_cells","status"], diff)
    a, b = by_id(inputs), by_id(out)
    assert set(a) == set(b) == {str(i) for i in range(1,26)}
    recipe = ["P_W", "v_mm_s", "feed_g_s"]
    cards = {}
    cards["HEA25"] = release("HEA25",
        ["track_id","P_W","v_mm_s","feeder_rpm","W_mm","H_mm","dilution_fraction",
         "element_deviation_percent","HV","load_kgf","dwell_s","raw_speed_mm_min",
         "raw_W_um","raw_H_um","raw_dilution_percent"],
        [[f"HEA25-{i:02}", p, D(v)/60, q, D(w)/1000, D(h)/1000, D(d[:-1])/100,
          ed[:-1], hv, 0.2, 10, v, w, h, d[:-1]]
         for i in range(1,26)
         for p,v,q in [a[str(i)]] for w,h,d,ed,hv in [b[str(i)]]],
        ["P_W", "v_mm_s", "feeder_rpm"])
    cards["HEA16"] = release("HEA16",
        ["track_id","P_W","v_mm_s","feed_g_s","HV","dilution_fraction","aspect_ratio",
         "raw_power_kW","raw_feed_g_min","load_kgf"],
        [[f"HEA16-{int(i[:-1]):02}", D(p)*1000, v, D(q)/60, hv, d, ar,p,q,1]
         for i,p,v,q,hv,d,ar in hea16], recipe)
    a = by_id(table("in718-table4.html", "table")[1:])
    b = by_id(table("in718-table5.html", "table")[1:])
    assert len(a) == 20 and set(a) == set(b)
    cards["IN71820"] = release("IN71820",
        ["track_id","P_W","v_mm_s","feed_g_s","W_mm","H_mm","A_add_mm2",
         "raw_speed_mm_min","raw_feed_g_min","raw_W_um","raw_H_um","raw_area_um2"]
        + [f"C{i}" for i in reversed(range(9))],
        [[f"IN718-{i:02}",p,D(v)/60,D(q)/60,D(w)/1000,D(h)/1000,D(area.replace(",",""))/1000000,
          v,q,w,h,area,*[x.replace("−","-") for x in b[f"T{i}"]]]
         for i in range(1,21) for p,v,q,w,h,area in [a[f"T{i}"]]],recipe)
    s = BeautifulSoup((RAW / "ss316.html").read_bytes(), "html.parser")
    inputs, responses = s.select("table")[2:4]
    def extract(t):
        return by_id([[cell.get_text(" ",strip=True) for cell in tr.select("td")]
                      for tr in t.select("tbody tr")])
    a, b = extract(inputs), extract(responses)
    assert len(a) == 45 and set(a) == set(b)
    cards["SS316L45"] = release("SS316L45",
        ["track_id","P_W","diameter_mm","D10_um","D90_um","carrier_L_min","v_mm_s",
         "W_mm","H_mm","A_add_mm2","catchment_percent","H_reported_spread_mm","catchment_reported_spread_pp"],
        [[f"SS316-{i:02}",p,spot,*size.split(" - "),gas,7.5,w,h.split(" ± ")[0],area,
          catch.split(" ± ")[0],h.split(" ± ")[1],catch.split(" ± ")[1]]
         for i in range(1,46) for size,p,spot,gas in [a[str(i)]]
         for w,h,area,catch in [b[str(i)]]],
        ["P_W","diameter_mm","D10_um","D90_um","carrier_L_min"])
    with zipfile.ZipFile(RAW / "ti64-parameters.zip") as archive:
        item, = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        ti = list(csv.reader(archive.read(item).decode("utf-8-sig").splitlines(),delimiter=";"))
    cards["Ti64"] = release("Ti64",
        ["track_id","P_W","v_mm_s","feed_g_s","raw_feed_g_min","carrier_L_min",
         "shield_L_min","diameter_mm","O2_ppm","H2O_ppm","standoff_mm"],
        [[f"Ti64-{int(i):03}",p,v,D(q)/60,q,*rest] for i,p,v,q,*rest in ti[1:]],recipe)
    cards["HEA8_LOCAL"] = {"rows": 0, "distinct_conditions": 0, "condition_groups": 0}
    write_csv(PROCESSED/"HEA8_LOCAL.csv",
              ["track_id","section_id","indent_id","z_mm","fusion_distance_mm","region",
               "HV","load_kgf","dwell_s","validity"], [])
    (Path("data/cards/counts.json")).write_text(json.dumps(cards,indent=2)+"\n",encoding="utf-8")
    hashes = {str(path.as_posix()): digest(path) for path in sorted(PROCESSED.glob("*.csv"))}
    (MANIFEST/"processed.json").write_text(json.dumps(hashes,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(cards,indent=2))
