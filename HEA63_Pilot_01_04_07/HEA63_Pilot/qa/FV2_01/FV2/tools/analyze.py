from run import plan,extra
from pathlib import Path
import json,sys,numpy as np,pandas as pd
def read(f):return json.loads(f.read_text())
base,out=map(Path,sys.argv[1:] or ['results','analysis'])
out.mkdir(exist_ok=True,parents=True)
rows=[];lines=[]
for key,m,n,dt,p,v in plan():
    if m not in ('line','full','all'):continue
    q=base/key
    h=(extra(key) or [-1,-1,500])[-1]
    for build in (['01','04','07'] if m=='all' else ['01']):
        sub=q/build if m=='all' else q
        rec=read(sub/'result.json')
        S=pd.read_csv(sub/'segments.csv').set_index('segment')
        if m=='all':S=pd.concat([pd.read_csv(q/'shared'/'segments.csv').set_index('segment'),S])
        assert abs((S.Ein_J-S.loss_J-S.U_J)).max()<1e-4 and S.min_K.min()>=293.14 and rec['n']==n
        if build=='01':
            lines.append(dict(key=key,h_mm=2/n,p=p,v=v,hfix=h,**S.loc['laser1'].to_dict()))
        if m=='line':continue
        a,b=(25,55) if key=='custom' else {'01':(40,40),'04':(10,70),'07':(70,10)}[build]
        assert len(S)==31 and abs(S.loc['wait2','t_s']-192/v-a)<1e-6 and abs(S.loc['wait3','t_s']-384/v-a-b)<1e-6
        assert abs(rec['t_s']-(576/v+a+b+60))<1e-6 and abs(rec['Ein_J']-.32*p*576/v)<1e-4 and abs(rec['volume_mm3']-2304)<1e-6
        rows.append(dict(key=key,schedule=build if key!='custom' else 'custom',P=p,v=v,Eline=p/v,t12=a,t23=b,hfix=h,U2_J=S.loc['wait2','U_J'],U3_J=S.loc['wait3','U_J'],Ucool_J=S.loc['cool','U_J'],**rec))
D=pd.DataFrame(rows)
D.to_csv(out/'runs.csv',index=False)
pd.DataFrame(lines).to_csv(out/'line.csv',index=False)
r2,r3='rise2_proxy_K','rise3_proxy_K'
cols=[r2,r3,'U2_J','U3_J','Ucool_J','peakSS_K','peakA_K']
D['process']=D.P.astype(str)+'_'+D.v.astype(str)
lo=D[D.key.isin(['n2','eq360','fast'])];hi=D[D.key.isin(['n3','eq360_3','fast_3'])]
keys=['P','v','process','schedule','t12','t23']
pair=lo[keys+cols].merge(hi[keys+cols],on=keys,suffixes=('_lo','_mid'),validate='1:1')
assert len(pair)==9
pair.to_csv(out/'pairs.csv',index=False)
# Grouped tests of discretization only. No COMSOL/experimental targets.
report=[];pred=[]
for col in cols:
    x,y=[pair[col+s].to_numpy() for s in ['_lo','_mid']]
    for split in ['process','schedule']:
        Y=np.zeros((len(x),4))
        for group in pair[split].unique():
            idx=(pair[split]==group).to_numpy()
            X=x[~idx];z=y[~idx]
            # fixed small ridge on the unscaled one-dimensional slope, intercept unpenalized
            slope=np.dot(X-X.mean(),z-z.mean())/(np.sum((X-X.mean())**2)+1e-6)
            Y[idx,0]=z.mean()
            Y[idx,1]=x[idx]
            Y[idx,2]=x[idx]+(z-X).mean()
            Y[idx,3]=z.mean()+slope*(x[idx]-X.mean())
        for k,name in enumerate(['train_mean','raw','offset','affine']):
            e=Y[:,k]-y
            report.append(dict(feature=col,split=split,model=name,mae=abs(e).mean(),maxabs=abs(e).max(),rmse=np.mean(e**2)**.5))
            for i,err in enumerate(e):
                pred.append(dict(feature=col,split=split,model=name,row=i,process=pair.process.iloc[i],schedule=pair.schedule.iloc[i],mid=y[i],prediction=Y[i,k],error=err))
pd.DataFrame(pred).to_csv(out/'cv_predictions.csv',index=False)
R=pd.DataFrame(report);R.to_csv(out/'cv.csv',index=False)
# direct coarse-to-medium test on paired changes at fixed scheduling or at fixed process
deltas=[]
for axis,held in [('process','schedule'),('schedule','process')]:
    for value,df in pair.groupby(held):
        for i in range(3):
            for j in range(i+1,3):
                for col in cols:
                    l,u=[df[col+s].iloc[j]-df[col+s].iloc[i] for s in ['_lo','_mid']]
                    deltas.append(dict(axis=axis,fixed=value,a=df[axis].iloc[i],b=df[axis].iloc[j],feature=col,lo=l,mid=u,error=l-u,zero_delta_err=-u))
V=pd.DataFrame(deltas);V.to_csv(out/'contrasts.csv',index=False)
T=V.groupby(['axis','feature']).agg(mae=('error',lambda d:d.abs().mean()),zero_mae=('zero_delta_err',lambda d:d.abs().mean()))
T.to_csv(out/'contrast_summary.csv')
F=[]
for p in sorted((base/'independent').glob('project_*.json')):
    x=read(p);y=read(Path('reference/A03_independent')/p.name)
    assert all(abs(x[k]-y[k])<1e-5 for k in ['Tmax_SS_K','Tmax_A_active_K','max_all_A'])
    F.append(x)
assert len(F)==8
pd.DataFrame(F).to_csv(out/'independent_FE.csv',index=False)
print(D[['key','schedule',r2,r3,'peakA_K','wall_s_this_part']].round(2).to_string(index=False))
print(R[R.split=='process'].pivot(index='feature',columns='model',values='mae').round(3));print(T.round(3))
