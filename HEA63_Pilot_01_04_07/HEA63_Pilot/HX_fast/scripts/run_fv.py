"""Portable benchmark wrapper. Run from any working directory with a fresh output name."""
from pathlib import Path
import sys, shutil, subprocess, argparse, os
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('suite',choices=['quick','line','wait','fine','replicate'])
p.add_argument('output',type=Path)
args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True)
exe=out/('fv.exe' if os.name=='nt' else 'fv')
c=next((shutil.which(v) for v in ('g++','clang++','cl') if shutil.which(v)),None)
if not c:raise SystemExit('C++17 required. Use x64 Visual Studio Native Tools or g++/clang++.')
msvc=Path(c).stem.lower()=='cl'
cmd=[c,'/EHsc','/std:c++17','/O2',str(R/'fv.cpp'),'/Fe:'+str(exe)] if msvc else [c,'-std=c++17','-O3',str(R/'fv.cpp'),'-o',str(exe)]
subprocess.run(cmd,cwd=out,check=True)
def job(label,n,b,count,div=1,limit=None):
    args=[str(exe),str(n),str(div),b,str(count),str(out/label)]+([] if limit is None else [str(limit)])
    subprocess.run(args,cwd=R,check=True)
if args.suite in ['quick','replicate']:
    for n in ([2,3,4] if args.suite=='quick' else [2,3,4,6]):job('pass'+str(n),n,'01',1)
    job('pass4half',4,'01',1,2)
if args.suite in ['line','replicate']:
    for n in [2,3,4,6,8]:job('fixed'+str(n),n,'01',1,1,.000625)
if args.suite in ['wait','replicate']:
    for n in [2,3]:job('all'+str(n),n,'all',28)
    job('all2half',2,'all',28,2)
    job('noshare2',2,'01',28)
if args.suite in ['fine','replicate']:
    for n in [2,3]:job('time'+str(n),n,'01',28,1,.84/(6*13.4/.25+3/.5))
    job('full4',4,'01',28)
with (out/'summary.csv').open('x') as f:subprocess.run([sys.executable,str(R/'scripts/summarize.py'),str(out)],check=True,stdout=f)
