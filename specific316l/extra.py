"""Recover S02 design rows from the previously audited publisher supplement."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree
import pandas as pd
from .extract import ROOT


def extract(doc):
    digest=hashlib.sha256(doc.read_bytes()).hexdigest()
    assert digest=="a5c860b3e14f63f7947b59092419c67590c1615e6b86c1555f5fe668b4cb5ff5"
    ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with ZipFile(doc) as z:
        tree=ElementTree.fromstring(z.read("word/document.xml"))
    table=tree.findall(".//w:tbl",ns)[2]
    rows=[["".join(n.text or "" for n in c.findall(".//w:t",ns)) for c in r.findall("w:tc",ns)]
          for r in table.findall("w:tr",ns)]
    assert rows[0][0]=="RunNO."
    df=pd.DataFrame(rows[1:],columns=["source_row","P","v","M","spot","height","dilution","HV"]).astype(float)
    df["source_row"]=df.source_row.astype(int)
    df["recipe"]=df[["P","v","M","spot"]].astype(str).agg("|".join,axis=1)
    assert list(df.source_row)==list(range(1,30)) and df.recipe.nunique()==25
    df.assign(table="Supplementary Table 3",sha256=digest).to_csv(ROOT/"data/s02_track.csv",index=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("doc",type=Path)
    extract(p.parse_args().doc)
