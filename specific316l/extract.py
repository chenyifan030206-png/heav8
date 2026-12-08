"""Extract numeric Ye observations from the exact author-supplied article."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import pandas as pd

ROOT=Path(__file__).resolve().parent
SHA="4a23a399f9ee00a51bf7b7f5322e3b4715938ecd9f5acf23b77986fd06c51f0b"


def extract(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!=SHA:
        raise ValueError("Unexpected Ye PDF hash")
    txt=subprocess.check_output(["pdftotext","-layout","-enc","UTF-8",str(pdf),"-"]).decode().replace("\r\n","\n")
    pages=txt.split("\f")
    schemas={
        "A.3": (15,439,["P","v","M","dilution","h","t"]),
        "B.1": (25,439,["P","v","M","dilution","h","t"]),
        "C.1": (25,440,["P","v","M","h","t","density","density_reported_spread","YS","UTS","EL"]),
    }
    result=[]
    for name,(count,page,columns) in schemas.items():
        page_index=page-425
        source=pages[page_index]
        if name=="B.1":
            # A.3 and B.1 share page 439. The latter is in the right column.
            marker="Table B.1\n"
            start=source.index(marker)
            body="\n".join(line[84:] for line in source[start+len(marker):].splitlines())
        else:
            body=source[source.index("Table "+name+"\n"):]
            if name=="A.3":
                body=body.split("Table B.1")[0]
        pattern=r"^\s{1,}([0-9]{1,2})\s+(?:(Factorial|Star|Center)\s+)?("+r"\d+(?:\.\d+)?(?:\s+(?:±\s+)?\d+(?:\.\d+)?){"+str(len(columns)-1)+r"})\s*$"
        rows=[]
        for row,kind,values in re.findall(pattern,body,re.M):
            vals=[float(v) for v in values.split() if v!="±"]
            rows.append(dict(table=name,page=page,pdf_page=page_index+1,source_row=int(row),
                             design=kind or ("Supplement" if name=="B.1" else "Block"),**dict(zip(columns,vals))))
        assert [r["source_row"] for r in rows]==list(range(1,count+1)),(name,len(rows))
        result.append(pd.DataFrame(rows))
    for name,frame in zip(("ye_track","ye_bulk"),(pd.concat(result[:2]),result[2])):
        frame=frame.assign(recipe=frame[["P","v","M"]].astype(str).agg("|".join,axis=1),pdf_sha256=SHA)
        assert frame.recipe.is_unique
        frame.to_csv(ROOT/"data"/(name+".csv"),index=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("pdf",type=Path)
    extract(parser.parse_args().pdf)
