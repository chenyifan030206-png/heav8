from pathlib import Path
import csv,sys,json,math
root=Path(__file__).resolve().parents[1]
job=sys.argv[1]
out=root/'qa'/job
out.mkdir(exist_ok=True)
data={}
with (out/'probe_history.csv').open('w') as f:
    f.write((root/'templates/probe_history.csv').read_text())
    for l in (root/'jobs'/job/'console.log').read_text(errors='replace').splitlines():
        if l.startswith('PROBE '):f.write(l[6:]+'\n')
        if ' [' in l and not l.startswith(('SEL','SOLVER')):
            k,v=l.split(' ',1)
            if v.startswith('['):data[k]=json.loads(v)
t=data['TIMES']
assert all(b>a for a,b in zip(t,t[1:]))
assert all(len(a)==len(t) for a in data.values())
def trap(a):
    return sum((a[i]+a[i+1])*(t[i+1]-t[i])/2 for i in range(len(t)-1))
def sums(prefix):
    keys=[k for k in data if k.startswith(prefix)]
    assert keys
    return [sum(data[k][i] for k in keys) for i in range(len(t))]
with (out/'history.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(data);w.writerows(zip(*data.values()))
summary={'samples':len(t),'end_s':t[-1],'max_dt_s':max(b-a for a,b in zip(t,t[1:]))}
for k in data:
    if k.startswith(('Max','Min')):
        val=(min if k.startswith('Min') else max)(data[k])
        summary[k]=[val,t[data[k].index(val)]]
if 'active' in data:summary['end_mm3']=data['active'][-1]
if 'beam0' in data:
    p=sums('beam')
    summary.update(Pmin_W=min(p),Pmax_W=max(p),Ein_J=trap(p))
if 'steel' in data:
    de=sum(data[k][-1]-data[k][0] for k in ['stored','steel'])
    summary['deltaE_J']=de
    if all(k in data for k in ['feedW','fixW','conv5','rad5']):
        q=trap(data['feedW'])-trap(data['fixW'])-trap(sums('conv'))-trap(sums('rad'))
        summary.update(net_nonlaser_J=q,correction_J=trap(data['addW']),residual_J=de-trap(p)-q)
        if trap(p)>0:summary['relative']=abs(summary['residual_J'])/trap(p)
print(json.dumps(summary,indent=2))
(out/'summary.json').write_text(json.dumps(summary,indent=2))
