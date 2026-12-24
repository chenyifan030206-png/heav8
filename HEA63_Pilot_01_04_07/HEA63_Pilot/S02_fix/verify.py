"""Fail-closed checks on R02 logs. Nothing here writes the formal pilot queue."""
from build import *
import csv,math,sys
def require(ok,msg):
    if not ok:raise ValueError(msg)
def fields(mode):
    return ('TIMES MindomA MaxdomA MindomSS MaxdomSS steel stored active feedW addW fixW'.split()+
            [f'{k}{i}' for k in ['conv','rad','beam'] for i in range(4 if k=='beam' else 6)]+
            ['MinrawA','MaxrawA']+[f'entry{i}' for i in range(6)]+
            (['diffdomSS','diffdomA','physdomSS','physdomA'] if mode!='none' else []))
def parse(path,case):
    data={};pos={};probes=[];keys=fields(config(case)['mode'])
    lines=path.read_text(encoding='utf8',errors='replace').splitlines()
    require([l for l in lines if l.startswith('REPAIR ')]==['REPAIR '+case],'case marker')
    for l in lines:
        k,_,s=l.partition(' ')
        if k in keys:
            require(k not in data,k+' duplicate');data[k]=json.loads(s)
        if k=='POS':
            tag,v=s.split(' ',1);require(tag not in pos,'duplicate pos');pos[tag]=json.loads(v)
        if k=='PROBE':probes.append(s)
    require(set(data)==set(keys),'missing '+str(set(keys)-data.keys()))
    ts=data['TIMES']
    require(len(probes)==len(ts)*15,'probe count')
    for i,l in enumerate(probes):
        t,tag,x,y,z,g,T,fl=l.split(',')
        require(float(t)==ts[i//15] and tag==f'P{i%15+1:02d}','probe time/id')
        require(0<=float(g)<=1 and all(math.isfinite(float(v)) for v in (x,y,z)),'probe data')
        if float(g)>0:require(math.isfinite(float(T)) and 0<=float(fl)<=1.000001,'active probe')
    for k in ('MinrawA MaxrawA MindomSS MaxdomSS MindomA MaxdomA').split():
        r=pos[k]
        require(len(r)==4 and all(len(a)==len(ts) and all(map(math.isfinite,a)) for a in r),k+' positions')
        require(all(abs(x-y)<1e-5 for x,y in zip(r[0],data[k])),k+' pos values')
    return data,pos,probes
def volume(t,width):
    # Front truncated at t=0. Integrate the smoothstep over the first track.
    n=10000;L=5*t+width/2;g=0.
    for i in range(n):
        x=L*(i+.5)/n;lo=max(0.,(x-width/2)/5);hi=(x+width/2)/5
        u=min(1.,max(0.,(t-lo)/(hi-lo)));g+=u*u*(3-2*u)
    return 4*L*g/n
def stats(d,case,archive=False):
    c=config(case);t=d['TIMES'];n=len(t);err=[]
    def test(ok,msg):
        if not ok:err.append(msg)
    require(n>=3 and all(len(a)==n and all(map(math.isfinite,a)) for a in d.values()),'time series')
    dt=[b-a for a,b in zip(t,t[1:])]
    require(min(dt)>0 and abs(t[0])<1e-10 and abs(t[-1]-c['end'])<1e-8,'time grid')
    test(max(dt)<=c['cap']+1e-9,'step cap')
    def integral(a):return sum((x+y)*h/2 for x,y,h in zip(a,a[1:],dt))
    def total(k):return list(map(sum,zip(*(v for name,v in d.items() if name.startswith(k)))))
    b=total('beam');ein=integral(b);env=integral(d['feedW'])-integral(d['fixW'])-integral(total('rad'))-integral(total('conv'))
    du=sum(d[k][-1]-d[k][0] for k in ('steel','stored'))
    res=du-env-ein;expectV=volume(t[-1],c['width'])
    r=dict(case=case,samples=n,max_dt_s=max(dt),end_s=t[-1],Pmin_W=min(b),Pmax_W=max(b),Ein_J=ein,
        net_nonlaser_J=env,deltaE_J=du,residual_J=res,correction_J=integral(d['addW']),end_mm3=d['active'][-1],target_mm3=expectV)
    for k,a in d.items():
        if k.startswith(('Min','Max')):
            peak=(min if k.startswith('Min') else max)(a);r[k]=[peak,t[a.index(peak)]]
            test(min(a)>=293.14 and max(a)<=2900,k+' range')
            test(abs(a[0]-(500 if c['cold'] else 293.15))<.001,k+' initial')
            if c['cold']:test(max(a)<=500.01,k+' hot overshoot')
            elif c['off']:test(max(abs(v-293.15) for v in a)<=.01,k+' isothermal')
        if k.startswith('entry'):test(min(a)>=293.14 and max(a)<=2900,k+' range')
    test(abs(d['active'][0])<1e-6 and all(y>=x-1e-6 for x,y in zip(d['active'],d['active'][1:])),'activation')
    test(abs(d['active'][-1]-expectV)<=.01*expectV+1e-5,'activation volume')
    test(max(map(abs,d['feedW']))<1e-7,'feed reference')
    test(max(abs(v) for v in d['beam2']+d['beam3'])<1e-6,'upper exposure')
    if c['off']:
        test(max(map(abs,b))<1e-7,'dark power')
        test(abs(res)<=(.05 if c['cold'] else .001),'absolute dark residual')
        if c['cold']:test(r['correction_J']<0 and min(d['MinrawA'])<499.99,'cold feed')
    else:
        test(min(b)>=570.24 and max(b)<=581.76,'laser power')
        test(abs(ein-576*t[-1])<=.01*576*t[-1],'pulse energy')
        r['relative']=abs(res)/ein if ein>0 else None
        test(ein>0 and r['relative']<=.02,'energy balance')
    if c['mode']!='none':
        a=integral(total('diff'));h=integral(total('phys'))
        r['added_to_physical_dissipation']=a/h if h>1e-12 else None
        test(a>=-1e-8 and h>=-1e-8,'dissipation sign')
        if not c['off']:test(a>0 and h>0,'inactive correction')
    r['flags']=err
    r['status']='REJECT' if err else 'SHORT_CHECK_ONLY'
    if archive:r['status']='HISTORICAL_REJECT' if err else 'ARCHIVE_ONLY'
    return r
def archive_check():
    rows=list(csv.DictReader((HERE/'reference/history.csv').open(encoding='utf8')))
    d={k:[float(r[k]) for r in rows] for k in rows[0]};r=stats(d,'order',True)
    r['case']='S02_halo';old=json.loads((HERE/'reference/reopen.json').read_text())
    require(all(abs(r[k]-old[k])<1e-9 for k in ('Ein_J','deltaE_J','residual_J','relative')),'history replay')
    require('MindomSS range' in r['flags'] and 'MindomA range' in r['flags'],'missed failure')
    return r
def audit(root,case,run,read=False):
    parent=jobid(case,run);j=parent+('_read' if read else '')
    p=root/'jobs'/j;f=p/'Build.java'
    require(f.read_bytes()==(reader(case,parent) if read else model(case)).encode(),'code mismatch')
    sha=digest(f.read_bytes());s=json.loads((p/'state.json').read_text())
    require(sha==(p/'submitted.sha256').read_text().strip()==s['sha256'] and s['state']=='needs_validation','receipt')
    require((p/'result.mph').stat().st_size>0 and '6.3.0.290' in (p/'batch.log').read_text(errors='replace'),'MPH or version')
    data,pos,probes=parse(p/'console.log',case);r=stats(data,case)
    r.update(job=j,source=sha,reopened=read)
    if read:
        init,_,_=parse(root/'jobs'/parent/'console.log',case)
        require(all(len(a)==len(init[k]) and all(math.isclose(x,y,abs_tol=1e-5,rel_tol=1e-9) for x,y in zip(a,init[k])) for k,a in data.items()),'reopen disagreement')
    out=root/'qa'/j;out.mkdir()
    with (out/'history.csv').open('x',newline='') as f1:
        w=csv.writer(f1);w.writerow(data);w.writerows(zip(*data.values()))
    with (out/'extrema.csv').open('x',newline='') as f1:
        w=csv.writer(f1);w.writerow(['tag','s','K','x_mm','y_mm','z_mm'])
        for k,rows in pos.items():
            for row in zip(data['TIMES'],*rows):w.writerow([k,*row])
    (out/'probe_history.csv').write_text('t_s,probe,x_mm,y_mm,z_mm,g,T_K,fL\n'+'\n'.join(probes)+'\n')
    (out/'report.json').write_text(json.dumps(r,indent=2,allow_nan=False))
    return r
if __name__=='__main__':
    print(json.dumps(archive_check(),indent=2))
