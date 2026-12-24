from pathlib import Path
import json,csv
root=Path(__file__).resolve().parents[1]
for block in (root/'jobs/S02_check/console.log').read_text().split('REOPEN ')[1:]:
    job,_,log=block.partition('\n')
    out=root/'qa'/job
    lines=log.splitlines()
    ts=json.loads(lines[0].split(' ',1)[1])
    cut=[l[4:] for l in lines if l.startswith('CUT ')]
    assert len(cut)==321*51
    pk=max(float(l.split(',')[-1]) for l in cut)
    assert pk<1675
    (out/'section_peak.csv').write_text('y_mm,z_mm,Tmax_K\n'+'\n'.join(cut)+'\n')
    (out/'fusion_profile_diagnostic.csv').write_text('y_mm,d1708_mm,d1675_mm,flag\n'+''.join(f'{i/10},NA,NA,no_crossing_in_short_window\n' for i in range(-60,61)))
    summary=json.loads((out/'summary.json').read_text())
    summary['central_peak_K']=pk
    for l in lines:
        if l.startswith('POS '):
            _,key,x=l.split(' ',2);a=json.loads(x)
            i=a[0].index(min(a[0]))
            assert abs(a[0][i]-summary[key][0])<1e-5
            summary[key+'_xyz_mm']=[r[i] for r in a[1:]]
            print(job,key,ts[i],[round(r[i],5) for r in a])
    (out/'reopen.json').write_text(json.dumps(summary,indent=2))
