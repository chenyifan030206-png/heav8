"""Run in FV2 root with Python 3.10+, g++ 10+. Never overwrite evidence."""
import argparse,subprocess as sp,os,sys,json
from pathlib import Path
def plan():
    for m in ('old','local'):
        for n in ([4,8,12,16,24] if m=='old' else [2,3,4,8,12,16,24]):
            yield f'{m}_{n}',m,n,.0001 if n<24 else .00005,1800,5
    for n in [8,16]:yield f'half_{n}','local',n,.00005,1800,5
    for n in [2,3,4]:yield f'bulk_{n}','local',n,.006 if n<4 else .002,1800,5
    for m in ('cold','zero'):yield m+'_8',m,8,.0001,1800,5
    for i,p,v in [('n2',1800,5),('eq360',1620,4.5),('fast',1800,6),('low',1620,5),('high',1980,5),('h250',1800,5),('h1000',1800,5)]:
        yield i,'all',2,.006,p,v
        if i in ['n2','eq360','fast']:yield ('n3' if i=='n2' else i+'_3'),'all',3,.004,p,v
    for n in (2,3,4):yield ('same'+str(n) if n<4 else 'n4'),'full',n,.002,1800,5
    yield 'custom','full',2,.006,1800,5
    yield 'line6','line',6,.001,1800,5
def extra(key):
    if key in ['h250','h1000']:return [-1,-1,int(key[1:])]
    if key=='custom':return [25,55,500]
    return []
def main():
    a=argparse.ArgumentParser()
    a.add_argument('out',type=Path);a.add_argument('--scope',choices=['smoke','short','all'],default='smoke')
    b=a.parse_args();o=b.out.resolve();o.mkdir(parents=True)
    exe=str(o/('fv2.exe' if os.name=='nt' else 'fv2'))
    sp.run(['g++','-O3','-std=c++17','fv2.cpp','-o',exe],check=True)
    for key,m,n,dt,p,v in plan():
        if b.scope=='smoke' and key not in ['local_8','zero_8','cold_8']:continue
        if b.scope=='short' and m in ('full','line','all'):continue
        cmd=[exe,m,n,dt,'01',p,v,.4,o/key,*extra(key)]
        sp.run(list(map(str,cmd)),check=True)
    if b.scope=='smoke':
        import csv
        for m in ['local','cold','zero']:
            rows=list(csv.DictReader((o/(m+'_8')/'history.csv').open()))
            assert len(rows)==601 and max(abs(float(r['residual'])) for r in rows)<1e-7
            assert abs(float(rows[-1]['active'])-1.196875)<1e-7
            if m=='local':assert abs(float(rows[-1]['entry2'])-float(list(csv.DictReader(open('results/local_8/history.csv')))[-1]['entry2']))<1e-4
        print('smoke passed')
        return
    if b.scope=='all':
        (o/'independent').mkdir()
        for mode in ['cold','on']:
            for seed in [3,14,71,113]:
                with (o/'independent'/f'project_{mode}-{seed}.json').open('w') as f:sp.run([sys.executable,'reference/A03_independent/lab.py','project',str(seed),'.00025','.06',mode],stdout=f,check=True)
    sp.run([sys.executable,'tools/check.py','--base',str(o),'--out',str(o/'analysis')],check=True)
    if b.scope=='all':sp.run([sys.executable,'tools/analyze.py',str(o),str(o/'analysis')],check=True)
if __name__=='__main__':main()
