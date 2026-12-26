from pathlib import Path
import base64,sys,json,hashlib
import numpy as np,pandas as pd
from scipy.integrate import cumulative_trapezoid
job=sys.argv[1];root=Path('../../jobs')
r=root/job
a={}
for ln in (r/'console.log').read_text(errors='ignore').splitlines():
    if not ln.startswith('DATA '):continue
    _,name,s=ln.split(' ',2);a[name]=np.array(json.loads(s))
if 'base_0' not in a:raise ValueError(a.keys())
df=pd.DataFrame(a)
df.columns='s Tmax_K Umax_ms fl_max h_mm Tmin_K E_J liq_m3 mat_m3 V2_m3 absorbed_W feed_W surface_loss_W bottom_loss_W'.split()
df['feed_mm3']=1e9*(df.V2_m3-df.V2_m3[0])
df['liq_mm3']=1e9*df.liq_m3
integrate=lambda x:cumulative_trapezoid(x,df.s,initial=0)
df['Qin_J']=integrate(df.absorbed_W);df['Qout_J']=integrate(df.surface_loss_W+df.bottom_loss_W)
df['Qfeed_J']=integrate(df.feed_W)
df['balance_J']=df.E_J-df.E_J[0]-df.Qin_J+df.Qout_J
df['balance_pct']=100*df.balance_J/df.Qin_J.replace(0,np.nan)
df.to_csv(job+'.csv',index=False)
print(df.iloc[-1]);print('Peaks',df.Tmax_K.max(),df.Umax_ms.max(),df.Tmin_K.min())
if len(sys.argv)<3:sys.exit()
read=sys.argv[2];er=[];idx=0
with open(root/read/'console.log') as fp:
 for ln in fp:
    if ln.startswith('TIMES '):assert np.allclose(df.s,json.loads(ln[6:]))
    if ln.startswith('TIMECHECK '):assert np.allclose(df.Tmax_K,json.loads(ln[10:]),atol=1.e-7,rtol=0)
    if ln.startswith('SHAPE '):
        dims=list(map(int,ln.split()[1:]));print(dims);U=np.full(dims[:3],np.nan)
    if ln.startswith('ELEMENT '):er.append(json.loads(ln[8:]))
    if ln.startswith('VALUES '):
        _,k,i,d=ln.split();U[int(k),int(i)]=np.frombuffer(base64.b64decode(d),'>f8')
assert np.isfinite(U).all() and len(er)==4
els=np.array(er).T
print('mesh',els.shape,els.min(),els.max())
print('max discrepancy',np.abs(U[3].max(1)-df.Tmax_K).max(),np.abs(np.linalg.norm(U[4:7],axis=0).max(1)-df.Umax_ms).max())
print('range',[(round(v.min(),7),round(v.max(),7))for v in U])
assert np.abs(U[3].max(1)-df.Tmax_K).max()<1e-5
np.savez_compressed(job+'.npz',t=df.s.values,U=U,tet=els)

