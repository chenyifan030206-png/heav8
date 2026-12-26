import pandas as pd,numpy as np,re,json,sys
from pathlib import Path
root=Path('../../jobs')
out=[]
for d in sorted(root.glob("LF[0-9][0-9]")):
    if not (d/'batch.log').exists():continue
    s=(d/'batch.log').read_text(encoding='utf8',errors='replace')
    for line in s.splitlines():
        if not re.match(r'^\s*\d+\s+[-+.\dEe]+\s+[-+.\dEe]+\s+',line):continue
        a=line.replace('out',' ').split()
        if len(a)<9 or "瞬态求解器" not in s:continue
        out.append(dict(job=d.name,step=int(a[0]),s=float(a[1]),dt=float(a[2]),Res=int(a[3]),Jac=int(a[4]),Sol=int(a[5]),order=int(a[6]),Tfail=int(a[7]),NLfail=int(a[8]),lin_err=float(a[9]) if len(a)>9 and a[9]!="-" else None,lin_res=float(a[10]) if len(a)>10 and a[10]!="-" else None))
df=pd.DataFrame(out)
df.to_csv('actual_steps.csv',index=False)
a=df[df.step>0].groupby('job').agg({'step':'max','s':'max','dt':['min','median','max'],'Tfail':'max','NLfail':'max','lin_err':'max'})
print(a)



