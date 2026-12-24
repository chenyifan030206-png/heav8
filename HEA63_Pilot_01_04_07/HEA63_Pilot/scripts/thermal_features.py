"""Piecewise-linear threshold crossings for accepted probe sequences only."""
from math import isfinite
def thermal_features(time,temp,birth,lo,hi):
    if not (len(time)==len(temp)==len(birth) and lo<hi):raise ValueError('dimensions')
    pts=[(t,v) for t,v,g in zip(time,temp,birth) if g>0.01]
    if not pts or not all(isfinite(t) and isfinite(v) for t,v in pts):raise ValueError('missing thermal history')
    liquid=0.;melt=[];rates=[];last=None
    armed=pts[0][1]<hi
    if not armed:melt.append(pts[0][0])
    for (t,a),(u,b) in zip(pts,pts[1:]):
        if u<=t:raise ValueError('time')
        def cross(x):return t+(x-a)*(u-t)/(b-a)
        if min(a,b)>=hi:liquid+=u-t
        elif max(a,b)>=hi:liquid+=u-cross(hi) if a<b else cross(hi)-t
        if a<hi<=b:
            if armed:melt.append(cross(hi))
            armed=False;last=None
        if a>=hi>b:last=cross(hi)
        if a>=lo>b:
            if last is not None:
                rates.append((cross(lo),(hi-lo)/(cross(lo)-last)))
            last=None;armed=True
    valid=rates and last is None and pts[-1][1]<hi and rates[-1][0]>melt[-1]
    return dict(Tpeak_K=max(v for _,v in pts),remelts=max(0,len(melt)-1),
                first_melt_s=melt[0] if melt else 'NA',last_melt_s=melt[-1] if melt else 'NA',
                liquid_s=liquid,last_cooling_Ks=rates[-1][1] if valid else 'NA')
if __name__=='__main__':
    y=thermal_features(range(6),[300,1900,1500,1900,1800,1500],[1]*6,1600,1700)
    assert y['remelts']==1 and abs(y['last_cooling_Ks']-300)<1e-8
    assert thermal_features([0,1],[1700,1800],[1,1],1600,1700)['last_cooling_Ks']=='NA'
    print('Synthetic threshold tests only: OK')
