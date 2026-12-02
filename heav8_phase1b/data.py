"""Read-only source audit and a sealed confirmation boundary."""
from collections import Counter
import csv
from hashlib import file_digest
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

DEV = ("HEA25", "HEA16", "D02", "D04")
CONFIRM = ("D03", "D05")
STRESS = ("D09", "D10")
INPUTS = {
    "HEA25": ("power", "speed", "feed"), "HEA16": ("power", "speed", "feed"),
    "D02": ("power", "speed", "feed"), "D04": ("power", "speed", "feed"),
    "D03": ("power", "speed", "feed", "spot"), "D05": ("power", "speed", "feed"),
    "D09": ("power", "speed", "feed", "mix", "incline"), "D10": ("power", "speed"),
}
AUX = {"HEA25": ("dilution", "width", "height"), "HEA16": ("dilution", "aspect"),
       "D02": ("dilution", "aspect"), "D04": ("dilution", "aspect"),
       "D03": ("dilution", "height"), "D05": ("dilution",), "D09": ("dilution",), "D10": ()}
SOURCE_TABLES = {
    "D02": ("CCD experiment and results.", "2.3. Characterization", 4, "3", 20, 8),
    "D04": ("BBD matrix and experimental data.", "W/H = ", 6, "5", 17, 9),
    "D05": ("Experimental results of the BBD matrix.", "3.1)", 5, "3", 17, 6),
}
NUMBER = r"[-+]?\d+(?:\.\d+)?"
PROTOCOL_SHA = "c1232a8fe1716c14cff15d0ded6338f02656df76dbe2418075492472cb5bf07a"


def digest(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def index_csv(path, key):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return {row[key]: row for row in csv.DictReader(stream)}


def _numerical_rows(entries, width, expected, index_col):
    rows = []
    for row in entries:
        values = [str(cell or "").strip().replace("#", "").replace("%", "").strip() for cell in row]
        if len(values) == width and all(re.fullmatch(NUMBER, cell) for cell in values):
            rows.append(list(map(float, values)))
    if len(rows) != expected or sorted(int(row[index_col]) for row in rows) != list(range(1, expected + 1)):
        raise ValueError(f"Source row count or IDs differ: {len(rows)} expected {expected}")
    return sorted(rows, key=lambda row: row[index_col])


def pdf_rows(root, study):
    """Compare independent geometry-based and plain-text table readings cell by cell."""
    import pymupdf
    record = index_csv(root / "manifests/literature_manifest.csv", "id")[study]
    path = root / record["pdf_local_filename"]
    sha = digest(path)
    if sha != record["pdf_sha256"]:
        raise ValueError(f"{study} source PDF hash mismatch")
    start, end, page, number, expected, width = SOURCE_TABLES[study]
    limits = {"D02": (40, 232, 286, 406), "D04": (44, 99, 554, 248),
              "D05": (42, 484, 280, 629)}
    with pymupdf.open(path) as document:
        words = document[page - 1].get_text("words", clip=pymupdf.Rect(limits[study]))
    ordered = sorted(words, key=lambda word: word[1])
    lines = []
    for word in ordered:
        if not lines or word[1] - lines[-1][0][1] > 1.5:
            lines.append([])
        lines[-1].append(word)
    positional = [[word[4] for word in sorted(line) if word[4] != "%"] for line in lines]
    raw = (root / "_local/v3_text" / (study + ".txt")).read_text(encoding="utf-8")
    body = raw.split(start, 1)[1].split(end, 1)[0]
    if study == "D02":
        parser = r"(?<![\d.])(\d{1,2})\s+(\d{1,2})#\s+" + r"\s+".join([f"({NUMBER})"] * 6)
    elif study == "D05":
        parser = r"(?<![\d.])(\d{1,2})\s+(\d{4})\s+(" + NUMBER + r")\s+(\d+)\s+(\d+)\s*%\s+(\d{3})"
    else:
        parser = r"(?m)^\s*(\d{1,2})\s+(\d{1,2})\s+(\d{4})\s+" + r"\s+".join([f"({NUMBER})"] * 6)
    id_col = 0 if study == "D05" else 1
    text_rows = _numerical_rows(re.findall(parser, body), width, expected, id_col)
    geometry_rows = _numerical_rows(positional, width, expected, id_col)
    if geometry_rows != text_rows:
        raise ValueError(f"{study}: positional and text extraction disagree")
    return text_rows, dict(source_doi=record["doi"], source_hash=sha, source_pdf_page=page,
                           source_table=number, evidence="dual_extraction_agreed")


def d03_rows(root):
    path = root / "supplementary/D03_S01.docx"
    rec = index_csv(root / "manifests/supplementary_manifest.csv", "id")["D03"]
    sha = digest(path)
    if sha != rec["sha256"]:
        raise ValueError("D03 supplement hash mismatch")
    names = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    tree = ET.fromstring(xml)
    table = tree.findall(".//w:tbl", names)[2]
    cell_text = lambda cell: "".join(t.text or "" for t in cell.findall(".//w:t", names))
    rows = [[cell_text(cell) for cell in row.findall("w:tc", names)]
            for row in table.findall("w:tr", names)]
    # Independently read paragraph cell contents through the Word document library.
    from docx import Document
    docx_rows = [[cell.text for cell in row.cells] for row in Document(path).tables[2].rows]
    clean = _numerical_rows(rows, 8, 29, 0)
    if clean != _numerical_rows(docx_rows, 8, 29, 0):
        raise ValueError("D03 double extraction disagrees")
    return clean, dict(source_doi=rec["doi"], source_hash=sha, source_pdf_page=None,
                       source_table="Supplementary 3", evidence="dual_extraction_agreed")


def literature_frame(root, study):
    rows, source = d03_rows(root) if study == "D03" else pdf_rows(root, study)
    records = []
    for row in rows:
        if study == "D02":
            _, run, power, speed, feed, hv, dilution, aspect = row
            normalized = dict(speed=speed / 60, aspect=aspect, wavelength_nm=455, spot_mm=3,
                              dwell_s=15, speed_unit_evidence="mm/min converted to mm/s")
            units, definition, load = "mm/min", "depth", 0.2
        elif study == "D04":
            _, run, power, speed, feed, dilution, aspect, hv, porosity = row
            normalized = dict(speed=speed, aspect=aspect, porosity=porosity / 100, dwell_s=15,
                              hardness_load_N=2, speed_unit_evidence="mm/s inferred from Tables 3–4 and validation")
            units, definition, load = "m/s", "area", 0.2
        elif study == "D03":
            run, power, speed, feed, spot, height, dilution, hv = row
            normalized = dict(speed=speed, spot=spot, height=height, dwell_s=10)
            units, definition, load = "mm/s", "area", 0.1
        else:
            run, power, speed, feed, dilution, hv = row
            normalized = dict(speed=speed, dwell_s=15)
            units, definition, load = "r/min", "Eq. 3.3 identifies area and depth ratios as equivalent", 1.0
        records.append(dict(source, **normalized, row_id=f"{study}-{run:02.0f}", power=power,
                            speed_native=speed, speed_native_unit=units, feed_native=feed,
                            feed_native_unit="g/min", feed=feed / 60, HV=hv, HV_load=load,
                            dilution_native=dilution, dilution=dilution / 100,
                            dilution_definition=definition, source_row=int(run),
                            specimen_id="UNKNOWN", batch_id="UNKNOWN", track_id="UNKNOWN"))
    return pd.DataFrame(records)


def frozen_frame(parent, study):
    path = parent / "data/processed" / (study + ".csv")
    raw = pd.read_csv(path)
    result = pd.DataFrame({"row_id": raw.track_id, "track_id": raw.track_id, "source_row": raw.index + 1,
                          "power": raw.P_W, "speed": raw.v_mm_s, "HV": raw.HV,
                          "HV_load": raw.load_kgf, "dilution": raw.dilution_fraction,
                          "specimen_id": raw.coupon_id.fillna("UNKNOWN"), "batch_id": raw.batch_id.fillna("UNKNOWN"),
                          "source_hash": digest(path), "frozen_group": raw.split_group_id,
                          "evidence": "Phase I cell review inherited"})
    if study == "HEA25":
        result = result.assign(feed=raw.feeder_rpm, feed_native=raw.feeder_rpm, feed_native_unit="rpm",
                               speed_native=raw.raw_speed_mm_min, speed_native_unit="mm/min",
                               width=raw.W_mm, height=raw.H_mm, dwell_s=raw.dwell_s,
                               dilution_definition="mixed area and depth (frozen)",
                               dilution_native=raw.raw_dilution_percent)
    else:
        result = result.assign(feed=raw.feed_g_s, feed_native=raw.raw_feed_g_min, feed_native_unit="g/min",
                               speed_native=raw.v_mm_s, speed_native_unit="mm/s", aspect=raw.aspect_ratio,
                               dilution_definition="unclear (frozen)", dilution_native=raw.dilution_fraction)
    return result


def group_recipes(raw, study):
    frame = raw.copy()
    frame["source_id"] = study
    keys = frame[list(INPUTS[study])].apply(tuple, axis=1)
    ids = {key: f"{study}-R{i:02}" for i, key in enumerate(sorted(set(keys)), 1)}
    frame["recipe_id"] = keys.map(ids)
    parent = {key: key for key in ids.values()}

    def find(key):
        while parent[key] != key:
            key = parent[key]
        return key

    for col in ("specimen_id", "batch_id", "frozen_group"):
        if col not in frame:
            continue
        known = frame[col].notna() & ~frame[col].isin(["UNKNOWN", ""])
        for _, rows in frame[known].groupby(col):
            roots = sorted(set(find(x) for x in rows.recipe_id))
            for current in roots[1:]:
                parent[current] = roots[0]
    frame["split_group_id"] = frame.recipe_id.map(find)
    outcomes = ["HV", *AUX[study], *[c for c in ("porosity",) if c in frame]]
    grouped = frame.groupby("recipe_id", sort=True)
    recipe = grouped[[*INPUTS[study], *outcomes]].mean().reset_index()
    recipe["split_group_id"] = grouped.split_group_id.first().to_numpy()
    recipe["n_runs"] = grouped.size().to_numpy()
    for col in outcomes:
        if frame[col].isna().any():
            raise ValueError(f"{study}: incomplete core outcome {col}")
        recipe[col + "_sd"] = grouped[col].std().to_numpy()
    return frame, recipe


def audit_dev(parent, local):
    root = parent / "phase1b_literature"
    expected = {"HEA25": (25, 25), "HEA16": (16, 16), "D02": (20, 15), "D04": (17, 13)}
    summary = {}
    for study, counts in expected.items():
        raw = frozen_frame(parent, study) if study.startswith("HEA") else literature_frame(root, study)
        raw, recipes = group_recipes(raw, study)
        if (len(raw), len(recipes)) != counts:
            raise ValueError(f"{study} run or recipe count mismatch")
        directory = local / "dev"
        directory.mkdir(parents=True, exist_ok=True)
        raw.to_csv(directory / (study + "_runs.csv"), index=False)
        data = directory / (study + ".csv")
        recipes.to_csv(data, index=False)
        summary[study] = dict(n_runs=len(raw), n_recipes=len(recipes),
                              n_split_groups=recipes.split_group_id.nunique(),
                              n_specimens=int(raw[raw.specimen_id != "UNKNOWN"].specimen_id.nunique()),
                              n_batches=int(raw[raw.batch_id != "UNKNOWN"].batch_id.nunique()),
                              repeated_recipe_sizes=sorted(Counter(raw.recipe_id).values(), reverse=True)[:2],
                              source_sha256=raw.source_hash.iloc[0], recipe_sha256=digest(data))
    write_json(local / "dev_audit.json", summary)
    return summary


def confirmation_guard(local):
    path = local / "dev_freeze.json"
    if not path.is_file():
        raise PermissionError("Confirmation labels sealed until DEV outputs have been frozen")
    freeze = json.loads(path.read_text(encoding="utf-8"))
    if freeze.get("protocol_sha") != PROTOCOL_SHA or not freeze.get("files"):
        raise PermissionError("Invalid DEV freeze")
    for name, sha in freeze["files"].items():
        if digest(local / name) != sha:
            raise PermissionError(f"DEV freeze mismatch: {name}")
    for name, sha in freeze.get("configuration_sha256", {}).items():
        if digest(Path(name)) != sha:
            raise PermissionError(f"Frozen configuration mismatch: {name}")


def open_confirm(parent, local):
    confirmation_guard(local)
    root = parent / "phase1b_literature"
    output = local / "confirm"
    output.mkdir(parents=True, exist_ok=True)
    audit = {}
    from .splits import split_manifest
    for study in CONFIRM:
        try:
            raw, recipes = group_recipes(literature_frame(root, study), study)
            expected = (29, 25) if study == "D03" else (17, 13)
            if (len(raw), len(recipes)) != expected:
                raise ValueError(study + " count mismatch")
            raw.to_csv(output / (study + "_runs.csv"), index=False)
            recipes.to_csv(output / (study + ".csv"), index=False)
            split_path = output / (study + "_splits.json")
            write_json(split_path, split_manifest(recipes))
            audit[study] = dict(status="OPENED", run_count=len(raw), recipe_count=len(recipes),
                                source_sha256=raw.source_hash.iloc[0], output_sha256=digest(output/(study+".csv")),
                                split_sha256=digest(split_path),
                                role="OVERLAP_UNRESOLVED_STRESS" if study=="D03" else "ROTARY_STRESS")
        except (ValueError, KeyError, IndexError, ModuleNotFoundError) as error:
            audit[study] = dict(status="DATA_BLOCKED", error=f"{type(error).__name__}: {error}")
    import datetime
    write_json(local/"confirm_open_log.json",
               dict(opened_utc=datetime.datetime.now(datetime.UTC).isoformat(),
                    dev_freeze_sha256=digest(local/"dev_freeze.json"), sources=audit))
