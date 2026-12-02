"""Cross-check D01 geometry without resolving the publisher's dilution ambiguity."""
import argparse
from pathlib import Path
import re

import pandas as pd

from .data import digest, index_csv


def audit(root, dest):
    import pymupdf

    paper=index_csv(root/"manifests/literature_manifest.csv","id")["D01"]
    path=root/paper["pdf_local_filename"]
    if digest(path)!=paper["pdf_sha256"]:
        raise ValueError("D01 source hash mismatch")
    with pymupdf.open(path) as pdf:
        region=pymupdf.Rect(40,93,557,563)
        words=pdf[9].get_text("words",clip=region)
        # The dilution and HAZ columns change x/y alignment within the printed table.
        columns=((40,61),(93,112),(150,166),(222,241),(294,320),(365,435),(474,545))
        data=[]
        for left,right in columns:
            values=[w for w in words if left <= w[0] < right and re.fullmatch(r"\d+(\.\d+)?",w[4])]
            data.append([float(w[4]) for w in sorted(values,key=lambda w:w[1])])
    if set(map(len,data))!={27} or data[0]!=list(range(1,28)):
        raise ValueError(f"D01 Table 4 column counts: {list(map(len,data))}")
    rd=pd.DataFrame(dict(zip(("source_row","power_kW","speed_m_min","powder_g_min","aspect",
                              "dilution_raw","HAZ_depth_um"),data)))
    transcribed=[
        (1.8,2,9,434,494,3045),(2.1,2,9,493,614,3236),(2.4,2,9,401,794,3085),
        (2.1,2,18,407,715,2885),(2.1,3,18,485,319,3139),(2.1,4,18,238,345,2934),
        (2.1,3,9,201,474,2224),(2.1,3,18,485,319,3139),(2.1,3,27,385,220,3183),
    ]
    # Numeric check from linearized page text, independent of visual transcription.
    text=(root/"_local/v3_text/D01.txt").read_text(encoding="utf-8")
    page=text.split("\f")[4]
    for *_,h1,h2,width in transcribed:
        if not re.search(rf"\b{h1}\s+{h2}\s+{width}\b",page):
            raise ValueError("D01 visual and searchable Table 3 disagree")
    tab3=pd.DataFrame(transcribed,columns=["power_kW","speed_m_min","powder_g_min","h1_um","h2_um","width_um"])
    tab3.insert(0,"source_T3_row",range(1,len(tab3)+1))
    merged=tab3.merge(rd,on=["power_kW","speed_m_min","powder_g_min"],validate="many_to_one")
    merged["Eq1_fraction"]=merged.h2_um/(merged.h1_um+merged.h2_um)
    merged["Eq1_minus_printed"]=merged.Eq1_fraction-merged.dilution_raw
    merged["aspect_delta"]=merged.width_um/merged.h1_um-merged.aspect
    merged["HAZ_minus_h2_um"]=merged.HAZ_depth_um-merged.h2_um
    merged["source_hash"]=paper["pdf_sha256"]
    dest.mkdir(exist_ok=True,parents=True)
    rd.to_csv(dest/"D01_table4.csv",index=False)
    merged.to_csv(dest/"D01_table3_vs_table4.csv",index=False)
    print("D01 matched",len(merged),"tab3 rows",len(tab3.drop(columns="source_T3_row").drop_duplicates()),
          "unique; ratio 1 with finite aspect",rd[rd.dilution_raw==1].source_row.to_list())
    print("Max absolute dilution discrepancy",merged.Eq1_minus_printed.abs().max())


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("literature",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    audit(args.literature,args.output)
