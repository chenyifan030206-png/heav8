from pathlib import Path
import numpy as np,pandas as pd,json,sys
for j in sys.argv[1:]:
    s=Path('../../jobs/'+j+'re/console.log').read_text(errors='ignore')
    a={ln.split()[0]:json.loads(ln.split(' ',1)[1]) for ln in s.splitlines() if ln.startswith(('HOT_M3 ','MIX_M3 '))}
    q=pd.read_csv(j+'_subcells.csv');q['comsol_hot']=np.asarray(a['HOT_M3'])*1.e9
    q['diff_mm3']=q.comsol_hot-q.hot_mm3
    q[['s','comsol_hot','hot_mm3','diff_mm3']].to_csv(j+'_cutcheck.csv',index=False)
    print(j,'max volume diff between COMSOL assembly formula and geometric subdivision, mm3',abs(q.diff_mm3).max())
    assert abs(q.diff_mm3).max()<1.e-6
