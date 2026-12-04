"""Parse resolved publisher tables. Group at recipe where build linkage is unavailable."""
from pathlib import Path
from zipfile import ZipFile
import hashlib,json
import numpy as np
import pandas as pd
import openpyxl
ROOT=Path(__file__).resolve().parent
LOCAL=ROOT/"local"
OUT=ROOT/"reports"
CONFIG=json.loads((ROOT/"config.json").read_text())
X={"AIMEN":["power","speed","feed","strategy"],"LuoTi_round":["power","speed"],
   "LuoTi_flat":["power","speed"],"LuoAl":["power","speed","layer","hatch"]}
Y=["YS","UTS","EL"]
def write(name,rows):
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT/name,index=False,lineterminator="\n")
def book(rid,fragment):
    found=[p for p in LOCAL.glob(str(rid)+"_*.xlsx") if fragment.lower() in p.name.lower()]
    if len(found)!=1:raise ValueError(found)
    p=found[0]
    m=json.loads((LOCAL/f"{rid}.json").read_bytes())
    record=next(f for f in m["files"] if p.name==f"{rid}_"+f["key"])
    if "md5:"+hashlib.md5(p.read_bytes()).hexdigest()!=record["checksum"]:
        raise ValueError(p.name+" checksum")
    return openpyxl.load_workbook(p,read_only=True,data_only=True)
def numeric(v):return isinstance(v,(int,float)) and np.isfinite(v)
def average(vals):
    a=[v for v in vals if numeric(v)]
    return np.mean(a) if a else np.nan
def aimen():
    from phase1e.sources import SHA
    p=ROOT.parent.parent/"phase1e_worktree/phase1e/local/Testing.zip"
    assert hashlib.sha256(p.read_bytes()).hexdigest()==SHA
    with ZipFile(p) as z:
        specimens=pd.read_csv(z.open("Testing/coupons.csv"))
        params=pd.read_csv(z.open("Testing/parameters.csv"))
    specimens=specimens.rename(columns={"Rp0.2, [Mpa]":"YS","Rm, [Mpa]":"UTS","A [25mm] (%)":"EL","Average Vickers hardness [HV03]":"HV"})
    specimens["locator"]=[f"Testing/coupons.csv:{i}" for i in range(2,len(specimens)+2)]
    params=params.rename(columns={"Power [W]":"power","Speed [mm/s]":"speed","Material [g/min]":"feed",
                                  "Strategy":"strategy","Wall width [mm]":"width","Layer height [mm]":"height"})
    sums=specimens.groupby("ID")[Y+["HV"]].mean()
    frame=params.merge(sums,on="ID",validate="one_to_one")
    cols=X["AIMEN"]
    frame["group"]=frame[cols].apply(lambda r:"|".join(map(str,r)) if r.notna().all() else None,axis=1)
    frame["entity"]=frame.ID
    maprows=specimens.merge(frame[["ID","group"]],on="ID",how="left",validate="many_to_one")
    maprows=maprows.rename(columns={"ID":"build_id","Coupon":"specimen_locator"}).assign(domain="AIMEN",plate="unknown",geometry="coupon position coordinates")
    return frame,maprows

def luo(ti):
    rid,n=(6587905,42) if ti else (10008435,60)
    psp=list(book(rid,"PSP feature").worksheets[0].values)
    ia=1 if ti else 0
    valid={int(r[ia]):(i,r) for i,r in enumerate(psp,1) if numeric(r[ia]) and int(r[ia])==r[ia] and 1<=r[ia]<=n}
    assert set(valid)==set(range(1,n+1))
    raw=[]
    for k,(line,r) in valid.items():
        one=dict(recipe=k,entity="unknown",psp_row=line,power=r[2],speed=r[3],
                 porosity_ct=r[7] if ti else r[32],porosity_arch=r[9] if ti else r[34],
                 HV_PSP=r[31] if ti else r[36],PSP_UTS=r[33] if ti else r[38])
        if not ti:one.update(layer=r[4],hatch=r[5])
        raw.append(one)
    df=pd.DataFrame(raw)
    hv=list(book(rid,"vickers microhardness").worksheets[0].values)
    hard=[]
    if ti:
        for i,r in enumerate(hv[2:],3):
            if numeric(r[0]) and 1<=r[0]<=n:
                hard.extend(dict(recipe=int(r[0]),indent=j,HV=v,locator=f"Vickers/Sheet1:{i},{j+1}") for j,v in enumerate(r[1:11],1) if numeric(v))
    else:
        keys=None
        for i,r in enumerate(hv,1):
            if r[0]=="Processing parameter set":keys=r[1:16]
            if numeric(r[0]) and keys is not None and 1<=r[0]<=10:
                hard.extend(dict(recipe=int(k),indent=int(r[0]),HV=v,locator=f"Vickers/Sheet1:{i},{j+2}") for j,(k,v) in enumerate(zip(keys,r[1:16])) if numeric(k) and numeric(v))
    hv=pd.DataFrame(hard)
    df=df.merge(hv.groupby("recipe").HV.mean().rename("HV"),on="recipe",how="left")
    tables=book(rid,"mechanical property")
    tensile=[]
    for sh in tables:
        for i,r in enumerate(sh.values,1):
            if not numeric(r[0]) or not 1<=r[0]<=n:continue
            recipe=int(r[0])
            if ti:
                geo="round" if sh.title.startswith("Round") else "flat"
                tensile.append(dict(recipe=recipe,geometry=geo,specimen_locator=sh.title,locator=f"{sh.title}:{i}",UTS=r[1],YS=r[2],EL=r[4]))
            else:
                for j in range(3):
                    tensile.append(dict(recipe=recipe,geometry="flat",specimen_locator=f"reported replicate column {j+1}",
                                        locator=f"{sh.title}:{i},rep{j+1}",UTS=r[1+j],EL=r[4+j],YS=r[7+j]))
    t=pd.DataFrame(tensile)
    t[Y]=t[Y].apply(pd.to_numeric,errors="coerce")
    outputs={}
    for geo,d in t.groupby("geometry"):
        domain=f"LuoTi_{geo}" if ti else "LuoAl"
        g=d.groupby("recipe")[Y].mean()
        f=df.merge(g,on="recipe",how="left",validate="one_to_one")
        f["group"]=f[X[domain]].astype(str).agg("|".join,axis=1)
        outputs[domain]=f
    t["domain"]=np.where(t.geometry=="round","LuoTi_round","LuoTi_flat") if ti else "LuoAl"
    t=t.assign(build_id="unknown",plate="unknown")
    hv["domain"]="LuoTi" if ti else "LuoAl"
    return outputs,t,hv

def load():
    a,ma=aimen();ti,mt,ht=luo(True);al,ml,hl=luo(False)
    return dict(AIMEN=a,**ti,**al),pd.concat([ma,mt,ml],ignore_index=True),pd.concat([ht,hl],ignore_index=True)

def audit():
    frames,mapping,indent=load()
    for name in [*Y,"HV"]:
        mapping[name+"_observed"]=mapping[name].notna()
    write("build_specimen_mapping.csv",mapping.drop(columns=[*Y,"HV","Rp1, [Mpa]","E [Gpa]","STD Vickers hardness [HV03]"],errors="ignore"))
    aim=frames["AIMEN"]
    hv=aim.dropna(subset=["HV","group"])
    pair=[]
    for _,a in hv.iterrows():
        for _,b in aim[aim.group.eq(a.group)&aim.UTS.notna()].iterrows():
            pair.append(dict(hardness_build=a.entity,tensile_build=b.entity,group=a.group,
                             pairing="same build" if a.entity==b.entity else "same recipe different build"))
    write("aimen_hardness_join_audit.csv",pair)
    recurrence=[]
    records=mapping
    for name,b in records.groupby("domain"):
        unit="build_id" if name=="AIMEN" else "recipe"
        for t in Y:
            stats=b.groupby(unit,dropna=True)[t].agg(["count","std"])
            for key,row in stats[stats["count"]>1].iterrows():
                recurrence.append(dict(domain=name,response=t,unit=unit,id=key,n=int(row["count"]),sample_SD=row["std"]))
    write("measurement_repeatability.csv",recurrence)

    write("hardness_indent_inventory.csv",indent.drop(columns="HV"))
    inv=[];missing=[];groups=[]
    for dom,f in frames.items():
        for i,r in f.iterrows():groups.append(dict(domain=dom,group=r.group,entity=r.entity,source_recipe=r.get("recipe",r.entity)))
        for q in ("HV","width","height","porosity_ct","porosity_arch"):
            if q not in f:continue
            for t in Y:
                s=f[["group","entity",q,t]].dropna()
                inv.append(dict(domain=dom,aux=q,target=t,paired_rows=len(s),paired_recipe_groups=s.group.nunique(),
                                pairing="same build, distinct coupons possible" if dom=="AIMEN" else "same recipe only; build unknown",
                                same_build_pairs=len(s) if dom=="AIMEN" else "unknown",
                                all_aux_groups=f.loc[f[q].notna(),"group"].nunique()))
        for c in [v for v in [*X[dom],*Y,"HV","width","height","porosity_ct","porosity_arch"] if v in f]:
            missing.append(dict(domain=dom,field=c,rows=len(f),observed=f[c].notna().sum(),
                                with_group=f.loc[f[c].notna(),"group"].nunique(),missing=f[c].isna().sum()))
        print(dom,len(f),f.group.nunique(),f[Y+["HV"]].count().to_dict())
    write("paired_response_inventory.csv",inv);write("missingness_audit.csv",missing);write("group_manifest.csv",groups)
    write("source_registry.csv",[
        dict(source="AIMEN",doi="10.5281/zenodo.8090777",role="historical DEV",stage="POST_BUILD",file="Testing.zip"),
        dict(source="LuoTi",doi="10.5281/zenodo.6587905",role="new within-route DEV",stage="POST_BUILD",file="PSP, tensile and indent XLSX"),
        dict(source="LuoAl",doi="10.5281/zenodo.10008435",role="new within-route DEV",stage="POST_BUILD",file="PSP, tensile, Archimedes, geometry and indent XLSX"),
        dict(source="Ye316L",doi="10.1016/j.jmapro.2025.11.055",role="source audit",stage="NA",file="Appendix C.1; see access audit"),
        dict(source="Bon_IN625",doi="10.1007/s11665-026-14887-8",role="historical comparison",stage="NA",file="Phase I-F Bon audit; four groups")])
    raw=sorted(LOCAL.glob("*.xlsx"))
    file=ROOT.parent.parent/"phase1e_worktree/phase1e/local/Testing.zip"
    write("source_hashes.csv",[dict(file=f.name,bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in [file,*raw]])
if __name__=="__main__":audit()
