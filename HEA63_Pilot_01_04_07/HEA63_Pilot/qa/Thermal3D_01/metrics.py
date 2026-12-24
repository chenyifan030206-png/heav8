from field import *
from scipy.spatial import ConvexHull,cKDTree
from itertools import combinations
def groups(u,G,N):
    v=set(N[u[N]>=1708]);gs=[]
    while v:
        m={v.pop()};Q=list(m)
        while Q:
            w=G[Q.pop()]&v;v-=w;m|=w;Q.extend(w)
        gs.append(m)
    return sorted(gs,key=lambda x:xyz[max(x,key=u.__getitem__),0])
def measure(elems,m,u):
    shapes=[];points=[]
    for e in elems[np.isin(elems,list(m)).any(1)]:
        ps=list(xyz[e[u[e]>=1708]])
        for i,j in combinations(e,2):
            if (u[i]>=1708)!=(u[j]>=1708):
                ps.append(xyz[i]+(xyz[j]-xyz[i])*(1708-u[i])/(u[j]-u[i]))
        ps=np.array(ps);points.extend(ps);shapes.append(ConvexHull(ps[:,:len(e)-1]).volume)
    return sum(shapes),np.array(points)
U=T[-1];rows=[]
for group in groups(U,G3,d.ssnodes):
    area,xy=measure(f,group,U);vol,pts=measure(tet[ss],group,U)
    peak=max(group,key=U.__getitem__)
    rows.append(dict(node=peak,nodes=len(group),x=xyz[peak,0],y=xyz[peak,1],K=U[peak],mm2=area,mm3=vol,depth_um=-1000*pts[:,2].min(),xmin_mm=xy[:,0].min(),xmax_mm=xy[:,0].max(),g=g(xyz[peak,0],t[-1]),q0=beam(*xyz[peak,:2],t[-1])))
print(rows);pd.DataFrame(rows).to_csv('islands60.csv',index=False)
print('peak distance',np.linalg.norm(xyz[rows[1]['node']]-xyz[rows[0]['node']]))
print('x gap',rows[1]['xmin_mm']-rows[0]['xmax_mm'])
m=(abs(xyz[fn,0]+11.8)<.9)&(abs(xyz[fn,1]+7)<.6)
print('median nnd',np.median(cKDTree(xyz[fn]).query(xyz[fn[m]],k=2)[0][:,1]))
print('all raw nodes at 60ms',components(U,1708,np.arange(len(U)),graph(tet)))
print('first peak',d.peakpos[np.where(hist.MaxdomSS>=1708)[0][0]])
print('A spike ratio', (2493.240039-2189.355568)/(2493.240039-293.15))
print('CM',pd.read_csv('frames.csv').groupby('view').ms.agg(['min','max','nunique','size']))

