"""Transcribe measured Ni60 track geometry without pooling hardness domains."""
import hashlib
from pathlib import Path
import re
import subprocess
import numpy as np
import pandas as pd
from sklearn.model_selection import LeaveOneGroupOut
from specific316l.models import ordinary
from specific316l.run import metric
from .run import ROOT,OUT


def extract(pdf):
    text=subprocess.check_output(["pdftotext","-layout","-enc","UTF-8",str(pdf),"-"]).decode()
    a=re.findall(r"^[ ]*(A\d{1,2})[ ]+(\d[ ]\d{3})[ ]+(\d)[ ]+(\d\.\d)",text,re.M)
    number=r"(\d+(?:\.\d+)?)"
    b=re.findall(r"^[ ]*(A\d{1,2})[ ]+"+r"[ ]+".join([number]*6)+r"[ ]*\r?$",text,re.M)
    x=pd.DataFrame(a,columns=["recipe","P","v","feed_rpm"])
    x["P"]=x.P.str.replace(" ","")
    x[x.columns[1:]]=x[x.columns[1:]].astype(float)
    y=pd.DataFrame(b,columns=["recipe","cracks_per_mm","height_mm","depth_mm","width_mm","shape_factor","depth_dilution_pct"])
    y[y.columns[1:]]=y[y.columns[1:]].astype(float)
    d=x.merge(y,on="recipe",validate="one_to_one")
    assert len(d)==16 and d.recipe.nunique()==16
    d=d.assign(input_table="3 p305",response_table="4 p306",pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest())
    d.to_csv(ROOT/"data/ni60_tracks.csv",index=False)


def run():
    d=pd.read_csv(ROOT/"data/ni60_tracks.csv")
    x=d[["P","v","feed_rpm"]].to_numpy()
    rows=[]
    for a,b in LeaveOneGroupOut().split(x,groups=d.feed_rpm):
        for target in ("height_mm","width_mm","depth_dilution_pct"):
            y=d[target].to_numpy()
            p=ordinary(x[a],y[a],x[b],"TrendGP",(2.,.12),"log")
            rows.extend(dict(target=target,recipe=d.recipe.iloc[i],actual=y[i],prediction=v,residual=y[i]-v,
                             held_feed_rpm=x[i,2]) for i,v in zip(b,p))
    df=pd.DataFrame(rows)
    df.to_csv(OUT/"ni60_quality_points.csv",index=False)
    pd.DataFrame([dict(target=k,**metric(g)) for k,g in df.groupby("target")]).to_csv(
        OUT/"ni60_quality_metrics.csv",index=False)


if __name__=="__main__":
    import sys
    if len(sys.argv)>1:
        extract(Path(sys.argv[1]))
    run()
