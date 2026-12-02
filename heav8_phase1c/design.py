"""Phase I-C normalized, pre-response design comparison."""
from itertools import product
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist, pdist


def basis(x):
    a,b,c=np.asarray(x).T
    return np.column_stack([np.ones(len(a)),a,b,c,a*a,b*b,c*c,a*b,a*c,b*c])


def design():
    levels=np.linspace(-1,1,5)
    pool=np.array(list(product(levels,repeat=3)))
    anchors=[(0,0,0),(-.5,-.5,.5),(.5,.5,.5),(-.5,-.5,-.5),(-.5,.5,.5)]
    hold=[(-.5,0,.5),(.5,0,-.5),(0,-.5,.5),(0,.5,-.5)]
    ids={tuple(p):i for i,p in enumerate(pool)}
    protected=[ids[p] for p in anchors]
    validation=[ids[p] for p in hold]
    candidates=[i for i in range(len(pool)) if i not in validation]
    def logdet(points, jitter=0):
        f=basis(pool[points])
        return np.linalg.slogdet(f.T@f + jitter*np.eye(f.shape[1]))[1]
    results={}
    for method in ('maximin','constrained_doptimal'):
        selected=protected.copy()
        while len(selected)<12:
            available=[i for i in candidates if i not in selected]
            if method=='maximin':
                dist=cdist(pool[available],pool[selected])
                score=list(zip(dist.min(axis=1),dist.mean(axis=1)))
                chosen=max(range(len(available)),key=lambda i:score[i])
                selected.append(available[chosen])
            else:
                selected.append(max(available,key=lambda i:logdet(selected+[i],1e-9)))
        if method=='constrained_doptimal':
            while True:
                baseline=logdet(selected)
                exchanges=[(logdet(selected[:k]+[i]+selected[k+1:]),k,i)
                           for k in range(len(protected),len(selected)) for i in candidates if i not in selected]
                score,k,i=max(exchanges)
                if score<=baseline+1e-10:
                    break
                selected[k]=i
        results[method]=(pool[selected],pool[validation])
    return results


def design_outputs(out):
    comparisons=[]; rows=[]; neighbors=[]
    for name,(x,v) in design().items():
        rep=np.repeat(x[:2],2,axis=0)
        f=basis(x); fa=basis(np.vstack([x,rep]))
        d=cdist(x,x); np.fill_diagonal(d,np.inf)
        nearest=d.min(axis=1)
        std=np.abs(np.corrcoef(x.T)-np.eye(3))
        rank=np.linalg.matrix_rank(f)
        comparisons.append(dict(method=name,n_distinct=12,n_repeats=4,n_holdout=4,rank=rank,
                                condition=np.linalg.cond(f) if rank==10 else np.inf,
                                log_determinant=np.linalg.slogdet(f.T@f)[1] if rank==10 else -np.inf,
                                with_repeats_logdet=np.linalg.slogdet(fa.T@fa)[1] if rank==10 else -np.inf,min_distance=pdist(x).min(),
                                NN_median=np.median(nearest),NN_max=nearest.max(),
                                boundary_fraction=np.isclose(abs(x),1).any(axis=1).mean(),
                                boundary_faces=sum((x[:,i]==a).any() for i in range(3) for a in (-1,1)),
                                max_abs_correlation=std.max()))
        for role,values in [('initial',x),('independent_repeat',rep),('sealed_validation',v)]:
            for j,pt in enumerate(values):
                rows.append(dict(method=name,role=role,sequence=j+1,log_power=pt[0],log_speed=pt[1],log_feed=pt[2],
                                 replicate_of=(j//2+1) if role=='independent_repeat' else None))
        neighbors.extend(dict(method=name,initial_row=i+1,distance=d0) for i,d0 in enumerate(nearest))
    for name,data in [('experimental_design_comparison',comparisons),('normalized_design_points',rows),('design_nearest_neighbor',neighbors)]:
        pd.DataFrame(data).to_csv(out/(name+'.csv'),index=False)


def screen(rows, bounds, validation_ids=()):
    """Geometry-only filter with externally supplied inclusive limits and support state."""
    if not bounds or any(not np.isfinite([low,high]).all() or low>high for low,high in bounds.values()):
        raise ValueError("Explicit finite, ordered geometry limits required")
    if set(bounds)-{'width','height','area','aspect'}:
        raise ValueError("Only explicitly named geometry constraints are supported")
    out=[]
    for row in rows:
        if row['id'] in validation_ids:
            continue
        if row.get('support')!='IN_DOMAIN' or any(row.get(k) is None or not np.isfinite(row[k]) for k in bounds):
            status='DEFER'
        else:
            status='WITHIN_GEOMETRY_CONSTRAINTS' if all(a<=row[k]<=b for k,(a,b) in bounds.items()) else 'OUTSIDE_CONSTRAINTS'
        out.append({'id':row['id'],'status':status,'formation_status':'UNVERIFIED'})
    return out
