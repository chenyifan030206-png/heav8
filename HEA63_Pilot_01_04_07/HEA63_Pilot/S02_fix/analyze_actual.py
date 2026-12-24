"""Supplemental read-only analysis of project S02 repair evidence."""
from pathlib import Path
import json,csv,math,hashlib,zipfile,re,struct,bisect,sys
base=Path('qa')
dst=base/'R02_review'
dst.mkdir(exist_ok=True)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(file,rows):
    if rows:
        with (dst/(file+'.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def mesh(p):
    with zipfile.ZipFile(p) as z:a=z.read('mesh1.mphbin')
    i=a.index('tet'.encode('utf-32le'))
    nv,nel=struct.unpack_from('<II',a,i+12)
    assert nv==4 and all(t.encode('utf-32le') not in a for t in ['pyr','prism','hex'])
    return hashlib.sha256(a).hexdigest(),nel
old=mesh(Path('jobs/S02_halo/result.mph'))
print('baseline mesh',old)
def history(p):
    rows=read(p/'history.csv')
    return {k:[float(r[k]) for r in rows] for k in rows[0]}
def integral(t,y):
    return sum((b-a)*(x+z)/2 for a,b,x,z in zip(t,t[1:],y,y[1:]))
def ip(t,x,y):
    j=bisect.bisect_left(x,t)
    if j==0:return y[0]
    if j==len(x):return y[-1]
    return y[j-1]+(t-x[j-1])*(y[j]-y[j-1])/(x[j]-x[j-1])
def compare(a,b,k):
    t=sorted(t for t in set(a['TIMES']+b['TIMES']) if t<=min(a['TIMES'][-1],b['TIMES'][-1]))
    err=[ip(x,a['TIMES'],a[k])-ip(x,b['TIMES'],b[k]) for x in t]
    return max(map(abs,err)),integral(t,list(map(abs,err)))/t[-1],err[-1]
def crossing(d,k,v):
    t=d['TIMES'];y=d[k]
    for i in range(1,len(t)):
        if y[i-1]<v<=y[i]:return 1000*(t[i-1]+(t[i]-t[i-1])*(v-y[i-1])/(y[i]-y[i-1]))
    return 'NA'
alljobs=[];heat=[];peak=[];reopened=[];hist={};entries=[]
for p in sorted(Path('jobs').glob('R02_*')):
    j=p.name;q=base/j
    if not (p/'state.json').exists():continue
    st=json.loads((p/'state.json').read_text())
    if j=='R02_A02_cold_read' and (p/'state.tmp').exists():st=json.loads((p/'state.tmp').read_text())
    if st['state'] not in ('needs_validation','failed','missing_mph','error'):continue
    src=sha(p/'Build.java'); assert src==st['sha256']==(p/'submitted.sha256').read_text().strip()
    log=(p/'batch.log').read_text(errors='replace') if (p/'batch.log').exists() else ''
    def val(pattern):
        a=re.findall(pattern,log,re.M);return a[-1] if a else ''
    mph=p/'result.mph'
    h,n=mesh(mph) if mph.exists() else ('',0)
    if val('^单元数：(\\d+)') and h:assert int(val('^单元数：(\\d+)'))==n
    out=[l.split() for l in log.splitlines() if re.match(r'^\s*\d+\s+\S+\s+\S+\s+out\s+',l)]
    if out:print(j,'last',out[-1][:10])
    r=json.loads((q/'report.json').read_text()) if (q/'report.json').exists() else {}
    alljobs.append(dict(job=j,status=r.get('status',st['state']),flags='|'.join(r.get('flags',[st.get('error','')])),source=src,mph=sha(mph) if mph.exists() else '',mesh=h,tets=n,same_mesh=h==old[0],dof=val('自由度数：(\\d+)'),quality=val('最小单元质量：([0-9.]+)'),solve_s=val('求解时间：([0-9.]+) s'),batch_s=val('总时间: ([0-9.]+) s'),Tfail=out[-1][8] if out else '',NLfail=out[-1][9] if out else '',batch_sha=sha(p/'batch.log') if log else '',console_sha=sha(p/'console.log')))
    if not r:continue
    assert '6.3.0.290' in log
    if j.endswith('_read'):
        for f in ['probe_history.csv','extrema.csv','history.csv']:
            a,b=read(base/j[:-5].replace('A02r_', 'A02_')/f),read(q/f)
            assert len(a)==len(b)
            delta={}
            for x,y in zip(a,b):
                for k in x:
                    if x[k]==y[k]:continue
                    delta[k]=max(delta.get(k,0),abs(float(x[k])-float(y[k])))
            reopened.append(dict(job=j,file=f,count=len(a),max_diffs=json.dumps(delta),byte_equal=sha(base/j[:-5].replace('A02r_', 'A02_')/f)==sha(q/f)))
        continue
    d=history(q);hist[j]=d;t=d['TIMES'];dt=[b-a for a,b in zip(t,t[1:])]
    z={k:r.get(k) for k in 'job samples max_dt_s Pmin_W Pmax_W Ein_J net_nonlaser_J deltaE_J residual_J relative correction_J end_mm3 target_mm3 added_to_physical_dissipation'.split()}
    z.update(median_dt_s=sorted(dt)[len(dt)//2],above250us=sum(a>.000250001 for a in dt),cross1708_ms=crossing(d,'MaxdomSS',1708),cross1675_ms=crossing(d,'MaxdomSS',1675))
    for m in ['domSS','domA']:
        for k in ['diff','phys']:
            a=d.get(k+m);z[k+m+'_JK']=integral(t,a) if a else None
        v=z['phys'+m+'_JK'];z['ratio_'+m]=z['diff'+m+'_JK']/v if v and v>1e-12 else None
    heat.append(z)
    for k in ['MindomSS','MindomA','MinrawA','MaxdomSS','MaxdomA','MaxrawA']:
        a=[x for x in read(q/'extrema.csv') if x['tag']==k]
        val0=r[k][0];row=a[d[k].index(val0)]
        peak.append(dict(job=j,**row))
    for i in range(6):
        k='entry'+str(i);x=d[k]
        entries.append(dict(job=j,point=k,min_K=min(x),max_K=max(x),peak_ms=t[x.index(max(x))]*1000,end_K=x[-1],at096ms=ip(.00096,t,x),at256ms=ip(.00256,t,x)))
save('ledger',alljobs);save('heat',heat);save('peaks',peak);save('reopen',reopened);save('entries',entries)
aligned=[]
for j,d in hist.items():
    for key in ['time','local','cold','zero','onset']:
        other=('R02_A02_' if j.startswith('R02_A02_') and key=='local' and j!='R02_A02_local' else 'R02_A01_')+key
        if other not in hist or other==j:continue
        if ('cold' in j)!=(key=='cold') or ('zero' in j)!=(key=='zero'):continue
        for k in ['entry'+str(i) for i in range(6)]+['MaxdomSS','MaxdomA','MinrawA']:
            mx,ma,end=compare(d,hist[other],k)
            aligned.append(dict(job=j,reference=other,quantity=k,max_abs_K=mx,time_mean_abs_K=ma,end_diff_K=end))
save('aligned',aligned)


