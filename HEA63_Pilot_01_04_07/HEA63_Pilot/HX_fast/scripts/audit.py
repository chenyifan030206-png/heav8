"""Read-only diagnostic reduction. Endpoints belong to their own window; never bridge a jump."""
from generate import *
def check(ok,why):
    if not ok:raise ValueError(why)
def trap(t,a):return sum((r-l)*(x+y)*.5 for l,r,x,y in zip(t,t[1:],a,a[1:]))
def section_depth(pks,row,thr):
    v=[pks[row,k] for k in range(51)]
    if max(v)<thr:return 0.
    j=next((j for j,vv in enumerate(v) if vv<thr),None)
    if not j or any(vv>=thr for vv in v[j:]):return None
    return .1*(j-1+(v[j-1]-thr)/(v[j-1]-v[j]))
def reducer(lines,plan):
    rows=path(plan['build']);wins=plan['windows'];need_cut=plan['stage'] not in ['io','split','skim','entry']
    counters={};ticks={};pks={};tops={};report=[];prev=None;totIn=totLoss=0;maxjump=maxej=maxvj=0.
    actual=0;done=0;flags=[];opened=False;N=0
    tracking=['MaxrawA','MaxdomA','MaxdomSS','MinrawA','MindomA','MindomSS']+['px'+str(i) for i in range(16)]
    req=['TIMES','steel','stored','active','fixW','diffdomSS','diffdomA','physdomSS','physdomA']+['loss'+str(i) for i in range(6)]+['beam'+str(i) for i in range(4)]+tracking+['gx'+str(i) for i in range(16)]
    allmax={k:-1e30 for k in tracking};mins=1e30;Dh=Ph=0.
    def test(ok,msg):
        if not ok and msg not in flags:flags.append(msg)
    for line in lines:
        key,_,rest=line.strip().partition(' ')
        if key=='TIMER':
            label,v=rest.split();ticks[label]=ticks.get(label,0)+float(v)
        elif key=='HX':
            nums=list(map(float,rest.split()))
            check(not opened and done<len(wins) and nums==[done]+wins[done],'window header')
            start,end,tr,cap=wins[done];counters={};cuts=set();sampled=False;opened=True
        elif key=='SAMPLED':
            sampled=(rest=='8211')
        elif key=='CUT':
            i,k,v=rest.split();key2=int(i),int(k);v=float(v)
            check(opened and 0<=key2[0]<=160 and 0<=key2[1]<=50 and key2 not in cuts and 293.14<=v<=2900,'section')
            cuts.add(key2);pks[key2]=max(pks.get(key2,0),v)
        elif key=='TOP':
            l,m,v=rest.split();check(math.isfinite(float(v)) and 293.14<=float(v)<=2900,'top');tops[l+'_'+m]=float(v)-293.15
        elif key in req:
            check(opened and key not in counters,'series '+key);counters[key]=json.loads(rest)
        elif key=='ENDHX':
            check(opened and int(rest)==done and (not need_cut or (sampled and (done+1<len(wins) or len(cuts)==8211))),'window/section incomplete')
            d=counters;t=d['TIMES'];N+=len(t)-1
            check(len(t)>=2 and set(d)==set(req) and all(len(v)==len(t) and all(map(math.isfinite,v)) for v in d.values()),'incomplete arrays')
            check(abs(t[0]-start)<1e-8 and abs(t[-1]-end)<1e-8 and all(0<r-l<=cap+1e-9 for l,r in zip(t,t[1:])),'invalid steps')
            def total(names):return list(map(sum,zip(*(d[k] for k in names))))
            P=total(['beam'+str(i) for i in range(4)]);L=total(['fixW']+['loss'+str(i) for i in range(6)])
            E=total(['steel','stored']);V=d['active']
            if prev is None:
                E0=E[0];test(abs(E0)<.001 and abs(V[0])<1e-6,'initial')
            else:
                maxjump=max(maxjump,max(abs(d[k][0]-prev[k][-1]) for k in tracking))
                maxej=max(maxej,abs(E[0]-prev['steel'][-1]-prev['stored'][-1]));maxvj=max(maxvj,abs(V[0]-prev['active'][-1]))
            for k in tracking:
                test(min(d[k])>=293.14 and max(d[k])<=2900,'temperature');allmax[k]=max(allmax[k],max(d[k]));mins=min(mins,min(d[k]))
            test(all(-1e-7<=v<=1.0000001 for i in range(16) for v in d[f'gx{i}']),'gate range')
            test(all(b>=a-1e-5 for a,b in zip(V,V[1:])),'volume not monotone')
            test(max(abs(x-(576 if tr>=0 else 0)) for x in P)<=(5.76 if tr>=0 else 1e-7),'power')
            test(all(min(d['beam'+str(i)])>=-1e-7 for i in range(4)),'negative face power')
            if tr>=0:actual+=end-start
            if tr>=0 and abs(end-float(rows[tr]['end_s']))<1e-7:test(abs(V[-1]-20*actual)<=max(.01,.001*20*actual),'track volume')
            gain=trap(t,P);out=trap(t,L);totIn+=gain;totLoss+=out
            Dh+=trap(t,total(['diffdomSS','diffdomA']));Ph+=trap(t,total(['physdomSS','physdomA']))
            report.append(dict(window=done,start=start,end=end,track=tr+1,steps=len(t)-1,max_dt=max(b-a for a,b in zip(t,t[1:])),absorb_J=gain,loss_J=out,storage_J=E[-1]-E[0],residual_J=E[-1]-E[0]-gain+out,volume=V[-1],SS=max(d['MaxdomSS']),A=max(d['MaxdomA']),raw=max(d['MaxrawA'])))
            prev=d;done+=1;opened=False
    check(not opened and done==len(wins) and set(ticks)>={'build','mesh','audit','solve','sample','save'},'missing windows/timers')
    residual=E[-1]-E0-totIn+totLoss
    test(abs(totIn-576*actual)<=.01*576*actual and abs(residual)<=.02*totIn,'energy')
    test(maxjump<=.01 and maxej<=.001 and maxvj<=.0001,'restart jump')
    test(Dh>=-1e-7 and Ph>0,'dissipation')
    for l in (1,2):
        if end+1e-8>=float(rows[8 if l==1 else 20]['start_s']):
            test(all(f'{l}_{m}' in tops for m in [40,80]) and abs(tops[f'{l}_40']-tops[f'{l}_80'])<=1,'top samples')
    depths=[]
    if need_cut:
        for j in range(161):
            depths.append(dict(y_mm=(j-80)/10,d1708=section_depth(pks,j,1708),d1675=section_depth(pks,j,1675)))
        test(all(r['d1708']!=None and r['d1675']!=None for r in depths),'isolated melt or through plate')
    summary=dict(status='HOLD' if flags else 'REVIEW_ONLY',flags=flags,stage=plan['stage'],job=plan['job'],t_s=end,steps=N,timers_s=ticks,peak_K=allmax,min_K=mins,Ein_J=totIn,residual_J=residual,volume_mm3=V[-1],restart_max_K=maxjump,restart_J=maxej,restart_mm3=maxvj,graph_fraction=Dh/Ph if Ph>0 else None,rises_K=tops)
    return summary,report,depths
def audit(root,job):
    p=root/'jobs'/job;plan=json.loads((root/'qa'/(job+'_plan.json')).read_text());s=json.loads((p/'state.json').read_text())
    check(s['state']=='needs_validation' and sha((p/'Build.java').read_bytes())==plan['sha']==s['sha256'],'job evidence')
    check((p/'result.mph').stat().st_size>0 and '6.3.0.290' in (p/'batch.log').read_text(errors='replace'),'version/MPH')
    with (p/'console.log').open(errors='replace') as f:summary,windows,depths=reducer(f,plan)
    summary['mph_bytes']=(p/'result.mph').stat().st_size
    dest=root/'qa'/job;dest.mkdir()
    for rows,file in [(windows,'windows.csv'),(depths,'depths.csv')]:
        if rows:
            with (dest/file).open('x',newline='') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    (dest/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
    print(json.dumps(summary,indent=2));return summary
if __name__=='__main__':sys.exit(2 if audit(Path.cwd(),sys.argv[1])['flags'] else 0)
