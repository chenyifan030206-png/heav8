from pathlib import Path
import numpy as np,pandas as pd,hashlib,sys,json
d=Path('..')
def csv(f):return pd.read_csv(f,dtype={'schedule':str,'id':str})
data=csv(d/'audit/runs.csv'); assert len(data)==34
rows=[]
def check(p,r,branch):
    s=csv(p/'segments.csv')
    if branch:s=pd.concat([csv(p.parent/'shared/segments.csv'),s],ignore_index=True)
    keys=['laser'+str(i) for i in range(1,29)]
    keys.insert(8,'wait2');keys.insert(21,'wait3');keys.append('cool')
    assert list(s.segment)==keys
    dt=np.diff(np.r_[0,s.t_s]); steps=np.diff(np.r_[0,s.steps]); assert min(steps)>0
    target=np.array([r.t12 if k=='wait2' else r.t23 if k=='wait3' else 60 if k=='cool' else (16 if 9<=int(k[5:])<=20 else 24)/r.v for k in keys])
    on=np.array([k.startswith('laser') for k in keys])
    dif=[max(abs(dt-target)),max(abs(s.Ein_J-.32*r.P*np.cumsum(target*on))),max(abs(s.active_mm3-4*r.v*np.cumsum(target*on))),max(abs(s.Ein_J-s.U_J-s.loss_J))]
    assert all(x<y for x,y in zip(dif,[1e-6,1e-4,1e-6,1e-4])) and s.min_K.min()>=293.14 and max(s.SSpeak_K.max(),s.Apeak_K.max())<=2900
    rows.append([str(p),*dif,s.steps.iloc[-1],sum(f.stat().st_size for f in p.iterdir() if f.is_file())])
for r in data.itertuples():
 p=Path('results')/r.key;branch=(p/'shared').exists()
 check(p/r.schedule if branch else p,r,branch)
for x in csv(d/'features/screen.csv').itertuples():
 r=data[(data.key=='n2')&(data.schedule==x.id)].iloc[0];check(d/'features'/x.source,r,False)
 np.testing.assert_allclose([x.rise2_K,x.rise3_K,x.U2_J,x.U3_J],[r.rise2_proxy_K,r.rise3_proxy_K,r.U2_J,r.U3_J],rtol=0,atol=1e-7)
z=pd.DataFrame(rows,columns='path dt_err_s energy_err_J volume_err_mm3 balance_J steps file_bytes'.split())
z.to_csv(d/'segment_validation.csv',index=False);print(z.iloc[:34,1:5].max())
for q in ['audit','actual_check']:
 for tag in ['summary','probes']:
    a=csv(d/q/f'R02_A02_{tag}.csv'); b=csv(f'analysis/R02_A02_{tag}.csv')
    pd.testing.assert_frame_equal(a.reset_index(drop=True),b[b.run.isin(a.run)].reset_index(drop=True),check_dtype=False,atol=1e-7,rtol=1e-8)
print('probe and summary match')
h=Path('../../HX_01')
a=csv(h/'fv_runs/summary.csv'); b=csv('../../../HX_fast/evidence/summary.csv')
assert len(a)==26
pd.testing.assert_frame_equal(a.drop(columns='wall_s_this_part'),b.drop(columns='wall_s_this_part'),atol=1e-7,rtol=1e-8)
print('HX replication OK')
