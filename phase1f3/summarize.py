import numpy as np
import pandas as pd
from .common import OUT,write

def run():
    x=pd.read_csv(OUT/"negative_transfer_tail_risk.csv")
    rows=[]
    for labels,blocks in [(("model",),x.groupby(["model"])),
                          (("model","case","shot","mode"),x.groupby(["model","case","shot","mode"]))]:
        for key,g in blocks:
            z=g.delta_MAE;n=max(1,int(np.ceil(.1*len(g))))
            rows.append(dict(**dict(zip(labels,key)),n=len(g),MAE_delta_median=z.median(),MAE_delta_mean=z.mean(),
                             worst_10pct_absolute=z.nlargest(n).mean(),worst_10pct_relative=g.relative.nlargest(n).mean(),
                             severe_rate=g.severe.mean(),improved_rate=(z < -1e-10).mean()))
    write("negative_transfer_summary.csv",rows)
    r=pd.read_csv(OUT/"real_data_metrics.csv")
    pa=r[r.status=="OK"].pivot(index=["domain","target","seed","shot"],columns="model",values="MAE")
    results=[]
    for (domain,target),f in pa.groupby(level=[0,1]):
        for m in f.columns:
            d=f[m]-f.generic_integral
            results.append(dict(domain=domain,target=target,model=m,n=d.notna().sum(),median_MAE=f[m].median(),
                                median_paired_delta_vs_generic=d.median(),worse_rate=(d>1e-10).mean()))
    write("real_response_summary.csv",results)
if __name__=="__main__":run()
