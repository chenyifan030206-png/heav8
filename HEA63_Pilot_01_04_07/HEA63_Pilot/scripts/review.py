"""Read evidence, verify the three-build comparison, never submit another study."""
from pilot import *
import re
MET=('rise2_K','rise3_K','d_mm')
def verify(row):
    run=row['run_id'];out=ROOT/'exports'/run
    if not (out/'record.json').exists():return None
    rec=json.loads((out/'record.json').read_text(encoding='utf-8-sig'))
    job=rec['job']
    require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',job),'job id')
    z=ROOT/'jobs'/job
    meta=json.loads((ROOT/'qa'/'assembly'/(job+'.json')).read_text())
    require(all(meta.get(k)==v for k,v in row.items()) and meta['job']==job,'wrong assembly')
    require(rec['version'].startswith('6.3') and rec['status']=='PRIOR_ONLY','version/grade')
    require(rec['mesh']==row['mesh'] and rec['material_sha']==row['material_sha'],'material/mesh')
    require(rec['run_id']==run and rec['build']==row['build'] and rec['case']==row['case'],'IDs')
    for key in ['log_review','reopened','stage_gates','activations_checked','units_checked','material_readback','timing_checked','field_checks']:
        require(rec[key] is True,key)
    st=json.loads((z/'state.json').read_text())
    require(st['state']=='needs_validation' and st['sha256']==meta['java_sha']==sha(z/'Build.java'),'MCP evidence')
    require((z/'batch.log').stat().st_size>0 and (z/'result.mph').stat().st_size>0,'batch or mph')
    require(rec['mph_sha']==sha(z/'result.mph'),'MPH has changed')
    for k in ['probe_history','power_balance','section_peak','band_features','mesh_info']:
        f=out/(k+'.csv')
        require(f.stat().st_size and sha(f)==rec['files'][k],k)
    require((out/'review.md').stat().st_size>0,'review note')
    mesh=read(out/'mesh_info.csv')
    require(len(mesh)==1 and mesh[0]['mesh']==row['mesh'] and int(mesh[0]['dof'])>0,'mesh metadata')
    for k in ('dt_on_s','dt_wait_fast_s','dt_wait_s'):require(abs(float(mesh[0][k])-float(row[k]))<1.e-9,'wrong step setting')
    require(0<float(mesh[0]['core_mm'])<=dict(M1=.25,M2=.16)[row['mesh']] and 0<float(mesh[0]['interface_mm'])<=dict(M1=.125,M2=.08)[row['mesh']],'cell size')
    with (out/'probe_history.csv').open(encoding='utf-8-sig',newline='') as pf:
        ids=set()
        for line in csv.DictReader(pf):
            if line['T_K'] not in ('','NA') and float(line['g'])>=.99 and math.isfinite(float(line['T_K'])):
                ids.add(line['probe'])
            if len(ids)==15:break
        require(ids=={'P%02d'%j for j in range(1,16)},'probe coverage')
    bands=read(out/'band_features.csv')
    require(len(bands)==10 and {r['band'] for r in bands}=={'H%02d'%j for j in range(1,11)},'bands')
    require(all(math.isfinite(float(r['Tpeak_K'])) for r in bands),'band peaks')
    data=read(out/'power_balance.csv')
    t2=float(row['start2_s']);t3=float(row['start3_s'])
    active=[(0.,38.4),(t2,round(t2+38.4,6)),(t3,195.2)]
    def val(d,k):
        v=float(d[k]);require(math.isfinite(v),k+' not finite');return v
    times=[val(x,'t_s') for x in data];tm=[round(x,7) for x in times]
    require(len(set(tm))==len(times) and tm[0]==0 and tm[-1]>=255.2 and all(r in tm for a in active for r in a),'timeline')
    require(all(round(float(r['start_s']),7) in tm and round(float(r['end_s']),7) in tm for r in tracks(row['build'])),'missing track times')
    m={k:val(data[tm.index(t)],'mean_top_K')-293.15 for k,t in zip(MET,[t2,t3])}
    require(all(v>-0.2 and v<2607 for v in m.values()),'preheat range')
    absorbed=loss=feed=peak=0.;peakerr=0.
    for d in data:
        require(293.14<=val(d,'Tmin_active_K')<=val(d,'Tmax_active_K')<=2900,'temperature outside table')
        peak=max(peak,val(d,'Tmax_active_K'))
    for a,b,t,u in zip(data,data[1:],times,times[1:]):
        dt=u-t;mid=(u+t)/2
        on=any(lo<=mid<hi for lo,hi in active)
        lim='dt_on_s' if on else 'dt_wait_fast_s' if any(0<=mid-hi<1 for _,hi in active) else 'dt_wait_s'
        require(0<dt<=float(row[lim])*1.001+1e-7,'step gap '+str(t))
        pl=val(a,'Pabs_right_W');pr=val(b,'Pabs_left_W')
        for y in (pl,pr):
            if on:peakerr=max(peakerr,abs(y/576-1))
            else:require(abs(y)<1.e-5,'power in dwell')
        absorbed+=dt*(pl+pr)/2
        loss+=dt*sum(val(s,k) for s in (a,b) for k in ('Pconv_W','Prad_W','Pfix_W'))/2
        feed+=dt*(val(a,'Pfeed_W')+val(b,'Pfeed_W'))/2
    energy=abs(val(data[-1],'E_J')-val(data[0],'E_J')-absorbed-feed+loss)/max(1,absorbed)
    require(peakerr<=.01 and abs(absorbed/66355.2-1)<=.01 and energy<=.03,'power/energy')
    require(abs(val(data[-1],'Vactive_mm3')/2304-1)<=.01,'wrong deposition volume')
    prof={}
    for r in read(out/'section_peak.csv'):
        y=val(r,'y_mm');z0=val(r,'z_mm')
        if -6.000001<=y<=6.000001 and -5.000001<=z0<=1.e-8:
            temp=val(r,'Tmax_K');require(293.14<=temp<=2900,'section range')
            prof.setdefault(y,[]).append((-z0,temp))
    Y=sorted(prof);require(Y and abs(Y[0]+6)<1e-6 and abs(Y[-1]-6)<1e-6 and max(v-u for u,v in zip(Y,Y[1:]))<.10001,'Y grid')
    fusion=[]
    for y in Y:
        vv=sorted(prof[y]);require(abs(vv[0][0])<1e-6 and abs(vv[-1][0]-5)<1e-6 and all(0<q[0]-p[0]<.10001 for p,q in zip(vv,vv[1:])),'Z grid')
        def depth(threshold):
            j=next((j for j,(_,temp) in enumerate(vv) if temp<threshold),None)
            require(j is not None and all(temp<threshold for _,temp in vv[j:]),'through or isolated hot spot')
            if j==0:return 0.
            a,b=vv[j-1];c,d=vv[j];return a+(c-a)*(b-threshold)/(b-d)
        fusion.append(dict(y_mm=y,d_mm=depth(1708.),d_solidus_mm=depth(1675.)))
    write(out/'fusion_profile.csv',fusion)
    for k in ['d_mm','d_solidus_mm']:
        m[k]=sum((a[k]+b[k])*(b['y_mm']-a['y_mm'])/2 for a,b in zip(fusion,fusion[1:]))/12
    require(m['d_mm']>0,'no liquidus crossing')
    m.update(run_id=run,job=job,case=row['case'],build=row['build'],variant=row['variant'],dmax=max(i['d_mm'] for i in fusion),Tmax_K=peak,Eabs_J=absorbed,balance_error=energy,peak_power_error=peakerr,template_sha=meta['template_sha'])
    return m
def decide(good,bad):
    if bad:return 'REPAIR',[],[],['存在未通过的运行，请查 issues.json']
    if not good:return 'NOT_RUN',[],[],['尚无通过核验的真实输出']
    if len({x['template_sha'] for x in good})!=1:return 'REPAIR',[],[],['模型模板不一致，请统一后重算受影响任务']
    D={(r['case'],r['build'],r['variant']):r for r in good}
    checks=[];effects=[];problems=[]
    def ref(b,v='base',k='nominal'):return D[k,b,v]
    if len({(b,v) for c,b,v in D if c=='nominal'})<9:return 'CONTINUE_NOMINAL',[],[],[]
    for b in BUILDS:
        for v in ('mesh','half'):
            m=ref(b);d=ref(b,v)
            test={k:abs(m[k]-d[k]) for k in MET}
            ok=test['d_mm']<=.05 and (m['d_mm']<.1 or test['d_mm']<=.05*m['d_mm']) and max(test[k] for k in MET[:2])<=10
            checks.append(dict(build=b,variant=v,**test,passed=ok))
            if not ok:problems.append(b+' '+v+' 未收敛')
    if problems:return 'REFINE',checks,[],problems
    # Conservative sum of per-build maximum mesh/time changes, applied to scenario screening.
    for key in MET:
        for left,right in [('04','07'),('04','01'),('01','07')]:
            denom=sum(max(abs(ref(b,v)[key]-ref(b)[key]) for v in ('mesh','half')) for b in (left,right))
            base=ref(right)[key]-ref(left)[key]
            for case in MATS:
                if any((case,b,'base') not in D for b in (left,right)):continue
                value=ref(right,k=case)[key]-ref(left,k=case)[key]
                ok=abs(value)>max(3*denom,1e-7) and value*base>0
                effects.append(dict(metric=key,contrast=right+'-'+left,case=case,value=value,numerical_proxy=denom,resolved=ok))
                if key!='d_mm' and not ok:problems.append(key+' '+right+'-'+left+' '+case+' 顺序不稳或信号过小')
    if len(D)<39:return 'CONTINUE_MATERIALS',checks,effects,problems
    return ('HOLD' if problems else 'CANDIDATE_ONLY'),checks,effects,problems
def main():
    folder=ROOT/'reports';folder.mkdir(exist_ok=True)
    import subprocess
    for name in ['status.md','issues.json','verified.csv','convergence.csv','contrasts.csv']:
        (folder/name).unlink(missing_ok=True)
    subprocess.run([sys.executable,str(ROOT/'scripts'/'pilot.py')],check=True)
    good=[];bad={};missing=[]
    for r in tasks().values():
        try:
            z=verify(r)
            if z is None:missing.append(r['run_id'])
            else:good.append(z)
        except Exception as e:bad[r['run_id']]=str(e)
    status,checks,effects,notes=decide(good,bad)
    for name,rows in [('verified',good),('convergence',checks),('contrasts',effects)]:
        if rows:write(folder/(name+'.csv'),rows)
    (folder/'issues.json').write_text(json.dumps(dict(status=status,failures=bad,pending=missing,notes=notes),ensure_ascii=False,indent=2),encoding='utf8')
    msg=f'# 首轮核查 · {status}\n\n通过 {len(good)}/39，失败 {len(bad)}，待补 {len(missing)}。\n\n'
    msg+='本程序只作数值与一致性筛查。材料扰动点沿用名义数值误差估计，需复算最敏感点。未验证绝对温度、硬度改善或最优顺序。禁止自动扩展。\n'
    (folder/'status.md').write_text(msg,encoding='utf-8');print(status,len(good),len(bad),len(missing))
    if bad or status in ('REFINE','REPAIR'):sys.exit(2)
if __name__=='__main__':main()
