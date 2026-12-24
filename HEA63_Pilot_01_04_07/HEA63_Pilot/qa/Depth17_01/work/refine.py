"""Prospective grid audit: complete all corner cases for selected 4 validation paths; 64 additional trajectories."""
from collect import *
import csv,itertools
o=Path('results');target='verifyFine'
jobs=[(s,p,a,b) for s,p,(a,b) in itertools.product(range(1,17),[1,2],[(10,60),(60,10)])]
if sys.argv[1]=='prepare':
 with open('verifyFine.csv','x',newline='') as f:csv.writer(f).writerows(jobs)
elif sys.argv[1]=='check':
 T,Q=collect(target,False)
 assert set(map(tuple,Q[['s','p','a','b']].values))==set(jobs)
 T.to_csv('refined_depth.csv',index=False,mode='x');Q.to_csv('refined_qa.csv',index=False,mode='x')
 F=summarize(pd.concat([T,pd.read_csv(o/'fine_depth.csv')]))
 z=F.merge(pd.read_csv(o/'build.csv'),on=['s','p','a','b'],suffixes=('_fine','_base'),validate='one_to_one')
 assert len(z)==68
 out=[]
 for (p,s),d in z.groupby(['p','s']):
  for f in ['I973_d','band_d','I973_m']:
   r=d.sort_values('a');x,y=[np.diff(r[f+'_'+j].values)[0] for j in ['fine','base']]
   out.append([p,s,f,x,y,abs(x-y)/max(abs(y),1e-8),int(x*y<=0)])
 d=pd.DataFrame(out,columns='p s feature fine_gap base_gap relative_error sign_alert'.split())
 d.to_csv('refined_gaps.csv',index=False,mode='x')
 w=d.query("feature=='I973_d'")
 if (w.fine_gap<=0).any() or w.relative_error.max()>.15:sys.exit('HOLD: grid alert')
 print('Screen check only. No release to physical validation.')
else:sys.exit('prepare | check')
