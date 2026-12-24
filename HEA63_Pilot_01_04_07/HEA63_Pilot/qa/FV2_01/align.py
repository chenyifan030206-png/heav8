from pathlib import Path
import pandas as pd,numpy as np
p=Path('..')
c=pd.read_csv(p/'actual_A02/R02_A02_local/history.csv');f=pd.read_csv(p/'smoke/local_24/history.csv')
x=c.TIMES.to_numpy()
o=pd.DataFrame(dict(t_s=x))
for i in range(6):
 k='entry'+str(i);z=f.dropna(subset=[k])
 m=(x>=z.TIMES.iloc[0])&(x<=z.TIMES.iloc[-1]+1e-13)
 if i in (1,3):
    s=0 if i==1 else .25;l=max(s-.2,0);u=np.clip((x*5-l)/(s+.2-l),0,1);m&=u*u*(3-2*u)>.01
 o[k+'_COMSOL_K']=c[k]
 t=np.interp(x,z.TIMES,z[k]);t[~m]=np.nan
 o[k+'_FV2_K']=t;o[k+'_error_K']=t-c[k]
for k,j in [('beam1','beam1'),('active','active'),('steel','steel_change'),('stored','stored')]:
 o[k+'_COMSOL']=c[k];o[k+'_FV2']=np.interp(x,f.TIMES,f[j])
 print(k,abs(o[k+'_FV2']-c[k]).max())
o.to_csv(p/'actual_check/aligned.csv',index=False)
print('beam',min(c.beam0+c.beam1),max(c.beam0+c.beam1),np.trapezoid(c.beam0+c.beam1,x))
print('FV W',min(np.diff(f.Ein)/np.diff(f.TIMES)),max(np.diff(f.Ein)/np.diff(f.TIMES)))
