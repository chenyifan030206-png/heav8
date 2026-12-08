import pandas as pd
import numpy as np
from .run import OUT, ROOT


def main():
    d=pd.read_csv(ROOT.parent/"specific316l/results/performance_summary.csv")
    s=d[d.domain.eq("s02_track")&d.target.eq("HV")].set_index(["split","model"])
    checks=[
        ("fivefold","RSM_fixed_spot","R2",.847606),("fivefold","RSM_fixed_spot","MAE",8.094612),
        ("fivefold","RSM_fixed_spot","min_R2",.815416),("fivefold","RSM_fixed_spot","max_R2",.886017),
        ("feed","RSM_fixed_spot","R2",-2.367670),("feed","TrendGP_fixed_log","R2",.758797),
        ("feed","TrendGP_fixed_log","MAE",9.983717),("fivefold","SELECT","R2",.694815),
    ]
    rows=[]
    for split,model,metric,expected in checks:
        actual=s.loc[(split,model),metric]
        assert np.isclose(actual,expected,atol=1e-6,rtol=0),(split,model,metric,actual)
        rows.append(dict(split=split,model=model,metric=metric,provided=expected,frozen=actual))
    pd.DataFrame(rows).to_csv(OUT/"pr15_audit.csv",index=False)
    d[d.domain.eq("ye_track")].to_csv(OUT/"pr15_ye_reference.csv",index=False)


if __name__=="__main__":
    main()
