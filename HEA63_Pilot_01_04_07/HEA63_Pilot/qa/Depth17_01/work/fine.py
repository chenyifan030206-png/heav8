import concurrent.futures as cf,subprocess as sp,pathlib,sys,time,csv,os
out=pathlib.Path(sys.argv[1]);out.mkdir()
sp.run(['g++','-std=c++17','-O3','-march=native','-ffp-contract=off','fine.cpp','-o',str(out/'depth.exe')],check=True)
with open('prev/uq.csv') as f:cases={int(r['s']):[r['eta'],r['h'],r['k'],r['c']] for r in csv.DictReader(f)}
cases.update({17:[.3136,475,"nom","nom"],18:[.3264,475,"nom","nom"],19:[.3136,525,"nom","nom"],20:[.3264,525,"nom","nom"]})
def job(x):
 s,p,a,*waits=x;P,v=[(1800,5),(1620,4.5),(1800,6)][p]
 d=out/f'{s}_{p}_{a}';d.mkdir();t=time.time()
 with (d/'summary.csv').open('w') as f:r=sp.run(list(map(str,[out/'depth.exe',P,v,*cases[s],3,.0038,a,d,*waits])),stdout=f,stderr=sp.PIPE)
 print(d,round(time.time()-t,1),r.returncode,r.stderr.decode(),flush=True)
 return r.returncode
jobs=[(s,p,a) for s in [0,3,6,4,5,11,14,12,13,1,8,2,7,9,16,10,15] for p in range(3) for a in (10,40,70)]
assert len(sys.argv)==3
if len(sys.argv)>2:
 with open(sys.argv[2]) as f:jobs=[tuple(map(int,r)) for r in csv.reader(f)]
with cf.ThreadPoolExecutor(int(os.getenv('JOBS',9))) as pool:errors=list(pool.map(job,jobs))
sys.exit(any(errors))
