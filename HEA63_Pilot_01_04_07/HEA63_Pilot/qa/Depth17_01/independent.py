"""Separate cross-check of full histories and paired differences. Run from work after refine.py check."""
from pathlib import Path
import pandas as pd,numpy as np,hashlib
Q=pd.read_csv('refined_qa.csv')
D=pd.read_csv('refined_depth.csv')
A=pd.read_csv('refined_gaps.csv')
coarse=pd.read_csv('results/build.csv')
S=pd.read_csv('results/scenarios.csv').set_index('s')
assert len(Q)==64 and len(D)==384 and len(A)==102
def integrals(t,T,k):
    # split each crossing into two intervals; sum only the positive part
    idx=np.where((T[:-1]>k)!=(T[1:]>k))[0]
    r=t[idx]+(t[idx+1]-t[idx])*(k-T[idx])/(T[idx+1]-T[idx])
    x=np.insert(t,idx+1,r);y=np.insert(T,idx+1,k)
    b=(y[:-1]+y[1:])/2>k
    return np.diff(x)[b].sum(),np.trapezoid(np.maximum(0,y-k),x)
out=[];feat=[];err=[]
for q in Q.itertuples():
 s,p,a,b=q.s,q.p,q.a,q.b
 P,v,build=(1620,4.5,'V07' if a==10 else 'V08') if p==1 else (1800,6,'V09' if a==10 else 'V10')
 f=Path('verifyFine')/f'{s}_{p}_{a}'/f'{b}.bin'
 x=np.fromfile(f,'<f8').reshape(-1,7)
 dt=np.diff(np.r_[0.,x[:,0]])
 target=576/v+a+b+60
 assert (dt>0).all() and dt.max()<=.0038+1e-10 and len(x)==q.n
 assert abs(x[-1,0]-target)<1e-7 and abs(q.Ein-P*S.loc[s,'eta']*576/v)<1e-5
 t0=192/v
 ends=np.array([t0,t0+a,2*t0+a,2*t0+a+b,target-60,target])
 assert all(abs(x[:,0]-t).min()<1e-7 for t in ends)
 live=x[:,1:][x[:,1:]>0]
 assert np.isfinite(x).all() and live.min()>=293.14 and live.max()<=2900
 out.append(dict(s=s,id=build,p=p,a=a,b=b,**S.loc[s].to_dict(),steps=len(x),end_s=x[-1,0],max_dt_s=max(dt),p50_dt_s=np.median(dt),p95_dt_s=np.quantile(dt,.95),max_K_sampled=max(live),min_K_sampled=min(live),min_K_domain=q.low,Ein_J=q.Ein,target_J=P*S.loc[s,'eta']*576/v,volume_mm3=q.V,residual_J=q.res,bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),file=str(f)))
 h=D[(D.s==s)&(D.p==p)&(D.a==a)&(D.b==b)].sort_values('z')
 m=[]
 for i,row in enumerate(h.itertuples(),1):
    assert row.z==i-.5
    k=np.flatnonzero(x[:,i]>0)[0];t=x[k:,0];T=x[k:,i];assert (T>0).all()
    I=integrals(t,T,973.15)[1]
    band=integrals(t,T,773.15)[0]-integrals(t,T,1173.15)[0]
    err.append([abs(I-row.I973),abs(band-row.band)])
    m.append([I,band])
 m=np.array(m)
 u=m[-2:].mean(0)-m[:2].mean(0)
 feat.append(dict(s=s,p=p,a=a,b=b,id=build,I973_d=u[0],I973_m=m[:,0].mean(),band_d=u[1]))
raw=pd.DataFrame(out)
raw.to_csv('../raw_audit.csv',index=False)
print('integration maximum differences',np.max(err,axis=0));assert np.max(err)<1e-7
print(raw.groupby('id').agg({'steps':'max','end_s':'max','max_dt_s':'max','max_K_sampled':'max','min_K_domain':'min','Ein_J':['min','max']}))
print('total',raw.steps.sum(),raw.bytes.sum(),raw.residual_J.abs().max(),(raw.Ein_J-raw.target_J).abs().max(),(raw.volume_mm3-2304).abs().max())
B=pd.DataFrame(feat).merge(coarse,on=['s','p','a','b'],suffixes=('_fine','_base'),validate='one_to_one')
cols=['I973_d','I973_m','band_d']
for z in cols:B[z+'_shift']=B[z+'_fine']-B[z+'_base']
B[['s','p','a','b','id']+[k+'_'+v for k in cols for v in ['fine','base','shift']]].to_csv('../individual.csv',index=False)
for row in A[A.s>0].itertuples():
 bb=B[(B.s==row.s)&(B.p==row.p)].sort_values('a')
 for size in ['fine','base']:
    assert abs(np.diff(bb[row.feature+'_'+size])[0]-getattr(row,size+'_gap'))<1e-7
summary=[]
for (p,k),g in A[A.s>0].groupby(['p','feature']):
 r=g.loc[g.relative_error.idxmax()];u=g.loc[g.fine_gap.idxmin()]
 summary.append(dict(p=p,metric=k,minimum=u.fine_gap,min_s=u.s,maximum=g.fine_gap.max(),worst_s=r.s,worst_base=r.base_gap,worst_fine=r.fine_gap,worst_pct=r.relative_error*100,alerts=int(g.sign_alert.sum()),over15=int((g.relative_error>.15).sum())))
z=pd.DataFrame(summary);print(z.to_string(index=False));z.to_csv('../sensitivity.csv',index=False)
print('reversals',A[A.sign_alert>0].to_string(index=False))
print('threshold',A[(A.feature=='I973_d')&((A.fine_gap<=0)|(A.relative_error>.15))].to_string(index=False))
