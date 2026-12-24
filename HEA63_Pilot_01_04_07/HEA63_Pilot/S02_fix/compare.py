"""Review a single prefix only. Never launches simulations."""
import sys,json,csv
from build import *
def compare(run,root):
    reports={};notes=[]
    def hold(x):notes.append(x)
    for c in CASES:
        j=jobid(c,run)
        d=root/'qa'/j/'report.json'
        if not d.is_file():continue
        r=json.loads(d.read_text())
        if r['source']!=digest(model(c).encode()):hold(c+' changed generator')
        reports[c]=r
    for c in 'order time local half band fine zero cold coldhalf delta narrow wide'.split():
        if c not in reports:hold(c+' absent')
        elif c not in ('order','time') and reports[c]['flags']:hold(c+' rejected')
    for c in ['local','half','cold','zero']:
        j=jobid(c,run);p=root/'qa'/(j+'_read')/'report.json'
        if not p.is_file() or json.loads(p.read_text())['flags']:hold(c+' readback required')
    for c,r in reports.items():
        print(c,r['status'],*[round(r[k][0],5) for k in ('MindomSS','MindomA','MinrawA','MaxdomSS','MaxdomA','MaxrawA')],r.get('relative',r['residual_J']))
    if 'local' in reports:
        b=reports['local']
        for c in ('time','half','fine','band','delta','narrow','wide','full'):
            if c not in reports:continue
            for k in ['MaxdomSS','MaxdomA','MaxrawA']:
                a=reports[c][k][0];v=b[k][0]
                print(c,k,'vs local K',round(a-v,5),'fraction of local rise',round(abs(a-v)/max(v-293.15,1),6))
                if c=='full':continue
                if abs(a-v)>(.01 if c in ('half','band','time') else .03)*max(v-293.15,1):hold(c+' '+k+' peak shift')
                if k=='MaxdomSS' and ((a>=1708)!=(v>=1708) or (a>=1675)!=(v>=1675)):hold(c+' changed steel threshold crossing')
        if 'half' in reports and reports['half']['max_dt_s']>.75*b['max_dt_s']:hold('time cap ineffective, halve actual step')
        if 'cold' in reports and 'coldhalf' in reports and abs(reports['coldhalf']['residual_J']-reports['cold']['residual_J'])>.01:hold('cold energy not stable')
    print(json.dumps(dict(status='HOLD' if notes else 'MANUAL_REVIEW_REQUIRED',notes=notes,formal_queue=False),indent=2))
    return notes
if __name__=='__main__':sys.exit(2 if compare(sys.argv[1],Path.cwd()) else 0)
