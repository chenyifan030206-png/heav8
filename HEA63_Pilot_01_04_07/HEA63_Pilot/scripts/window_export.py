"""Read raw segmented console evidence. Never seal, approve or submit a job."""
from pathlib import Path
import csv,sys,json,math,re,itertools
from thermal_features import thermal_features
root=Path(__file__).resolve().parents[1]
job=sys.argv[1]
src=root/'jobs'/job
out=root/'qa'/job
out.mkdir(exist_ok=True)
def table(name,rows):
    with (out/(name+'.csv')).open('w',newline='') as f:
        f.write((root/'templates'/(name+'.csv')).read_text().strip()+'\n')
        csv.writer(f).writerows(rows)
def chunks():
    current=[]
    for line in (src/'console.log').open(errors='replace'):
        if line.startswith('WINDOW '):
            if current:yield current
            current=[line]
        elif current:current.append(line)
    if current:yield current
cuts={};times=[];history={};power=[];probe=[];jumps=[];dof=None
for i,window in enumerate(chunks()):
    _,idx,t0,t1,cap=window[0].split()
    assert i==int(idx)
    raw={};pts=[];top={};lines={}
    for line in window[1:]:
        tag,_,s=line.strip().partition(' ')
        if tag=='CUT':
            plane,x,z,val=map(float,s.split(','))
            assert math.isfinite(val)
            key=int(plane),x,z
            cuts[key]=max(cuts.get(key,-math.inf),val)
        elif tag=='PROBE':pts.append(s.split(','))
        elif tag=='TOP':
            layer,n,value=s.split();top[int(n)]=float(value)
        elif tag=='LINE':
            y,z,arr=s.split(' ',2);lines[int(y),int(z)]=json.loads(arr)
        elif s.startswith('[') and tag!='SOLVER':raw[tag]=json.loads(s)
    ts=raw['TIMES']
    assert len(pts)==len(ts)*15 and abs(ts[0]-float(t0))<1e-8 and abs(ts[-1]-float(t1))<1e-8
    if i:
        assert abs(ts[0]-times[-1])<1e-8
        jumps.append(dict(time=ts[0],**{k:raw[k][0]-prev[k][-1] for k in ('steel','stored','active','MaxdomSS','MindomSS','MaxdomA','MindomA')}))
    prev=raw
    for k,t in enumerate(ts):
        def get(key):return raw[key][k]
        def total(prefix,n):return sum(get(prefix+str(j)) for j in range(n))
        laser=total('beam',4)
        if i and k==0:
            power[-1][2]=laser
            continue
        if times:assert t>times[-1]
        times.append(t)
        mean=top.get(80,'') if k==len(ts)-1 else ''
        power.append([t,laser if t>0 else 0,laser,total('conv',6),total('rad',6),get('fixW'),get('feedW'),get('steel')+get('stored'),get('active'),min(get('MindomSS'),get('MindomA')),max(get('MaxdomSS'),get('MaxdomA')),mean])
        probe.extend(pts[k*15:k*15+15])
        for key,arr in lines.items():history.setdefault(key,[]).append(arr[k])
assert times and times[0]==0
table('power_balance',power);table('probe_history',probe)
(out/'restart_jumps.json').write_text(json.dumps(jumps,indent=2))
print('samples',len(times),'end',times[-1],'jumps',len(jumps))
for plane in range(1,5):
    rows=[[x,z,v] for (p,x,z),v in sorted(cuts.items()) if p==plane]
    if not rows:continue
    if plane==1:table('section_peak',rows)
    else:
        with (out/f'C0{plane}.csv').open('w',newline='') as f:
            f.write(('x' if plane==2 else 'y')+'_mm,z_mm,Tmax_K\n')
            csv.writer(f).writerows(rows)
if times[-1]<255.2:sys.exit('Short diagnostic. No full-run features.')
if any(r[9]<293.14 or r[10]>2900 for r in power):sys.exit('Temperature out of bounds')
meta=json.loads((root/'qa/assembly'/(job+'.json')).read_text())
case=meta['case']
cases={row['case']:row for row in csv.DictReader((root/'materials/A/audit/cases.csv').open())}
tracks=[r for r in csv.DictReader((root/'inputs/tracks.csv').open()) if int(r['build'])==int(meta['build'])]
def birth(y,z,t):
    if z<=0:return 1.
    layer=min(3,1+int(z/2));track=7 if layer==2 else 1+int((y+8)/2)
    r=next(r for r in tracks if int(r['layer'])==layer and int(r['track'])==track)
    tb=float(r['start_s'])+math.hypot(float(r['x0']),float(r['y0'])-y)/5 if layer==2 else float(r['start_s'])+2.4
    if layer==2:tb=float(r['start_s'])+abs(float(r['y0'])-y)/5
    u=min(1,max(0,(t-tb+.04)/.08));return u*u*(3-2*u)
def bands(which):
    c=cases[which];result=[]
    for y in [1,0]:
        col=[cuts[1,y,-j/10] for j in range(51)]
        n=next((i for i,v in enumerate(col) if v<1708),51)
        if n==51 or any(v>=1708 for v in col[n:]):raise ValueError('penetration or isolated hot spot')
        d=0 if n==0 else (n-1+(col[n-1]-1708)/(col[n-1]-col[n]))/10
        for xi in [.1,.3,.5,.7,.9]:
            z=6-xi*(6+d);u=(z+5)*10;j=math.floor(u);f=u-j
            temp=[a*(1-f)+b*f for a,b in zip(history[y*10,j],history[y*10,j+1])]
            assert len(temp)==len(times)
            feat=thermal_features(times,temp,[birth(y,z,t) for t in times],float(c['T01_K']),float(c['T99_K']))
            result.append(['H%02d'%(len(result)+1),0,y,z,xi,feat['Tpeak_K'],feat['remelts'],feat['last_cooling_Ks']])
    return result
table('band_features',bands(case))
(out/'fixed_threshold.json').write_text(json.dumps(bands('nominal')))

