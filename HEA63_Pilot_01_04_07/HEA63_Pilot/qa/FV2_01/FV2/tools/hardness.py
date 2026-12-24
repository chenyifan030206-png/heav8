"""Ten-development-specimen pilot only. Fill the three depth-bin means. No use of test data."""
import numpy as np,pandas as pd,sys
from pathlib import Path
Y=['hv_bottom','hv_middle','hv_top']
def design():
    d=pd.read_csv('analysis/pairs.csv',dtype={'schedule':str})
    d=pd.concat([d,d.iloc[[0]]],ignore_index=True)
    d.insert(0,'specimen',['D%02d'%i for i in range(1,11)])
    d=d[['specimen','P','v','schedule','t12','t23','rise2_proxy_K_lo','rise3_proxy_K_lo']]
    d[Y]=np.nan
    return d
def fit(d):
    if len(d)!=10 or d.specimen.nunique()!=10:raise ValueError('one row per independent specimen required')
    y=d[Y].to_numpy(float)
    if not (np.isfinite(y).all() and (y>0).all()):raise ValueError('Missing or invalid HV. No training.')
    E=(d.P/d.v).to_numpy()
    p,v,w,r2,r3=[d[k].to_numpy() for k in ['P','v','t12','rise2_proxy_K_lo','rise3_proxy_K_lo']]
    X=np.array([p,v,w]).T; W=np.array([E,w]).T
    models={'fixed':np.ones((10,1)),'process':X,'RSM_E_wait':np.column_stack([W,(E-360)**2,(w-40)**2,(E-360)*(w-40)]),'FV':np.column_stack([X,r2,r3])}
    rows=[];contrast=[]
    for axis,g in [('process',d.P.astype(str)+'_'+d.v.astype(str)),('wait',d.schedule),('cell',d.P.astype(str)+'_'+d.v.astype(str)+'_'+d.schedule.astype(str))]:
        for k,M in models.items():
            yp=np.zeros_like(y)
            for j in g.unique():
                b=(g==j).to_numpy();a=~b
                mu=M[a].mean(0);sd=M[a].std(0);Z=(M-mu)/np.where(sd<1e-9,1,sd)
                beta=np.linalg.solve(Z[a].T@Z[a]+3*np.eye(Z.shape[1]),Z[a].T@(y[a]-y[a].mean(0)))
                yp[b]=y[a].mean(0)+Z[b]@beta
            for i in range(len(y)):
                rows.append(dict(split=axis,model=k,id=d.specimen.iloc[i],mae=np.mean(abs(y[i]-yp[i])),mean_err=yp[i].mean()-y[i].mean(),range_err=np.ptp(yp[i])-np.ptp(y[i]),**dict(zip(Y,yp[i]))))
            for i in range(10):
                for j in range(i):
                    if g.iloc[i]!=g.iloc[j] or axis=='cell':continue
                    delta=y[i]-y[j];est=yp[i]-yp[j]
                    contrast.append(dict(split=axis,model=k,a=d.specimen.iloc[i],b=d.specimen.iloc[j],mae=np.mean(abs(delta-est)),zero_mae=np.mean(abs(delta))))
    return pd.DataFrame(rows),pd.DataFrame(contrast)
if __name__=='__main__':
    if sys.argv[1]=='template':design().to_csv(sys.argv[2],index=False,mode='x')
    else:
        d=pd.read_csv(sys.argv[1],dtype={'schedule':str})
        ref=design()
        pd.testing.assert_frame_equal(d.drop(columns=Y),ref.drop(columns=Y),check_dtype=False,rtol=1e-7)
        a,b=fit(d);o=Path(sys.argv[2]);o.mkdir(parents=True)
        a.to_csv(o/'heldout_predictions.csv',index=False);b.to_csv(o/'heldout_contrasts.csv',index=False)
        print(a.groupby(['split','model']).mae.mean())
