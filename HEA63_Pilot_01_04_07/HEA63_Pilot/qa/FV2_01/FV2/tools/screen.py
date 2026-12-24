"""Sequential exploratory run. Never creates hardness labels or edits COMSOL."""
from pathlib import Path
import csv,json,sys,subprocess as sp,math
exe,plan,out=[Path(p).resolve() for p in sys.argv[1:]]
out.mkdir(parents=True)
seen=set()
fields='P v t12 t23 hfix n'.split()
with plan.open(encoding='utf-8-sig') as f, (out/'screen.csv').open('x',newline='') as stream:
    writer=csv.writer(stream);writer.writerow(['id',*fields,'rise2_K','rise3_K','U2_J','U3_J','source','grade'])
    for i,r in enumerate(csv.DictReader(f),1):
        p,v,a,b,h,n=[float(r[k]) for k in fields]
        name=r['id']
        if not (name.replace('_','').isalnum() and name not in seen and n in [2,3,4]):raise ValueError(r)
        seen.add(name)
        if not all(math.isfinite(x) and x>0 for x in (p,v,a,b,h)):raise ValueError(r)
        d=out/f'row{i:04d}'
        cmd=[exe,'full',int(n),{2:.006,3:.004,4:.002}[n],'01',p,v,.4,d,a,b,h]
        sp.run(list(map(str,cmd)),check=True)
        q=json.loads((d/'result.json').read_text())
        with (d/'segments.csv').open() as t:rows={x['segment']:x for x in csv.DictReader(t)}
        if (abs(q['t_s']-576/v-a-b-60)>1e-6 or abs(q['volume_mm3']-2304)>1e-6 or abs(q['Ein_J']-.32*p*576/v)>1e-4 or abs(q['residual_J'])>1e-4 or q['min_K']<293.14 or len(rows)!=31 or abs(float(rows['wait2']['t_s'])-192/v-a)>1e-6 or abs(float(rows['wait3']['t_s'])-384/v-a-b)>1e-6):raise ValueError('integrity failure')
        writer.writerow([name,p,v,a,b,h,int(n),q['rise2_proxy_K'],q['rise3_proxy_K'],rows['wait2']['U_J'],rows['wait3']['U_J'],d.name,q['grade']])
        stream.flush()
