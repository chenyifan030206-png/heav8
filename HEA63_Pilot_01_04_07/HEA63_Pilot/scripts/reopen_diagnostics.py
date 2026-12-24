from pathlib import Path
import csv,json,sys
root=Path(__file__).resolve().parents[1]
for block in (root/'jobs/S02_archive/console.log').read_text().split('REOPEN ')[1:]:
    job,_,log=block.partition('\n')
    out=root/'qa'/job
    lines=log.splitlines()
    raw={k:json.loads(v) for k,v in [l.split(' ',1) for l in lines if ' [' in l]}
    pts=[l[6:] for l in lines if l.startswith('PROBE ')]
    cut=[l[4:] for l in lines if l.startswith('CUT ')]
    assert len(cut)==321*51 and len(pts)==15*len(raw['TIMES'])
    for name,rows in [('probe_history',pts),('section_peak',cut)]:
        (out/(name+'.csv')).write_text((root/'templates'/(name+'.csv')).read_text().strip()+'\n'+'\n'.join(rows)+'\n')
    pk=max(float(l.split(',')[-1]) for l in cut)
    assert pk<1675
    (out/'fusion_profile_diagnostic.csv').write_text('y_mm,d1708_mm,d1675_mm,flag\n'+''.join(f'{i/10},NA,NA,no_crossing_in_short_window\n' for i in range(-60,61)))
    summary=json.loads((out/'summary.json').read_text())
    summary['central_peak_K']=pk
    if 'fixW' in raw:
        t=raw['TIMES']
        q=[sum(row) for row in zip(raw['fixW'],*[raw['loss'+str(j)] for j in range(6)])]
        loss=sum((b-a)*(x+y)/2 for a,b,x,y in zip(t,t[1:],q,q[1:]))
        summary['loss_J']=loss
        summary['relative']=abs(summary['deltaE_J']-summary['Ein_J']+loss)/summary['Ein_J']
    else:
        summary['zero_range_K']=[min(min(raw[k]) for k in raw if k.startswith('Min')),max(max(raw[k]) for k in raw if k.startswith('Max'))]
    with (out/'reopen.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(raw);w.writerows(zip(*raw.values()))
    (out/'reopen.json').write_text(json.dumps(summary,indent=2))
    print(job,summary.get('relative'),pk,summary.get('zero_range_K'))
