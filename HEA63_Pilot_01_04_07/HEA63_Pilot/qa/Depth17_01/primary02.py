from pathlib import Path as P
import pandas as pd, numpy as np, itertools as it
r=P('results')
def read(n):return pd.read_csv(r/(n+'.csv'))
for name,folder,prop in [('A_k.txt','A/nominal','A_k'),('A_hRel.txt','A/nominal','A_hRel'),('SS316L_prior_k.txt','SS316L','SS316L_prior_k'),('SS316L_prior_hRel.txt','SS316L','SS316L_prior_hRel')]+[(x+'_'+y,'A/cases/'+a+'_'+y,p) for x,a,p in [('k','ks','A_k'),('H','cscale','A_hRel')] for y in ['low','high']]:
 t=np.loadtxt('inputs/'+name)
 np.testing.assert_array_equal(t,np.loadtxt(P('../../../materials')/folder/(prop+'.txt')))
 assert np.all(np.diff(t[:,0])>0)
 print(name,len(t),'exact')
x=pd.read_csv('inputs/tracks.csv')
pd.testing.assert_frame_equal(x,pd.read_csv('../../../inputs/tracks.csv'))
y=x[x.build==1];assert list(y.groupby('layer').size())==[8,12,8] and np.hypot(y.x1-y.x0,y.y1-y.y0).sum()==576
z=read('scenarios')
assert set(map(tuple,z.iloc[1:,1:].to_numpy()))==set(it.product([250,1000],[.288,.352],['high','low'],['high','low']))
u=pd.read_csv('prev/uq.csv')
pd.testing.assert_frame_equal(z,u[z.columns].drop_duplicates().sort_values('s').reset_index(drop=True))
for q,n in [('qa',561),('local_qa',32),('fine_qa',4)]:
 a=read(q);b=read(q.replace('qa','depth'))
 assert len(a)==n and len(b)==6*n and a.low.min()>=293.14 and a.res.abs().max()<1e-5 and np.all(abs(a.V-2304)<1e-6)
 print(q,len(a),len(b),a.res.abs().max(),a.low.min(),b.final.max(),a[['dR','dU']].abs().max().tolist() if q=='qa' else 'no old reference')
p=pd.read_csv('plan.csv');s=pd.read_csv('runsheet.csv');h=pd.read_csv('indents.csv')
assert list(p.id)==[f'{j}{i:02}' for j in 'DV' for i in range(1,11)] and p.iloc[:,5:].isna().all().all()
assert list(s.id)=='D09 D01 D02 D10 D05 D06 D07 D08 D04 D03 V02 V01 V10 V09 V05 V06 V07 V08 V04 V03'.split()
assert list(s.seq)==list(range(1,21)) and s.iloc[:,12:].isna().all().all()
pd.testing.assert_frame_equal(p.iloc[:,:5],s.sort_values('id').iloc[:,:5].reset_index(drop=True))
assert len(h)==360 and h.iloc[:,4:].isna().all().all() and set(zip(h.id,h.column,h.level))==set(it.product(p.id,[-1,0,1],range(1,7)))
np.testing.assert_allclose(h.rel_height,(2*h.level-1)/12)
assert abs(s.beam_s.sum()-2265.6)<1e-6
assert set(s[s.SEM_EDS_tensile].id)==set(p.id[:6])|set(p.id[-4:])
assert not set(zip(p.a[:10],p.b[:10]))&set(zip(p.a[10:],p.b[10:]))
print('forms OK',len(p),len(s),len(h),s.beam_s.sum())
for j in ['V07','V09']:
 v=read('plan_margins').query("design=='new' and first==@j").iloc[0]
 print(j,v.matched_min,v.free_flips)
 assert round(v.matched_min,2)==dict(V07=327.21,V09=397.20)[j] and v.free_flips==dict(V07=78,V09=64)[j]
for j,goal in zip(['exp','E+Delta','pair_own_Exp','pair_own_Delta'],[1.083,1.251,.445,.453]):
 v=read('scores').query("test=='new' and target=='band_d' and world=='same' and model==@j").iloc[0]
 print(j,v.MAE);assert round(v.MAE,3)==goal
print('all checks passed')
