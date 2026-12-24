import pandas as pd,numpy as np,itertools as it
from pathlib import Path
def load(k):return pd.read_csv('results/'+k+'.csv')
q=load('depth').query('s==0 and a!=60 and b!=60')
v=pd.read_csv('prev/depth.csv').query('s==0')
both=q.merge(v,on=['s','p','a','b','z'],validate='one_to_one')
assert len(both)==162
print('old I973 max diff',(both.I973_x-both.I973_y).abs().max())
print('variance',load('variance').query("feature=='I973_d' and scenario!='median'").wait.agg(['min','max']))
print(load('factorial').iloc[:,[5,7,9,11,12]].mean())
print(load('antisym').query("feature=='I973_d'").groupby('grid')[['schedule_share','R2_holdp','R2_holdwait_exp']].median())
print(load('encoding').query("feature=='I973_d' and scenario!='median'").groupby('method').R2.agg(['min','median','max']))
m=load('plan_margins').query("design=='new'")
b=load('build')
print('plan cross check')
for x in m.itertuples():
 u=b.query("p==@x.p and a==@x.a and b==@x.b").sort_values('s')
 v=b.query("p==@x.p and b==@x.a and a==@x.b").sort_values('s')
 G=np.subtract.outer(v.I973_d.values,u.I973_d.values);band=v.band_d.values-u.band_d.values
 assert G.shape==(17,17) and int((G<=0).sum())==x.free_flips and np.isclose(G.diagonal().min(),x.matched_min)
 lock=(v.eta.values[:,None]==u.eta.values)&(v.h.values[:,None]==u.h.values)
 print(x.first,G.diagonal().min(),sum(G.flatten()<=0),sum(G[lock]<=0),band.min(),band.max())
 assert G.diagonal().min()>0 and band.max()<0
p=load('scores')
print(p.query("test=='new' and model in ['exp','E+Delta','E+mean','pair_own_Exp','pair_own_Delta','pair_pool_Exp','zero']").pivot_table(index='model',columns=['target','world'],values='MAE').to_string())
a=load('corners').query("target=='band_d' and model in ['exp','E+Delta']").pivot(index='test',columns=['model','s'],values='MAE')
print('wins',(a['exp']>a['E+Delta']).sum(axis=1))
print(load('penalty').query("plan=='plan.csv' and base=='exp' and target=='band_d' and world=='same'").to_string(index=False))
print('local matrices')
for f in Path('results').glob('local_p*.csv'):
 x=pd.read_csv(f,index_col=0).to_numpy();assert x.shape==(5,5)
 print(f.name,x.min(),x.max(),(x<=0).sum())
