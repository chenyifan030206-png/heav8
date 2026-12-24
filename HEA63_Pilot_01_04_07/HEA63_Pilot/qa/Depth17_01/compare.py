from pathlib import Path
import numpy as np,pandas as pd
r=Path('../HEA63_FV2_Depth17')
rows=[]
for p in [*sorted(Path('results').glob('*.csv')),*map(Path,['plan.csv','runsheet.csv','indents.csv'])]:
 a=pd.read_csv(p); b=pd.read_csv(r/p)
 err=0
 try:
    pd.testing.assert_frame_equal(a,b,rtol=1e-8,atol=1e-8,check_dtype=False)
    flag='match'
 except AssertionError as e:
    flag='inspect';print(p,str(e)[:180])
 n=a.select_dtypes('number')
 if len(n.columns):err=(n-b[n.columns]).abs().max().max()
 rows.append([str(p),len(a),len(a.columns),flag,err])
o=pd.DataFrame(rows,columns=['file','rows','columns','comparison','max_abs_numeric'])
o.to_csv('../replay_diff.csv',index=False)
print(o.comparison.value_counts(),o.max_abs_numeric.max())
