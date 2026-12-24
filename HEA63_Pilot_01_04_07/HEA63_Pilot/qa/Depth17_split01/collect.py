from extract import features
import numpy as np,pandas as pd,sys
from pathlib import Path
import time
def collect(root,base=True,partial=False,only='*_*_*'):
 d=Path(root);f=pd.read_csv('prev/uq.csv')
 ref=f.set_index(['s','p','a','b'])
 meta=f.drop_duplicates(['s','p']).set_index(['s','p'])
 qa=[];rows=[]
 for path in sorted(d.glob(only+'/summary.csv')):
  s,p,a=map(int,path.parent.name.split('_'));w=meta.loc[s,p]
  if not path.stat().st_size:continue
  for av,b,t1,t2,t3,end,ein,V,res,low,n,r3,u3 in np.atleast_2d(np.loadtxt(path,delimiter=',')):
   b=int(b);n=int(n);src=path.parent/(str(b)+'.bin')
   if partial and (not src.exists() or src.stat().st_size!=56*n):continue
   assert a==av and abs(end-576/w.v-a-b)<1e-6 and abs(ein-576*w.P*w.eta/w.v)<1e-5 and abs(V-2304)<1e-6 and abs(res)<1e-5 and low>=293.14
   if base:
    r=ref.loc[(s,p,a,b)]
    assert abs(r.R3-r3)<1e-3 and abs(r.U3-u3)<1e-2,(path,b,r.R3,r3,r.U3,u3)
   x=np.fromfile(src,dtype='<f8').reshape(-1,7);t=x[:,0]
   assert len(x)==n and np.isfinite(x).all() and abs(t[-1]-end-60)<1e-7 and np.all(np.diff(t)>0)
   key=dict(s=s,p=p,a=a,b=b)
   qa.append(dict(**key,end=end,Ein=ein,V=V,res=res,low=low,n=n,R3=r3,U3=u3,dR=r3-r.R3 if base else None,dU=u3-r.U3 if base else None))
   for i in range(6):
    F=features(t,x[:,i+1],end)
    # Only the laser-on history is used for forecasting later cooling.
    L=t<end+1e-7
    F['preI']=features(t[L],x[L,i+1],end)['I973']
    rows.append(dict(**key,z=i+.5,**F))
 Q=pd.DataFrame(qa).sort_values(['s','p','a','b'])
 T=pd.DataFrame(rows).sort_values(['s','p','a','b','z'])
 assert not Q.duplicated(['s','p','a','b']).any()
 if not partial and base and only=='*_*_*':assert len(Q)==459
 return T,Q
def summarize(t):
 k=['s','p','a','b']
 t=t.copy();t['preQ']=t.Q-t.postQ
 vals=['I973','band','preQ','postQ','n973','I773','I1173','preI','t973','Q']
 g=t.assign(layer=(t.z//2).astype(int)).groupby(k+['layer'])[vals].mean()
 z=g.groupby(level=[0,1,2,3]).mean().add_suffix('_m')
 u=g.xs(2,level='layer')-g.xs(0,level='layer')
 out=z.join(u.add_suffix('_d'))
 out['ratio']=out.I973_d/(g.xs(2,level='layer').I973+g.xs(0,level='layer').I973)
 return out.reset_index()
if __name__=='__main__':
 src,folder=sys.argv[1:3];o=Path(folder);o.mkdir(exist_ok=True)
 partial='partial' in sys.argv; base='extra' not in sys.argv
 T,Q=collect(src,base,partial);F=summarize(T)
 T.to_csv(o/'depth.csv',index=False);Q.to_csv(o/'qa.csv',index=False);F.to_csv(o/'build.csv',index=False)
 print('cases',len(Q),'maxAbsRes',Q.res.abs().max(),'maxFinal',T.final.max(),'max_dR',Q.dR.abs().max(),'max_dU',Q.dU.abs().max())
 if base:
  ref=pd.read_csv('prev/depth.csv').query('s==0').sort_values(['s','p','a','b','z'])
  active=T.query('s==0')
  if len(active)==162:
   e=np.max(np.abs(ref.I973.values-active.I973.values));print('nominal max abs error I700',e);assert e<.01
