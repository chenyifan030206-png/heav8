import hashlib,itertools,subprocess,json
from pathlib import Path
import numpy as np
from phase1f2.real import datasets
from phase1f3.features import KEYS
from .common import CFG,ROOT,write

def coords(name,frame):
    p,v,q,_,_,_=KEYS[name]
    if name=="Ti64":return None,"LPBF separate"
    if q is None:return None,"mass flow absent; speed fixed"
    x=np.log(frame[[p,v,q]].to_numpy(float))
    return np.column_stack([x[:,0]-x[:,1],x[:,2]-x[:,1],x[:,1]]),"rpm proxy" if name=="HEA25" else "mass flow"

def run(parent):
    cov=[];rank=[];registry=[]
    for name,frame,fields,targets,g,sha in datasets(parent):
        group_count=frame[g].nunique()
        registry.append(dict(domain=name,recipes=group_count,rows=len(frame),source_sha256=sha,route="LPBF" if name=="Ti64" else "powder_DED",
                             historical_role="DEV",response="|".join(targets),
                             within_recipe="verified aggregate labels" if name in ("AIMEN","Ti64","Bon_IN625") else "within published process domain",
                             same_build="unknown at row level",cross_scale="nominal_match_different_feed" if name=="Bon_IN625" else "not demonstrated",
                             strength_joint="eligible within-domain" if name in ("AIMEN","Bon_IN625") else "UTS_EL only" if name=="Ti64" else "NA",
                             shared_real="NOT_EVALUABLE",notes="Bon single track 5.0 and blocks 5.20 g/min" if name=="Bon_IN625" else ""))
        x,kind=coords(name,frame)
        if x is None:
            for axis in ("E","M","S"):cov.append(dict(domain=name,axis=axis,class_="unavailable",reason=kind))
            continue
        x=x-x.mean(0)
        _,s,v=np.linalg.svd(x,full_matrices=False)
        keep=s>max(s[0]*1e-7,1e-10)
        projector=v[keep].T@v[keep]
        identity=np.eye(3)
        # Exclude pairs with different known strategies/hatch/height irrespective of proximity.
        extra=[k for k in fields if k not in KEYS[name][:3]]
        fixed=frame[extra].astype(str).agg("|".join,axis=1).to_numpy() if extra else np.repeat("",len(frame))
        groups=frame[g].to_numpy()
        for col,axis in enumerate(("E","M","S")):
            retained=0
            for a,b in itertools.combinations(range(len(frame)),2):
                if groups[a]==groups[b]:continue
                dx=x[b]-x[a];spill=np.linalg.norm(np.delete(dx,col))
                if abs(dx[col])<.02 or spill>CFG["approximate_log_tolerance"]:continue
                label="exact" if spill<=CFG["match_log_tolerance"] else "approximate"
                if fixed[a]!=fixed[b]:label="different_known_process"
                if kind=="rpm proxy" and label=="exact":label="exact_rpm_proxy"
                cov.append(dict(domain=name,axis=axis,class_=label,recipe_a=groups[a],recipe_b=groups[b],step=dx[col],off_axis=spill,
                                delta_E=dx[0],delta_M=dx[1],delta_S=dx[2],reason=kind))
                retained+=1
            if not retained:cov.append(dict(domain=name,axis=axis,class_="none",reason=kind))
            rank.append(dict(domain=name,axis=axis,rank=int(keep.sum()),singular_values="|".join(map(str,s)),
                             axis_rowspace_projection=projector[col,col],span=np.ptp(x[:,col]),basis=kind,
                             noise_relative_effect="NA: no independently calibrated noise at direction endpoints"))
    write("data_pairing_registry.csv",registry);write("contrast_coverage.csv",cov);write("identifiability_diagnostics.csv",rank)
    freeze=ROOT.parent/"phase1f3/reports"
    evidence={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(freeze.glob("*.csv"))}
    metadata=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                  baseline="7146877f00df4a9a8055cfefb2b3e623953a7bbb",config=CFG,frozen_inputs=evidence,
                  protocol_sha256=hashlib.sha256((ROOT.parent/"agent.md").read_bytes()).hexdigest())
    (ROOT/"reports/run_manifest.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
