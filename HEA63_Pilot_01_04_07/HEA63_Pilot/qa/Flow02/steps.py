import pandas as pd,numpy as np,re,json,sys
from pathlib import Path
root=Path('../../jobs')
out=[]
for d in sorted(root.glob("FS[0-9][0-9]")):
    if not (d/'batch.log').exists():continue
    s=(d/'batch.log').read_text(encoding='utf8',errors='replace')
    for line in s.splitlines():
        if not re.match(r'^\s*\d+\s+[-+.\dEe]+\s+[-+.\dEe]+\s+',line):continue
        a=line.replace('out',' ').split()
        if len(a)<9:continue
        out.append(dict(job=d.name,step=int(a[0]),s=float(a[1]),dt=float(a[2]),Res=int(a[3]),Jac=int(a[4]),Sol=int(a[5]),order=int(a[6]),Tfail=int(a[7]),NLfail=int(a[8]),lin_err=float(a[9]) if len(a)>9 else None,lin_res=float(a[10]) if len(a)>10 else None))
df=pd.DataFrame(out)
df.to_csv('actual_steps.csv',index=False)
a=df[df.step>0].groupby('job').agg({'step':'max','s':'max','dt':['min','median','max'],'Tfail':'max','NLfail':'max','lin_err':'max'})
print(a)
for job,ref in [('FS10','FS11'),('FS13','FS09')]:
    j=job+'read'
    if not Path(j+'.npz').exists():continue
    X=np.load(j+'.npz');Y=np.load(ref+'.npz')
    A=pd.read_csv(j+'.csv');B=pd.read_csv(ref+'.csv')
    n=len(A);assert np.array_equal(X['tet'],Y['tet'])
    assert np.allclose(X['U'][10:13,0],Y['U'][10:13,0],atol=1e-10,rtol=0)
    assert np.allclose(X['t'],Y['t'][:n],atol=1e-9,rtol=0)
    diff=A-B.iloc[:n]
    p=pd.DataFrame({'s':A.s,'dT_K':diff.Tmax_K,'dU_mm_s':1000*diff.Umax_ms,'dh_mm':diff.h_mm,'dE_J':diff.E_J})
    p.to_csv(j+'_vs_'+ref+'.csv',index=False)
    print(j,ref,n,A.s.max(),p.abs().max().round(8).to_dict())

