"""Compare numerical diagnostic windows; no surrogate can enter this comparison."""
import csv,json,sys
from pathlib import Path
def compare(a,b):
    def fetch(j):
        d=Path('qa')/j
        s=json.loads((d/'summary.json').read_text());p=d/'depths.csv'
        if s['stage']=='meter':s.update(t_s=.06,volume_mm3=s['end_mm3'],rises_K={})
        return s,list(csv.DictReader(p.open())) if p.exists() else []
    x,px=fetch(a);y,py=fetch(b)
    if x['t_s']!=y['t_s']:raise ValueError('same duration required')
    ratio=lambda key:sum(x['timers_s'].values())/sum(y['timers_s'].values()) if key=='all' else x['timers_s'][key]/y['timers_s'][key]
    flags=x['flags']+y['flags']
    def warn(cond,why):
        if cond:flags.append(why)
    dif={}
    for key in ('MaxdomSS','MaxdomA','MaxrawA'):
        q=x['peak_K'][key];dif[key]=y['peak_K'][key]-q
        warn(abs(dif[key])>.01*max(1,q-293.15),key)
        if key=='MaxdomSS':
            for lim in (1675,1708):warn((q>=lim)!=(q+dif[key]>=lim),'threshold '+str(lim))
    for k,v in x['rises_K'].items():
        dif['rise'+k]=y['rises_K'][k]-v
        warn(abs(dif['rise'+k])>10,'rise'+k)
    if px and py:
        for key in ['d1708','d1675']:
            d1=[float(t[key]) for t in px];d2=[float(t[key]) for t in py]
            dif[key+'_maxpoint_mm']=max(abs(v-w) for v,w in zip(d1,d2))
            warn(dif[key+'_maxpoint_mm']>.05,key+' pointwise')
            for val1,val2 in [(max(d1),max(d2)),(sum(d1[21:140]+[.5*(d1[20]+d1[140])])/120,sum(d2[21:140]+[.5*(d2[20]+d2[140])])/120)]:
                warn(abs(val1-val2)>.05 or (val1>=.1 and abs(val1-val2)>.05*val1),key+' max or mean')
                warn((val1>0)!=(val2>0),key+' crossing changed')
    else:warn(x['t_s']>=2.4,'missing section')
    return dict(reference=a,candidate=b,solve_ratio=ratio('solve'),timed_phases_ratio=ratio('all'),steps=[x['steps'],y['steps']],differences=dif,flags=flags,status='HOLD' if flags else 'MANUAL_REVIEW')
if __name__=='__main__':
    r=compare(sys.argv[1],sys.argv[2]);print(json.dumps(r,indent=2));sys.exit(2 if r['flags'] else 0)
