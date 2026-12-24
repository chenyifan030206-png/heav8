"""Use measured stage times only for the same mesh and regime. No solver launched."""
import json,sys,csv,statistics
from pathlib import Path
r=Path(__file__).resolve().parents[1]
if len(sys.argv)==1:
    row=next(a for a in csv.DictReader((r/'inputs/ledger.csv').open(encoding='utf-8-sig')) if a['job']=='R02_A02_local')
    a=list(csv.DictReader((r/'inputs/A02_history.csv').open()))
    t=float(a[-1]['TIMES']);n=len(a)-1
    print('A02 historical only',n,'accepted steps',t/n,'mean seconds per step simulated')
    for k in ('solve_s','batch_s'):
        m=float(row[k])/t
        print(k,'line_h',4.8*m/3600,'one_laser_h',115.2*m/3600,'39_laser_days',39*115.2*m/86400)
    print('NOT a runtime prediction. Excludes 80s waiting and 60s final cooling.')
else:
    for j in sys.argv[1:]:
        p=Path('qa')/j
        s=json.loads((p/'summary.json').read_text());q=s['timers_s']
        print(j,'timing breakdown s',q)
        if not (p/'windows.csv').exists():continue
        rows=list(csv.DictReader((p/'windows.csv').open()))
        def rate(row):return int(row['steps'])/(float(row['end'])-float(row['start']))
        on=[rate(row) for row in rows if int(row['track'])>0];off=[rate(row) for row in rows if int(row['track'])==0]
        print('median step count / physical s on and off',statistics.median(on),statistics.median(off) if off else 'not measured')
        if s['t_s']<=4.8 and s['stage'] not in ('io','skim','split'):
            v=sum(q[k] for k in ['solve','audit','sample'])/s['t_s']
            print('same strip, same average cost only, 4.8 s extrapolated hours',(q['build']+q['mesh']+q['save']+v*4.8)/3600)
