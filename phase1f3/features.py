"""Named, provenance-bound manufacturing features."""
import numpy as np
KEYS={
 "HEA25":("power","speed","feed",None,None,None),
 "HEA16":("power","speed","feed",None,None,None),
 "D02":("power","speed","feed",None,None,None),
 "D04":("power","speed","feed",None,None,None),
 "IN71820":("P_W","v_mm_s","feed_g_s",None,None,None),
 "SS316L45":("P_W","v_mm_s",None,"diameter_mm",None,None),
 "AIMEN":("P","speed","feed","spot",None,None),
 "Ti64":("P","speed",None,None,"hatch","layer"),
 "Bon_IN625":("power_W","speed_mm_min","block_feed_g_min",None,"block_hatch_mm","block_z_increment_mm")}
RAW_UNITS={"P_W":"W","power":"W","P":"W","speed":"mm/s","v_mm_s":"mm/s","speed_mm_min":"mm/min","feed_g_s":"g/s",
           "block_feed_g_min":"g/min","diameter_mm":"mm","spot":"mm","hatch":"mm","layer":"mm",
           "block_hatch_mm":"mm","block_z_increment_mm":"mm","carrier_L_min":"L/min","D10_um":"um","D90_um":"um",
           "heat_C":"degC","heat_h":"h","S1":"indicator","S2":"indicator","S3":"indicator"}
def contract(name,frame,fields):
    pn,vn,fn,dn,hn,tn=KEYS[name]
    v=frame[vn].to_numpy(float)/(60 if vn=="speed_mm_min" else 1)
    p=frame[pn].to_numpy(float)
    columns=list(fields)
    raw=frame[columns].to_numpy(float)
    out={"line_energy":p/v}; units={"line_energy":"J/mm"}
    provenance={"line_energy":pn+"/"+vn+"; speed converted to mm/s"}
    if fn is not None:
        if name=="HEA25":
            out["rpm_per_speed"]=frame[fn].to_numpy()/v;units["rpm_per_speed"]="rpm*s/mm"
            provenance["rpm_per_speed"]="Feeder speed proxy; no audited conversion"
        else:
            div=60 if name in ("AIMEN","Bon_IN625") else 1
            out["line_mass"]=frame[fn].to_numpy()/div/v;units["line_mass"]="g/mm"
            provenance["line_mass"]=fn+" in g/s after conversion when necessary"
    if dn:
        out["nominal_interaction_time"]=frame[dn].to_numpy()/v;units["nominal_interaction_time"]="s"
        provenance["nominal_interaction_time"]=dn+"/speed; AIMEN d derived from reported nominal power density"
    if name=="Ti64":
        out["volumetric_energy"]=p/v/frame[hn].to_numpy()/frame[tn].to_numpy()
        units["volumetric_energy"]="J/mm^3";provenance["volumetric_energy"]="LPBF geometry, not DED"
    for f in fields:
        if f in (pn,vn,fn,dn):continue
        out[f]=frame[f].to_numpy(float);units[f]=RAW_UNITS.get(f,"as reported");provenance[f]="dataset named field"
    records=[dict(domain=name,route="LPBF" if name=="Ti64" else "powder_DED",view="raw",feature=f,
                  unit=("rpm" if name=="HEA25" else "g/min" if name=="AIMEN" else "g/s") if f=="feed" else RAW_UNITS.get(f,"as reported"),
                  provenance="named frozen field",available=True,constant=frame[f].nunique()==1) for f in fields]
    for f in ("line_energy","line_mass","rpm_per_speed","nominal_interaction_time","volumetric_energy","thermal_history"):
        records.append(dict(domain=name,route="LPBF" if name=="Ti64" else "powder_DED",view="physical",feature=f,unit=units.get(f,""),
                            provenance=provenance.get(f,"no verified value/route"),available=f in out,
                            constant=len(np.unique(out[f]))==1 if f in out else ""))
    for f in set(out)-{"line_energy","line_mass","rpm_per_speed","nominal_interaction_time","volumetric_energy","thermal_history"}:
        records.append(dict(domain=name,route="LPBF" if name=="Ti64" else "powder_DED",view="physical",feature=f,
                            unit=units[f],provenance=provenance[f],available=True,constant=len(np.unique(out[f]))==1))
    return raw,np.column_stack(list(out.values())),records
