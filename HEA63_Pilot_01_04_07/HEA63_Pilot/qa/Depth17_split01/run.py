from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,time,csv,json,os,sys
jobs=[(p,s,a,70-a) for p,ss in [(1,[6,10]),(2,[10,14])] for s in ss for a in [10,60]]+[(2,s,60,10) for s in [1,5,9,13]]
cases={int(x['s']):[x[k] for k in ('eta','h','k','c')] for x in csv.DictReader(open('scenarios.csv'))}
for name in ['depth','fine']:
 sp.run(['g++','-std=c++17','-O3','-march=native','-ffp-contract=off',name+'.cpp','-o',name],check=True)
cfg=[(2,6000),(2,3000),(2,3800),(3,1900),(4,1900)]
def run(job):
 (p,s,a,b),(n,dt)=job
 P,v=[None,(1620,4.5),(1800,6)][p]
 folder=Path('raw')/f'n{n}_{dt}'/f'{s}_{p}_{a}';folder.mkdir(parents=True)
 args=list(map(str,['./depth' if n==2 else './fine',P,v,*cases[s],n,dt/1e6,a,folder,b]))
 t=time.monotonic()
 with (folder/'summary.csv').open('x') as f:r=sp.run(args,stdout=f,stderr=sp.PIPE)
 rec=dict(path=str(folder),args=args,returncode=r.returncode,seconds=time.monotonic()-t,stderr=r.stderr.decode())
 (folder/'run.json').write_text(json.dumps(rec))
 print(folder,round(rec['seconds'],2),r.returncode,rec['stderr'],flush=True)
 return r.returncode
with ThreadPoolExecutor(12) as pool:codes=list(pool.map(run,[(j,c) for c in cfg for j in jobs]))
sys.exit(any(codes))
