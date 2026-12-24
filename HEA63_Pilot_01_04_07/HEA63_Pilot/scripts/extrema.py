import json,csv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
lines=(root/'jobs/S02_locate/console.log').read_text().splitlines()
ts=json.loads(lines[0].split(' ',1)[1])
with (root/'qa/S02_ref1/extrema.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['kind','t_s','T_K','x_mm','y_mm','z_mm'])
    for line in lines[1:]:
        if line.startswith('POS '):
            _,tag,x=line.split(' ',2);a=json.loads(x)
            if len(a)==len(ts):a=list(zip(*a))
            assert len(a)==4 and len(a[0])==len(ts)
            k=(min if tag.startswith('Min') else max)(range(len(ts)),key=lambda i:a[0][i])
            print(tag,ts[k],[row[k] for row in a])
            for i,t in enumerate(ts):w.writerow([tag,t,*[row[i] for row in a]])
        if line.startswith('THRESH '):
            _,frac,x=line.split(' ',2);a=json.loads(x)
            print(frac,min(a),ts[a.index(min(a))])
