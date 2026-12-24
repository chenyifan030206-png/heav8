"""Read original QA csvs. A03 is optional. This does not run/approve COMSOL."""
from pathlib import Path
import sys,argparse,json,hashlib
import numpy as np
import pandas as pd
def require(b,k):
    if not b: raise ValueError(k)
def read(path):
    d=pd.read_csv(path)
    t=d.TIMES.to_numpy()
    require(np.isfinite(t).all() and abs(t[0])<1e-10 and abs(t[-1]-.06)<1e-9 and np.all(np.diff(t)>0),str(path))
    return d
def probe(d,c,i):
    k='entry'+str(i)
    x=c.TIMES.to_numpy()
    f=d.dropna(subset=[k])
    m=(x>=f.TIMES.iloc[0])&(x<=f.TIMES.iloc[-1]+1e-13)
    if i in [1,3]:
        s=0 if i==1 else .25
        l=max(s-.2,0)
        u=np.clip((x*5-l)/(s+.2-l),0,1)
        m&=u*u*(3-2*u)>.01
    t=x[m]
    e=np.interp(t,f.TIMES,f[k])-c[k].to_numpy()[m]
    require(len(t)>=2 and np.all(np.isfinite(e)),k)
    def mean(z):return np.trapezoid(z,t)/(t[-1]-t[0])
    return dict(probe=k,start_ms=t[0]*1000,points=len(t),mae_K=mean(abs(e)),mse=mean(e**2),rmse_K=mean(e**2)**.5,end_error_K=e[-1],max_abs_K=abs(e).max())
def analyze(base,qa,prefix,out):
    out.mkdir(parents=True,exist_ok=True)
    audits=[]; sums=[]; probes=[]
    ref=qa/(prefix+'_local')
    if not ref.exists():raise FileNotFoundError(str(ref)+' missing. No surrogate substituted.')
    for case in ['local','cold','zero']:
        src=qa/(prefix+'_'+case)
        if not src.is_dir():
            audits.append(dict(case=case,status='MISSING')); continue
        c=read(src/'history.csv')
        r=json.loads((src/'report.json').read_text())
        require(r['case']==case and r['job']==src.name and not r['reopened'] and len(c)==r['samples'],'receipt')
        require(np.isfinite(c.to_numpy()).all(),'QA NaN')
        for k in ['MaxdomSS','MaxdomA','MaxrawA']:
            require(abs(c[k].max()-r[k][0])<1e-5,k)
        other=src.with_name(src.name+'_read')
        if prefix=='R02_A02' and case=='cold':other=qa/'R02_A02r_cold_read'
        replay=False
        if other.is_dir():
            rr=json.loads((other/'report.json').read_text())
            replay=bool(rr['reopened'] and rr['case']==case and np.allclose(c,read(other/'history.csv'),atol=1e-5,rtol=1e-9))
        code=qa.parent/'jobs'/src.name/'Build.java'
        if prefix=='R02_A02':code=qa/(f'A02_{case}.java.txt')
        match=code.exists() and hashlib.sha256(code.read_bytes()).hexdigest()==r['source']
        f=read(base/('local_24' if case=='local' else case+'_8')/'history.csv')
        audits.append(dict(case=case,status=r['status'],flags='|'.join(r['flags']),source_hash_match=match,replay_agrees=replay,source=r['source'],history_sha256=hashlib.sha256((src/'history.csv').read_bytes()).hexdigest(),ref_min=min(c.MindomSS.min(),c.MinrawA.min()),ref_max=max(c.MaxdomSS.max(),c.MaxrawA.max()),fv_min=f.min_cell.min(),fv_max=f.max_cell.max(),max_imbalance_J=f.residual.abs().max()))
        if case!='local':continue
        require(np.max(abs(c.beam0+c.beam1-576))<.1,'power mismatch')
        sums.append(dict(run=prefix,h_mm=np.nan,V_mm3=c.active.iloc[-1],Q1_W=c.beam1.iloc[-1],steel_J=c.steel.iloc[-1],A_J=c.stored.iloc[-1],SS_ref_or_cell=c.MaxdomSS.max(),A_ref_or_cell=c.MaxdomA.max()))
        for p in sorted(base.glob('*_*/history.csv')):
            job=p.parent.name
            if job.split('_')[0] not in ['local','half','old','bulk']:continue
            f=read(p);s=f.iloc[-1]
            metrics=[probe(f,c,i) for i in range(6)]
            ss=[m for j,m in enumerate(metrics) if j not in [1,3]]
            probes.extend(dict(run=job,**m) for m in metrics)
            sums.append(dict(run=job,h_mm=2/int(job.split('_')[-1]),step_us=f.TIMES.diff().max()*1e6,V_mm3=s.active,Q1_W=s.beam1,steel_J=s.steel_change,A_J=s.stored,A_bias_pct=100*(s.stored/c.stored.iloc[-1]-1),SS_ref_or_cell=f.SS_cell.max(),A_ref_or_cell=f.A_cell.max(),SS_face=f.SS_face.max(),A_face=f.A_face.max(),ss_mae=np.mean([m['mae_K'] for m in ss]),ss_rmse=np.mean([m['mse'] for m in ss])**.5,ss_worst_end=max(abs(m['end_error_K']) for m in ss),max_balance_J=f.residual.abs().max()))
    for key,rows in [('summary',sums),('probes',probes),('audit',audits)]:
        pd.DataFrame(rows).to_csv(out/(prefix+'_'+key+'.csv'),index=False)
    print(pd.DataFrame(sums).round(3).to_string(index=False))
    print('Comparison only. Never releases COMSOL or experimental gates.')
if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k,v in [('base','results'),('qa','reference'),('prefix','R02_A02'),('out','analysis')]:a.add_argument('--'+k,default=v)
    b=a.parse_args()
    if b.prefix!='R02_A02': require(b.prefix.startswith('R02_A03') and b.prefix.replace('_','').isalnum(),'prefix')
    analyze(Path(b.base),Path(b.qa),b.prefix,Path(b.out))
