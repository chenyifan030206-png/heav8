from pathlib import Path
import hashlib,json,csv,re,pandas as pd,sys
root=Path('../../jobs')
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ''
out=[]
for d in sorted(root.glob('LF*')):
    j=d.name
    if not (d/'state.json').is_file():continue
    state=json.loads((d/'state.json').read_text())
    a=dict(job=j,bridge=state['state'],java=digest(d/'Build.java'),model=digest(d/'result.mph'),batch=digest(d/'batch.log'),console=digest(d/'console.log'))
    assert a['java']==state['sha256']
    s=(d/'batch.log').read_text(errors='replace') if (d/'batch.log').is_file() else ''
    for k,p in dict(elements=r'^单元数：([0-9]+)',dof=r'求解的自由度数：([0-9]+)',solver_s=r'求解时间：([0-9.]+) s',physical_GB=r'物理内存: ([0-9.]+) GB',total_s=r'总时间: ([0-9.]+) s').items():
        q=re.findall(p,s,re.M)
        if q:a[k]=q[-1]
    vals=[line.split() for line in s.splitlines() if re.match(r'^\s*\d+\s+[-+.\dEe]+\s+[-+.\dEe]+\s+',line)]
    a['disk_bytes']=sum(f.stat().st_size for f in d.glob('*') if f.is_file())
    if not a['model']:a['partial_mph_sha256']=digest(next(d.glob('Build_*.mph'),d/'none'))
    if vals and "瞬态求解器" in s:
        last=[k for k in vals[-1] if k!='out']
        a.update(last_step=vals[-1][0],last_time=vals[-1][1],Tfail=last[7],NLfail=last[8])
    if Path(j+'.csv').is_file():
        df=pd.read_csv(j+'.csv')
        a.update(Tmin=df.Tmin_K.min(),Tpeak=df.Tmax_K.max(),Upeak=df.Umax_ms.max(),energy_end_pct=df.balance_pct.iloc[-1],energy_abs_max_pct=df.balance_pct.abs().max())
    out.append(a)
pd.DataFrame(out).to_csv('ledger.csv',index=False)


