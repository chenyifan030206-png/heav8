"""Cross-check Springer HTML and PDF and inventory the optional Zenodo images."""
import json
from pathlib import Path
import re
import subprocess
import zipfile

from heav8.data import table,review,write_csv,digest

ROOT=Path("data/raw")
M=Path("data/manifests")
SOURCES={
    "in718.pdf":"https://link.springer.com/content/pdf/10.1007/s40194-026-02629-2.pdf",
    "ss316-datacite.json":"https://api.datacite.org/dois/10.1184/R1/26065804",
    "ti64-macrographs.zip":"https://zenodo.org/records/19727700/files/Macrographs_DED_LB_Powder_Ti_alloy.zip?download=1",
}
sha={name:{"url":url,"sha256":digest(ROOT/name),"status":200} for name,url in SOURCES.items()}
(M/"auxiliary-sources.json").write_text(json.dumps(sha,indent=2)+"\n",encoding="utf-8")
pdf=subprocess.check_output(["pdftotext","-layout",str(ROOT/"in718.pdf"),"-"],encoding="utf-8")
rows=[line.replace("−","-").split() for line in pdf.splitlines() if re.search(r"\bT\d{1,2}\s+[−\d]",line)]
runs=[[item for item in row if item] for row in rows]
by_table={4:[],5:[]}
for line in pdf.splitlines():
    if not re.search(r"\bT\d{1,2}\s+[−\d]",line):
        continue
    row=line.replace("−","-").split()
    first=next((i for i,x in enumerate(row) if re.fullmatch(r"T\d{1,2}",x)),None)
    if first is None:
        continue
    values=row[first:]
    if len(values)==7 and re.fullmatch(r"\d+,\d{3}",values[-1]):
        by_table[4].append(values)
    if len(values)==10 and all(re.fullmatch(r"-?\d+\.\d{4}",x) for x in values[1:]):
        by_table[5].append(values)
diff=[]
for n in (4,5):
    html=[[x.replace("−","-") for x in row] for row in table(f"in718-table{n}.html","table")[1:]]
    diff.extend(review(html,by_table[n],20,f"IN718 Table {n}"))
write_csv(M/"IN718-cell-review.csv",["locator","source_id","matched_cells","status"],diff)
with zipfile.ZipFile(ROOT/"ti64-macrographs.zip") as z:
    assert z.testzip() is None
    files=sorted((int(Path(info.filename).stem),info.filename,info.file_size)
                 for info in z.infolist() if info.filename.lower().endswith(".jpg"))
assert len(files)==len({row[0] for row in files}) and all(1<=i<=125 for i,_,_ in files)
write_csv(M/"Ti64-macrograph-index.csv",["recipe_number_candidate","archive_entry","size_bytes"],files)
print(f"{len(diff)} IN718 rows matched; {len(files)} valid Ti64 macrographs indexed")
