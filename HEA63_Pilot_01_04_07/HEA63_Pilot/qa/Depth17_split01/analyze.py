from pathlib import Path
import numpy as np,pandas as pd,hashlib,json
from extract import features
from collect import summarize
out=Path('analysis');out.mkdir(exist_ok=True)
prev=Path('../Depth17_01/work')
ref=pd.read_csv(prev/'results/build.csv')
sc=pd.read_csv('scenarios.csv').set_index('s')
qa=[];dep=[];common=[]
cfg=['n2_6000','n2_3000','n2_3800','n3_3800','n3_1900','n4_1900']
cases=[(p,s,a,70-a) for p,ss in [(1,[6,10]),(2,[10,14])] for s in ss for a in [10,60]]+[(2,s,60,10) for s in [1,5,9,13]]
for p,s,a,b in cases:
 P,v=(1620,4.5) if p==1 else (1800,6)
 case=f'{s}_{p}_{a}'; name='V%02d'%(5+2*p+int(a==60));waves={}
 meta=dict(s=s,p=p,a=a,b=b,id=name)
 for c in cfg:
    d=(prev/'verifyFine' if c=='n3_3800' else Path('raw')/c)/case
    f=d/f'{b}.bin'
    info=json.loads((d/'run.json').read_text()) if c!='n3_3800' else {}
    assert not info.get('returncode',0)
    av,bv,_,_,_,end,ein,V,res,low,n,r3,u3=np.loadtxt(d/'summary.csv',delimiter=',')
    assert av==a and bv==b and abs(end-576/v-a-b)<1e-6 and abs(ein-576*P*sc.loc[s,'eta']/v)<1e-5 and abs(V-2304)<1e-6 and abs(res)<1e-5 and low>=293.14
    x=np.fromfile(f,'<f8').reshape(-1,7);t=x[:,0];dt=np.diff(np.r_[0,t])
    assert len(x)==n and np.isfinite(x).all() and abs(t[-1]-end-60)<1e-7 and dt.min()>0 and dt.max()<=int(c[3:])/1e6+1e-9
    assert x[:,1:].max()<=2900 and all(min(abs(t-h))<1e-7 for h in [192/v,192/v+a,384/v+a,384/v+a+b,end])
    waves[c]=x
    qa.append(dict(**meta,cfg=c,steps=int(n),end_s=t[-1],dt_max=dt.max(),dt_median=np.median(dt),min_K=low,Ein_J=ein,volume=V,residual_J=res,time_s=info.get('seconds'),bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    for i in range(1,7):
        F=features(t,x[:,i],end);k=t<end+1e-7;F['preI']=features(t[k],x[k,i],end)['I973']
        dep.append(dict(**meta,cfg=c,z=i-.5,**F))
 for i in range(1,7):
    # Two meshes at identical internal times. Separate the effect of missing early records.
    for left,right in [('n2_3800','n3_3800'),('n3_1900','n4_1900')]:
        X,Y=waves[left],waves[right];assert np.array_equal(X[:,0],Y[:,0])
        k=(X[:,i]>0)&(Y[:,i]>0);tm=X[k,0]
        L=features(tm,X[k,i],end);R=features(tm,Y[k,i],end)
        A=features(X[:,0],X[:,i],end);B=features(Y[:,0],Y[:,i],end)
        full=B['I973']-A['I973'];shared=R['I973']-L['I973']
        common.append(dict(**meta,z=i-.5,mesh=left+'_'+right,first_delta_s=B['birth']-A['birth'],full=full,common=shared,activation_window=full-shared))
Q=pd.DataFrame(qa);D=pd.DataFrame(dep);C=pd.DataFrame(common)
assert len(Q)==72 and len(D)==432
for table,k in [(Q,'qa'),(D,'depth'),(C,'common')]:table.to_csv(out/(k+'.csv'),index=False)
print('QA',Q.residual_J.abs().max(),Q.min_K.min(),Q.steps.sum(),Q.bytes.sum(),Q[Q.time_s.notna()].steps.sum())
print(Q.groupby('cfg').agg({'dt_max':'max','steps':['min','max'],'time_s':'mean'}))
B=pd.concat([summarize(d).assign(cfg=c) for c,d in D.groupby('cfg')])
B.to_csv(out/'build.csv',index=False)
cols=['I973_d','I973_m','band_d']
for group,file in [('n2_6000',ref),('n3_3800',summarize(pd.read_csv(prev/'refined_depth.csv')))]:
 check=B[B.cfg==group].merge(file,on=['s','p','a','b'],validate='one_to_one')
 assert len(check)==12
 for k in cols:
    e=(check[k+'_x']-check[k+'_y']).abs().max();print(group,k,e);assert e<1e-6
rows=[]
for (s,p),d in B.groupby(['s','p']):
 for k in cols:
    z=d.pivot(index='cfg',columns='a',values=k).loc[cfg]
    second=z[60]
    if 10 in z:
        series=[('V08-V07' if p==1 else 'V10-V09',second-z[10])]
    else:series=[('V10',second)]
    for test,r in series:
        A,H,M,F,J,K=r.values
        orig=F-A;tm=M-A;grid=F-M
        assert abs(orig-tm-grid)<1e-8
        a=C[(C.s==s)&(C.p==p)]
        def calc(mesh):
            if k=='band_d':return np.nan
            q=a[a.mesh==mesh]
            def effect(d):
                v=d.sort_values('z').activation_window.to_numpy()
                return v.mean() if k=='I973_m' else v[-2:].mean()-v[:2].mean()
            return effect(q[q.a==60])-(effect(q[q.a==10]) if 10 in z else 0)
        win=calc('n2_3800_n3_3800');win2=calc('n3_1900_n4_1900')
        rows.append(dict(test=test,s=s,feature=k,**r.to_dict(),original=orig,original_pct=100*abs(orig/A),time6to38=tm,mesh38=grid,time_half_1mm=H-A,time_half_067=J-F,mesh19=K-J,mesh19_pct=100*abs((K-J)/J),start38=win,overlap38=grid-win,start19=win2,overlap19=K-J-win2,sign_change=r.min()<=0<=r.max()))
R=pd.DataFrame(rows);R.to_csv(out/'attribution.csv',index=False)
print(R[((R.test=='V10')&(R.feature=='I973_d'))|((R.test!='V10')&(R.feature=='I973_m'))].round(4).to_string(index=False))
print(R[(R.test!='V10')&(R.feature!='I973_m')][['test','s','feature',*cfg,'mesh19_pct','sign_change']].round(3).to_string(index=False))
print('max shifts',C.groupby('mesh').first_delta_s.agg(['min','max']))

