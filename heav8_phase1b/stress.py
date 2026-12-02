"""Independent D09 mixed-composition and D10 direct-hardness stress sources."""
from pathlib import Path
import re

import pandas as pd

from .data import digest, group_recipes, index_csv


def list_rows(words, lower, upper, tolerance=2):
    lines=[]
    for word in sorted((w for w in words if lower <= w[1] <= upper), key=lambda w:w[1]):
        if not lines or abs(lines[-1][0][1]-word[1])>tolerance:
            lines.append([])
        lines[-1].append(word)
    return [sorted(line) for line in lines]


def extract(root, local):
    import pymupdf
    references=index_csv(root/"manifests/literature_manifest.csv","id")
    dest=local/"stress"
    dest.mkdir(exist_ok=True,parents=True)
    for study,page_id,n in (("D09",6,16),("D10",5,36)):
        rec=references[study]
        path=root/rec["pdf_local_filename"]
        sha=digest(path)
        if sha!=rec["pdf_sha256"]:
            raise ValueError(study+" source differs")
        with pymupdf.open(path) as document:
            words=document[page_id-1].get_text("words")
        text=(root/"_local/v3_text"/(study+".txt")).read_text(encoding="utf-8").split("\f")[page_id-1]
        records=[]
        if study=="D09":
            pattern=r"(?m)^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+A\d B\d C\d D\d E\d\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
            linear=[list(map(float,row)) for row in re.findall(pattern,text)]
            by_pos=[[float(w[4]) for w in row if re.fullmatch(r"\d+(?:\.\d+)?",w[4])]
                    for row in list_rows(words,356,523)]
            spec=dict(HV_load=float("nan"),dilution_definition="depth", speed_native_unit="mm/s", feed_native_unit="rpm")
            for run,mix,power,speed,feed,incline,hv,dilution,angle,delta in linear:
                records.append(dict(spec,row_id=f"D09-{int(run)}",source_row=int(run),
                                    mix=mix,power=power,speed=speed,speed_native=speed,feed=feed,
                                    feed_native=feed,incline=incline,HV=hv,dilution=dilution/100,
                                    dilution_native=dilution,contact_angle=angle,contact_angle_difference=delta))
        else:
            pattern=r"(?m)^\s*(\d+)\s+(\d(?: \d{3})?|\d{3})\s+(\d{3})\s+(\d{3})\s+([\d.]+)×10[−-](\d+)"
            parsed=re.findall(pattern,text)
            linear=[[float(r),float(p.replace(" ","")),float(v),float(h),float(m),float(e)]
                    for r,p,v,h,m,e in parsed]
            by_pos=[]
            for row in list_rows(words,128,632):
                if row[0][0]>72 or not row[0][4].isdigit():
                    continue
                power="".join(w[4] for w in row if 105<w[0]<135)
                speed=next(w[4] for w in row if 197<w[0]<223)
                hardness=next(w[4] for w in row if 312<w[0]<340)
                corr=next(w[4] for w in row if 434<w[0]<484)
                match=re.fullmatch(r"([\d.]+)×10[−-](\d+)",corr)
                by_pos.append(list(map(float,(row[0][4],power,speed,hardness,*match.groups()))))
            for run,power,speed,hv,coef,exp in linear:
                records.append(dict(row_id=f"D10-{int(run)}",source_row=int(run),power=power,
                                    speed=speed/60,speed_native=speed,speed_native_unit="mm/min",
                                    feed_native=14,feed_native_unit="g/min",spot_mm=3,overlap_ratio=.4,
                                    HV=hv,HV_load=.2,dwell_s=30,Icorr=coef*10**(-exp)))
        if len(records)!=n or by_pos!=linear:
            raise ValueError(f"{study} dual extraction mismatched ({len(records)}, {len(by_pos)}, expected {n})")
        raw=pd.DataFrame(records).assign(source_doi=rec["doi"],source_hash=sha,source_pdf_page=page_id,
                                         source_table=5 if study=="D09" else 2,specimen_id="UNKNOWN",
                                         batch_id="UNKNOWN",track_id="UNKNOWN",evidence="dual_extraction_agreed")
        raw,recipe=group_recipes(raw,study)
        if len(recipe)!=n:
            raise ValueError(study+" unique recipe count")
        raw.to_csv(dest/(study+"_runs.csv"),index=False)
        recipe.to_csv(dest/(study+".csv"),index=False)
