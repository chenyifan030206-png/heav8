"""Independent nominal-path and Gaussian projection quadrature, no COMSOL call."""
from pathlib import Path
import csv,math
root=Path(__file__).resolve().parents[1]
with (root/'inputs'/'tracks.csv').open(encoding='utf-8-sig') as f:
    schedule=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f) ]
R=2.
def g(x,y,t,j):
    if x<-12 or x>=12 or y<-8 or y>=8:return 0.
    r=rows[([0,8,20][j])+(int((x+12)//2) if j==1 else int((y+8)//2))]
    l=math.hypot(x-r['x0'],0) if j!=1 else abs(y-r['y0'])
    tb=r['start_s']+l/r['mm_per_s']
    tlo=max(r['start_s'],tb-.2/r['mm_per_s'])
    thi=min(r['end_s'],tb+.2/r['mm_per_s'])
    u=min(1.,max(0.,(t-tlo)/(thi-tlo)))
    return u*u*(3.-2.*u)
def check(t):
    tracks=[r for r in rows if r['start_s']<=t<r['end_s']]
    assert len(tracks)<=1
    if not tracks:return [0.,0.,0.,0.]
    r=tracks[0]
    f=(t-r['start_s'])/(r['end_s']-r['start_s'])
    xc=r['x0']+f*(r['x1']-r['x0']);yc=r['y0']+f*(r['y1']-r['y0'])
    parts=[0.]*4;step=.1
    for i in range(-60,60):
        x=xc+(i+.5)*step
        for k in range(-60,60):
            y=yc+(k+.5)*step
            a,b,c=(g(x,y,t,j) for j in range(3))
            weights=(1-a,a-b,b-c,c)
            assert min(weights)>=-1.e-10 and abs(sum(weights)-1)<1.e-10
            Q=.32*r['W']*2/(math.pi*R**2)*math.exp(-2*((x-xc)**2+(y-yc)**2)/R**2)*step**2
            for index,w in enumerate(weights):parts[index]+=Q*w
    assert abs(sum(parts)/(.32*r['W'])-1)<1.e-6
    return parts

for b in [1,4,7]:
    rows=[i for i in schedule if i['build']==b]
    t2,t3=rows[8]['start_s'],rows[20]['start_s']
    for t in [0.,2.4,4.8,38.4,t2-.001,t2,t2+17.9,rows[19]['end_s'],t3-.001,t3,t3+19.5,195.2]:
        q=check(t)
        target=0 if (38.4<=t<t2 or rows[19]['end_s']<=t<t3 or t>=195.2) else 576
        assert abs(sum(q)-target)<.001
        print('build',b,'t',t,'absorbed W',round(sum(q),5),'by face',*[round(v,3) for v in q])
