"""Probe the actual archived failing nodes. Standard library only."""
from build import *
import math,csv
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(v,w):return [v[(i+1)%3]*w[(i+2)%3]-w[(i+1)%3]*v[(i+2)%3] for i in range(3)]
def vectors(p):
    a,b,c=([x-y for x,y in zip(r,p[0])] for r in p[1:])
    det=dot(a,cross(b,c))
    gs=[[x/det for x in r] for r in [cross(b,c),cross(c,a),cross(a,b)]]
    return abs(det)/6,[[-sum(v) for v in zip(*gs)]]+gs
def calc(lines,z,out):
    p={};E=[];S=[]
    for line in lines:
        if line.startswith('TS '):times=json.loads(line[3:])
        elif line.startswith('CENTER '+z+' '):
            _,_,u,dist=line.split();u=int(u)
        elif line.startswith('NODE '+z+' '):
            _,_,i,*x=line.split();p[int(i)]=[float(a)*1e-3 for a in x]
        elif line.startswith('TET '+z+' '):E.append(json.loads(line.split(' ',2)[2]))
        elif line.startswith('SER '+z+' '):S.append(json.loads(line.split(' ',2)[2]))
    if float(dist)>1e-5:raise ValueError(f'point {z} is not a mesh vertex; no nodal attribution')
    if len(S)!=len(p)+len(E) or not E or any(len(x)!=len(times) or not all(map(math.isfinite,x)) for x in S):raise ValueError('bad readback')
    T=dict(zip(p,S));kvals=S[len(p):]
    ref=json.loads((HERE/'reference/reopen.json').read_text())[['MindomSS','MindomA'][int(z)]]
    j=min(range(len(times)),key=lambda i:abs(times[i]-ref[1]))
    if abs(times[j]-ref[1])>1e-8 or abs(T[u][j]-ref[0])>1e-4:raise ValueError('archive mismatch')
    rows=[]
    for l,t in enumerate(times):
        K={v:0. for v in p if v!=u};qextra=0.
        for tet,k in zip(E,kvals):
            V,G=vectors([p[i] for i in tet]);a=tet.index(u)
            for b,v in enumerate(tet):
                if v==u:continue
                off=k[l]*V*dot(G[a],G[b]);K[v]+=off
                jump=T[v][l]-T[u][l]
                w=1/(1+(max(0,min(T[v][l],T[u][l])-293.15)/(5+.1*abs(jump)))**2)
                qextra+=max(0,off)*w*jump
        q=[-val*(T[v][l]-T[u][l]) for v,val in K.items()]
        rows.append([t,T[u][l],sum(v>1e-15 for v in K.values()),max(K.values()),sum(q),
                     sum(min(0,a) for a in q),qextra,sum(q)+qextra])
    with (out/('star_'+z+'.csv')).open('x',newline='') as f:
        w=csv.writer(f);w.writerow(['s','K','npositive','max_off_W_K','conduct_into_W','negative_parts_W','extra_into_W','modified_into_W']);w.writerows(rows)
    print('point',z,'prior to minimum and at minimum',rows[max(0,j-1):j+1])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['prepare','audit']);a.add_argument('run');x=a.parse_args()
    root=Path.cwd();source(root/'jobs/S02_halo/Build.java');j=jobid('star',x.run);path=root/'jobs'/j
    if x.action=='prepare':
        if not (root/'jobs/S02_halo/result.mph').is_file():raise FileNotFoundError('S02_halo/result.mph')
        path.mkdir();(path/'Build.java').write_bytes((HERE/'star.java.in').read_bytes());print(j)
    else:
        out=root/'qa'/j;out.mkdir()
        if json.loads((path/'state.json').read_text())['state']!='needs_validation':raise ValueError(j)
        lines=(path/'console.log').read_text(errors='replace').splitlines()
        for z in '01':
            try:calc(lines,z,out)
            except ValueError as e:print('INCONCLUSIVE',e)
