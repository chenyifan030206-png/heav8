"""Pilot data contract. Standard library only. Never starts COMSOL."""
import csv, hashlib, math, json, pathlib, sys, bisect
ROOT=pathlib.Path(__file__).resolve().parents[1]
A=ROOT/'materials'/'A'
SS=ROOT/'materials'/'SS316L'
BUILDS=('01','04','07')
MATS=('nominal','shift_low','shift_high','ks_low','ks_high','cscale_low','cscale_high','Lscale_low','Lscale_high','rscale_low','rscale_high')
FILES=('k','cpApp','cpSens','hRel','fL')
def require(ok,message):
    if not ok:raise ValueError(message)
def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(path,rows,keys=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys or list(rows[0]));w.writeheader();w.writerows(rows)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def matfolder(case):
    require(case in MATS,'unknown case')
    return A/'nominal' if case=='nominal' else A/'cases'/case
def tracks(b):
    require(b in BUILDS,'pilot builds only')
    return [i for i in read(ROOT/'inputs'/'tracks.csv') if i['build']==b]
def signature(files):
    return hashlib.sha256(''.join(sha(p) for p in files).encode()).hexdigest()
def loadtables(path,pre,fields):
    raw={k:[tuple(map(float,line.split())) for line in (path/(pre+k+'.txt')).read_text().splitlines()] for k in fields}
    t=[x for x,y in raw['k']]
    require(t[0]==293.15 and t[-1]==2900 and all(x<y for x,y in zip(t,t[1:])),str(path)+' T')
    for k,arr in raw.items():
        require([x for x,y in arr]==t and all(math.isfinite(y) for x,y in arr),k+' grid/nonfinite')
    d={k:[y for x,y in arr] for k,arr in raw.items()}
    for k in ['k','cpApp','cpSens']:require(min(d[k])>0,k+' positivity')
    f=d['fL']; require(f[0]==0 and f[-1]==1 and all(0<=x<=y<=1 for x,y in zip(f,f[1:])),'fraction')
    h=L=err=0.
    for j in range(1,len(t)):
        dt=t[j]-t[j-1]
        dq=(d['cpApp'][j]+d['cpApp'][j-1])*.5*dt
        h+=dq;L+=dq-(d['cpSens'][j]+d['cpSens'][j-1])*.5*dt
        err=max(err,abs(d['hRel'][j]-h))
    require(err<.01 and abs(d['hRel'][0])<1e-8,'h integral')
    return t,d,L,err
def check():
    records=read(A/'audit'/'cases.csv')
    require(tuple(i['case'] for i in records)==MATS,'case order')
    summaries=[];pts=[]
    for x in records:
        case=x['case'];p=matfolder(case)
        t,d,L,err=loadtables(p,'A_',(*FILES,'rho'))
        require(max(abs(v-float(x['rho_kg_m3'])) for v in d['rho'])<1e-4,'rho')
        require(abs(L-float(x['Lexcess_Jkg']))<.01,'latent heat')
        for key,col in [('fL','fL1700'),('k','k1700'),('hRel','H1700_Jkg')]:
            require(math.isclose(d[key][t.index(1700)],float(x[col]),rel_tol=1e-8,abs_tol=1e-6),key)
        for key,val in [('T01_K',.01),('T99_K',.99)]:
            j=bisect.bisect_left(d['fL'],val);u=(val-d['fL'][j-1])/(d['fL'][j]-d['fL'][j-1])
            require(abs(t[j-1]+u*(t[j]-t[j-1])-float(x[key]))<.01,key)
        summaries.append(dict(case=case,material_sha=signature(sorted(p.glob('*.txt'))),rows=len(t),rho=d['rho'][0],L_Jkg=round(L,4),max_H_error_Jkg=err))
        for T in [300,1000,1670,1700,1750,1800,2000]:
            pts.append(dict(case=case,T_K=T,**{k:v[t.index(T)] for k,v in d.items()}))
    _,_,L,_=loadtables(SS,'SS316L_prior_',FILES)
    require(abs(L-290000)<290,'SS316L latent')
    require(len(read(ROOT/'inputs'/'tracks.csv'))==84,'track count')
    plan=read(ROOT/'inputs'/'pilot.csv')
    require([r['build'] for r in plan]==list(BUILDS),'build filter')
    for row,b,(w,t2,t3) in zip(plan,BUILDS,[(0,78.4,156.8),(-1,48.4,156.8),(1,108.4,156.8)]):
        require(int(row['a'])==0 and int(row['w'])==w and float(row['wait12_s'])==40+30*w and float(row['wait23_s'])==40-30*w,'plan')
        require(all(float(row['P%d_W'%i])==1800 and float(row['v%d'%i])==5 for i in [1,2,3]),'P or v')
        tr=tracks(b);require(len(tr)==28,'track count')
        total=power=0
        for layer,n,t0 in [(1,8,0.),(2,12,t2),(3,8,t3)]:
            rr=[i for i in tr if int(i['layer'])==layer];require(len(rr)==n,'layer')
            for j,i in enumerate(rr):
                sign=(-1)**j; a=2*j-7;c=2*j-11
                expected=(c,-8*sign,c,8*sign) if layer==2 else (-12*sign,a,12*sign,a)
                require(tuple(float(i[k]) for k in ['x0','y0','x1','y1'])==expected,'coordinates')
                dt=3.2 if layer==2 else 4.8
                require(int(i['track'])==j+1 and abs(float(i['start_s'])-t0-dt*j)<1e-7 and abs(float(i['end_s'])-t0-dt*(j+1))<1e-7,'schedule')
                require(float(i['W'])==1800 and float(i['mm_per_s'])==5,'laser');total+=dt;power+=dt*1800
        require(abs(total-115.2)<1e-5 and abs(power-207360)<1e-3,'energy')
    return summaries,pts
def queue(sums):
    rows=[]
    for run,group in [('base',MATS[:1]),('mesh',MATS[:1]),('half',MATS[:1]),('base',MATS[1:])]:
        for case in group:
            for b in BUILDS:
                t=tracks(b)
                rows.append(dict(order=len(rows)+1,run_id=f'B{b}_{case}_{run}',build=b,case=case,variant=run,
                 mesh='M2' if run=='mesh' else 'M1',dt_on_s=0.003 if run=='half' else 0.006,
                 dt_wait_fast_s=0.025 if run=='half' else .05,dt_wait_s=.125 if run=='half' else .25,
                 wait12_s=int(float(t[8]['start_s'])-38.4+1e-5),wait23_s=round(156.8-float(t[19]['end_s'])),
                 start2_s=float(t[8]['start_s']),start3_s=float(t[20]['start_s']),eta=.32,hfix=500,
                 material_sha=sums[MATS.index(case)]['material_sha']))
    return rows
def tasks():
    return {i['run_id']:i for i in read(ROOT/'inputs'/'queue.csv')}
if __name__=='__main__':
    summaries,pts=check();q=queue(summaries)
    paths=[ROOT/'inputs'/p for p in ['queue.csv','material_check.csv','readback.csv']]
    for path,rows in zip(paths,[q,summaries,pts]):
        if '--init' in sys.argv:
            require(not path.exists(),'refuse overwrite');write(path,rows)
        require(read(path)==[{k:str(v) for k,v in r.items()} for r in rows],str(path)+' inconsistent')
    for line in (ROOT/'inputs'/'LOCK.sha256').read_text().splitlines():
        ref,f=line.split('  ',1)
        require(sha(ROOT/f)==ref,'input changed '+f)
    print('INPUTS_OK | 11 A cases, 66 A tables, 5 SS tables, 84 tracks, 33 base + 6 checks | max H readback error J/kg',max(i['max_H_error_Jkg'] for i in summaries))
