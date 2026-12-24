from pathlib import Path
import sys, hashlib, zipfile, re, json, struct, csv
import numpy as np,pandas as pd
sys.path.insert(0,'../Depth17_split01')
import decode as d
from decode import xyz,tet,T,t,hist,aa,ss
def g(x,s):
    mid=(x+12)/5
    l=np.maximum(mid-.04,0)
    u=np.clip((s-l)/(mid+.04-l),0,1)
    return np.where(x>=-12-1e-9,u*u*(3-2*u),0)
def beam(x,y,s):
    return 288/np.pi*np.exp(-.5*((x+12-5*s)**2+(y+7)**2)) # MW/m2
def faces(ii,h):
    a=tet[ii]
    b=np.abs(xyz[a,2]-h)<1e-9
    k=b.sum(1)==3
    return np.sort(a[k][b[k]].reshape(-1,3),axis=1),ii[k]
f,j=faces(ss,0)
fn=np.unique(f)
def graph(a):
    from itertools import combinations
    e=np.unique(np.sort(np.vstack([a[:,[i,j]] for i,j in combinations(range(a.shape[1]),2)]),1),axis=0)
    G={}
    for i,j in e:
        G.setdefault(i,set()).add(j);G.setdefault(j,set()).add(i)
    return G
def components(u,L=1708,nodes=fn,G=None):
    if G is None:G=G0
    v=set(nodes[u[nodes]>=L]);groups=[]
    while v:
        m={v.pop()};Q=list(m)
        while Q:
            w=G[Q.pop()]&v;v-=w;m|=w;Q.extend(w)
        p=max(m,key=u.__getitem__)
        groups.append((float(xyz[p,0]),float(xyz[p,1]),float(u[p]),len(m),int(p)))
    return sorted(groups)
G0=graph(f)
G3=graph(tet[ss])
def saddle(u,i,j,G=G0):
    import heapq
    Q=[(-u[i],i)];seen=set()
    while Q:
        v,k=heapq.heappop(Q)
        if k==j:return -v
        if k in seen:continue
        seen.add(k)
        for a in G[k]-seen:heapq.heappush(Q,(max(v,-u[a]),a))
def summarize(u):
    a=components(u)
    b=components(u,1708,d.ssnodes,G3)
    vals=[len(a),len(b),len(components(u,1675))]
    if len(a)==2:
        i,j=[k[-1] for k in a]
        return vals+[saddle(u,i,j),saddle(u,i,j,G3)]+list(a[0])+list(a[1])
    return vals+[np.nan]*12
fields='n1708_top n1708_vol n1675_top saddle_top_K saddle_vol_K'.split()+[side+'_'+k for side in ['left','right'] for k in ['x','y','K','nodecount','id']]

