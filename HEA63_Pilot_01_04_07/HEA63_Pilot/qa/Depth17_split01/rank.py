"""Audit design ranks from existing tables only. No labels, freeze, or design-file writes."""
from pathlib import Path
import pandas as pd,numpy as np,ast
base=Path('../Depth17_01/work')
F=pd.read_csv(base/'results/build.csv')
O=pd.read_csv(base/'results/selection.csv').set_index('id')
P=pd.read_csv(base/'plan.csv')
D=P.iloc[:10]
assert D.filter(like='HV').isna().all().all()
Z=np.c_[np.ones(10),D.v==4.5,D.v==6,D.a,D.b,np.exp(-D.a/30),np.exp(-D.b/30)]
assert np.linalg.matrix_rank(Z)==7
def summarize(x):
 Y=x.assign(layer=(x.z//2).astype(int)).groupby(['p','s','a','b','layer']).I973.mean().unstack()
 return (Y[2]-Y[0]).rename('I973_d').reset_index()
fine=summarize(pd.concat([pd.read_csv(base/'refined_depth.csv'),pd.read_csv(base/'results/fine_depth.csv')]))
B=pd.read_csv('analysis/build.csv')
data=F.set_index(['p','s','a','b']).I973_d
rows=[]
for name,repl in [('original',None),('previous_fine_V07_10',fine)]+[(k,t) for k,t in B.groupby('cfg')]:
 u=data.copy()
 if repl is not None:
    delta=repl.set_index(['p','s','a','b']).I973_d
    assert not len(delta.index.difference(u.index))
    u.update(delta)
 R=O.copy()
 for i,r in O.iterrows():
    # D designs, central anchors, V01 & V03-06 stay untouched. Update only changed V slots.
    ab=ast.literal_eval(r['last'])
    keys=[(p,ast.literal_eval(r['dev'])) for p in range(3)]+[(0,ast.literal_eval(r['v01']))]+[(p,ast.literal_eval(r['first'])) for p in (1,2)]+[(p,ab) for p in (1,2)]
    flips=0;minimum=1e9
    for p,(a,b) in keys:
        U=u.loc[p].unstack(['a','b'])
        w=U[(b,a)].values[:,None]-U[(a,b)].values[None,:]
        flips+=int((w<=0).sum());minimum=min(minimum,w.diagonal().min())
    R.loc[i,'flips']=flips;R.loc[i,'shared_min']=minimum
 R=R.reset_index().sort_values(['exp_rank','shared_min','flips','dev_min','info_min','id'],ascending=[False,False,True,False,False,True])
 if repl is None:
    assert np.array_equal(R.id.values,O.index.values)
    assert np.array_equal(R.flips.values,O.flips.values)
    assert np.allclose(R.shared_min.values,O.shared_min.values)
 R['stress_test']=name;R['rank']=np.arange(1,len(R)+1)
 rows.append(R)
 print(name,R.iloc[0][['id','shared_min','flips','dev','low','high']].tolist())
pd.concat(rows).to_csv('analysis/rank_stress.csv',index=False)

