"""Audited open source adapters. No cross-route source pools."""
import csv
import hashlib
import io
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import numpy as np

DATA = Path(__file__).resolve().parent/"local"
SHA = "776d72ae06d4c0c07c7654e79d53472fe309d6f2cff3889b476a7635aac04faa"


def aimen():
    with ZipFile(io.BytesIO(verified_zip())) as archive:
        coupons = list(csv.DictReader(io.TextIOWrapper(archive.open("Testing/coupons.csv"), encoding="utf-8")))
        recipes = list(csv.DictReader(io.TextIOWrapper(archive.open("Testing/parameters.csv"), encoding="utf-8")))
    by_piece = defaultdict(list)
    for row in coupons:
        vals = [row[k] for k in ("Rp0.2, [Mpa]", "Rm, [Mpa]", "A [25mm] (%)")]
        if all(vals):
            by_piece[row["ID"]].append([float(v) for v in vals])
    grouping = defaultdict(list)
    for row in recipes:
        keys = ("Power [W]", "Speed [mm/s]", "Material [g/min]", "Strategy")
        if not all(row[k] for k in keys) or row["ID"] not in by_piece:
            continue
        power, velocity, feed, strategy = (float(row[k]) for k in keys)
        # Round the effective diameter to 2 decimals after recovering area from reported density.
        d = round(2*np.sqrt(power/(np.pi*float(row["Power density [W/mm2]"]))), 2)
        grouping[(power, velocity, d, feed, int(strategy))].append((row["ID"], np.mean(by_piece[row["ID"]], axis=0)))
    features, outcomes, groups = [], [], []
    for (power, velocity, d, feed, strategy), builds in sorted(grouping.items()):
        features.append([power, velocity, d, feed, *[int(strategy == j) for j in (1, 2, 3)]])
        outcomes.append(np.mean([value for _, value in builds], axis=0))
        groups.append("|".join(build for build, _ in builds))
    return np.array(features), np.array(outcomes), np.array(groups)


def verified_zip():
    data = (DATA/"Testing.zip").read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Unexpected AIMEN archive")
    return data


def ti_table():
    body = (DATA/"Ti_oa.xml").read_bytes()
    digest = "df06eec259892a0068ad392b7a2761428cbdc73837e8fe22dce0dab6ccec6eb5"
    if hashlib.sha256(body).hexdigest() != digest:
        raise ValueError("Unexpected Lee et al. article XML")
    table = ET.fromstring(body).find(".//table-wrap[@id='Tab1']/table/tbody")
    features, outcomes, groups = [], [], []
    for tr in table.findall("tr"):
        cells = ["".join(td.itertext()).strip() for td in tr]
        group, power, speed, temp, duration, _, uts, elongation = cells[-8:]
        features.append([float(power), float(speed), 0.048, 0.050, float(temp), float(duration)])
        outcomes.append([float(uts.split("±")[0]), float(elongation.split("±")[0])])
        groups.append(group)
    return np.array(features), np.array(outcomes), np.array(groups)


def real_jobs():
    x, y, ids = aimen()
    t, z, ti_ids = ti_table()
    return [
        ("AIMEN_316L", x, y[:, j], ids, [], "REAL_WITHIN_SOURCE", label)
        for j, label in enumerate(("YS_MPa", "UTS_MPa", "EL_pct"))
    ] + [
        ("LEE_TI64", t, z[:, j], ti_ids, [], "REAL_SELECTED_CONDITION_DIAGNOSTIC", label)
        for j, label in enumerate(("UTS_MPa", "EL_pct"))
    ]


def admit_source(target_study, source_study, target_route, source_route, x, y):
    if target_study == source_study:
        raise ValueError("Source has the same study as the complete held-out target")
    if target_route != source_route:
        raise ValueError("Source has incompatible manufacturing route")
    return x, y
