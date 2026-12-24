import sys,math
from audit import *
from meter import meter
from summarize import report
def regression():
    # Explicit in-memory parser fixtures only; no manufactured MPH, gate records or test logs.
    a=list(csv.DictReader((R/'inputs/A02_history.csv').open()))
    d={k:[float(z[k]) for z in a] for k in a[0]}
    for i in range(6):d['loss'+str(i)]=[a+b for a,b in zip(d['conv'+str(i)],d['rad'+str(i)])]
    for i in range(16):
        d['px'+str(i)]=d['entry0']
        d['gx'+str(i)]=[1.]*len(a)
    def fake():
        for k in 'build mesh solve audit sample save'.split():yield 'TIMER '+k+' 1'
        yield 'HX 0 0 0.06 0 0.0005'
        for k,v in d.items():yield k+' '+json.dumps(v)
        yield 'ENDHX 0'
    plan=dict(build='01',job='fixture',stage='io',windows=schedule('01','io',.0005,.12))
    s,_,_=reducer(fake(),plan)
    check(not s['flags'] and abs(s['residual_J']+.0185757973)<1e-7,'historical balance')
    d['MaxrawA'][10]=2901
    check('temperature' in reducer(fake(),plan)[0]['flags'],'must reject overshoot')
    print('PASS history replay & rejection, parser fixture only')
    for b in ['01','04','07']:
        for stage in 'io split skim entry travel middle line overlap layer turn full'.split():
            s,w=code(stage,b)
            check('hxLayer' in s and 'maxorder",1' in s and 'copySolution' in s and '@' not in s,'source')
            if stage=='full':
                check(abs(sum(y-x for x,y,k,_ in w if k>=0)-115.2)<1e-7,'on time')
                for x,y,k,_ in w:
                    if k>=0:
                        r=path(b)[k]
                        check(x>=float(r['start_s'])-1e-8 and y<=float(r['end_s'])+1e-8,'gate')
            if stage=='line':check(all(r[2]==0 for r in w) and w[-1][1]==4.8,'line')
    check(meter((R/'inputs/A03.java.in').read_text()).count('tickHX("')==10,'timers')
    print('PASS 33 schedules, energy and event bounds')
    runs={r['run']:r for r in report(R/'evidence')}
    for k in ('peakSS_K','peakA_K','rise2_proxy_K','rise3_proxy_K','residual_J','steps'):
        check(runs['all2/01'][k]==runs['noshare2'][k],'branch '+k)
    check((R/'evidence/all2/01/section.csv').read_bytes()==(R/'evidence/noshare2/section.csv').read_bytes(),'branch section')
    print('PASS',len(runs),'FV records and first-layer fork equivalence check')
if __name__=='__main__':regression()
