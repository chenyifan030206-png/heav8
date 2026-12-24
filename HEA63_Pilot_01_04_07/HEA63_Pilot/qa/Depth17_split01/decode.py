"""Read-only, specific to the verified R02_A02_local archive. No COMSOL startup."""
from pathlib import Path
import hashlib,json
ref=Path('../../jobs/R02_A02_local/result.mph')
sha=hashlib.sha256(ref.read_bytes()).hexdigest()
import csv
ledger=next(r for r in csv.DictReader(open('../R02_review/ledger.csv')) if r['job']=='R02_A02_local')
assert sha==ledger['mph']
import zipfile,numpy as np,struct,re
z=zipfile.ZipFile('../../jobs/R02_A02_local/result.mph')
def b(name):return z.read(name+'.mphbin')
n=19650;m=b('mesh1')
xyz=np.stack([np.frombuffer(m,'<f8',n,102+157204*i) for i in range(3)],1)
u=b('solutionblock1')
import pandas as pd
hist=pd.read_csv('../../qa/R02_A02_local/history.csv')
ext=pd.read_csv('../../qa/R02_A02_local/extrema.csv')
tet=np.stack([np.frombuffer(m,'<i4',101661,2236394+20+(4*101662)*i) for i in range(4)],1)
x=b('xmesh1')
def ints(p,n):return np.frombuffer(x,'<i4',n,p)
dom=np.frombuffer(m,'<i4',101661,2236394+20+101662*16+12)
ss=ints(4983356,72412); loc=np.stack([ints(5273689+289656*i,72412) for i in range(4)],1)
aa=ints(6566139,29249)
at=np.stack([ints(6684020+117004*i,29249) for i in range(4)],1)
conn=np.empty_like(tet)
conn[ss]=ints(6432317,16716)[loc]
conn[aa]=ints(7152040,8591)[at]

assert len(set(np.r_[ss,aa]))==len(tet) and (dom[ss]<=4).all() and (dom[aa]>4).all()
order=np.full(n,-1);order[tet]=conn[:,[0,3,2,1]]
assert np.array_equal(np.sort(order),np.arange(n)) and np.array_equal(order[tet],conn[:,[0,3,2,1]])
assert np.array_equal(np.frombuffer(b('solutionstatic1'),'<i4',n,253),np.arange(n))
series=[]
for k in range(1,8):
 ar=b('solutionblock'+str(k))
 for i in range(54 if k<7 else 30):
    off=(404 if k<7 else 356)+i*157205
    assert struct.unpack_from('<i',ar,off-4)[0]==n
    series.append(np.frombuffer(ar,'<f8',n,off)[order])
T=np.array(series)
t=hist.TIMES.to_numpy()
assert T.shape==(len(t),19650) and np.isfinite(T).all()
assert np.array_equal(pd.read_csv('../R02_A02_local_read/history.csv').values,hist.values)
def sample(points):
 v=xyz[tet];lo=v.min(1);hi=v.max(1);out=[]
 for x0 in points:
    ids=np.flatnonzero(((x0>=lo-1e-9)&(x0<=hi+1e-9)).all(1))
    q=v[ids]
    w=np.einsum('nij,nj->ni',np.linalg.inv((q[:,1:]-q[:,0:1]).transpose(0,2,1)),x0-q[:,0])
    w=np.column_stack([1-w.sum(1),w]);i=w.min(1).argmax()
    assert w[i].min()>-1e-8
    out.append(T[:,tet[ids[i]]]@w[i])
 return np.stack(out,1)
pts=[[-11.180876619194661,-7.264281211259299,-.24690389409317735],[-12,-7.6043934548098004,.5002037391334975],[-12,-7,-.25],[-11.75,-7,1.9],[-11.5,-7,-.25],[-11.5,-7,-.5]]
ssnodes=np.unique(tet[ss]);anodes=np.unique(tet[aa])
diff={}
for ids,name in [(ssnodes,'domSS'),(anodes,'rawA')]:
 for fun,k in [(np.max,'Max'),(np.min,'Min')]:
    diff[k+name]=float(np.max(abs(fun(T[:,ids],axis=1)-hist[k+name])))
diff['entry']=float(np.abs(sample(pts)-hist[['entry'+str(i) for i in range(6)]].values).max())
pr=pd.read_csv('../R02_A02_local/probe_history.csv').dropna(subset=['T_K'])
pp=pr.drop_duplicates('probe')[['x_mm','y_mm','z_mm']].values
diff['probes']=float(np.abs(sample(pp)-pr.T_K.values.reshape(len(t),-1)).max())
print(diff)
assert max(diff.values())<1e-6
peaks=T[:,ssnodes].max(1)
peakpos=xyz[ssnodes[T[:,ssnodes].argmax(1)]]
target=ext[ext.tag=='MaxdomSS'][['x_mm','y_mm','z_mm']].values
assert np.abs(target[1:]-peakpos[1:]).max()<1e-6
print('validated',T.shape,peakpos[-1])
if __name__=='__main__':
 Path('media').mkdir(exist_ok=True)
 Path('media/checks.json').write_text(json.dumps(dict(mph=sha,steps=len(t),nodes=n,tets=len(tet),max_abs_error_K=diff,peak_position_mm_error=float(abs(target[1:]-peakpos[1:]).max())),indent=2))
 np.savez('thermal.npz',t=t,T=T,xyz=xyz,tet=tet[ss],peaks=peaks,peakpos=peakpos)

