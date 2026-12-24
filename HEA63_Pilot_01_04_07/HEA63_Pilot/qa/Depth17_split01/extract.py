import numpy as np,pandas as pd,sys
from pathlib import Path
def count(T,high,gap):
 # Hysteretic hot episodes. Any initial hot episode is deposition, not a reheat.
 states=np.where(T>=high,1,np.where(T<=high-gap,-1,0))
 states=states[states!=0]
 return max(0,int(np.sum(np.diff(states)>0)) + int(len(states)>0 and states[0]>0)-1)
def features(t,T,end):
 v=T>0;t=t[v];T=T[v]
 assert len(t)>0 and np.all(v[np.argmax(v):])
 def integ(y):return np.trapezoid(y.astype(float),t)
 def over(th):
  x=T-th;dt=np.diff(t)
  left=x[:-1];right=x[1:];chg=(left>0)!=(right>0)
  frac=(left>0).astype(float);frac[chg]=np.maximum(left[chg],right[chg])/np.abs(right[chg]-left[chg])
  return sum_np(dt*frac),sum_np(.5*dt*frac*(np.maximum(left,0)+np.maximum(right,0)))
 def sum_np(a):return float(a.sum())
 F=dict(birth=t[0],peak=T.max(),final=T[-1],Q=integ(T-293.15))
 for h in [773.15,973.15,1173.15,1373.15]:
  k=str(round(h));F['t'+k],F['I'+k]=over(h);F['n'+k]=count(T,h,50)
 F['band']=F['t773']-F['t1173']
 F['n973g100']=count(T,973.15,100)
 mask=t>=end-1e-7
 F['postQ']=np.trapezoid(T[mask]-293.15,t[mask])
 return F
