from pathlib import Path
import json,csv,hashlib
d=Path(__file__).parent
with (d/'performance.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow('task monotonic_s GNU_time_s user_s system_s peak_RSS_KiB disk_bytes'.split())
 for l in (d/'timing.jsonl').read_text().splitlines():
    k,t,a,_=json.loads(l);sub=d/'fv_runs'/k
    size=sum(x.stat().st_size for x in sub.rglob('*') if x.is_file()) if sub.exists() else (d/'fv_runs/fv').stat().st_size
    w.writerow([k,t,*a.split(',')[:4],size])
with (d/'offline_java.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow('draft stage windows end_s sha256 javac_s status'.split())
 for p in sorted((d/'drafts').glob('*/plan.json')):
    m=json.loads(p.read_text());assert not m['returncode'] and m['sha']==hashlib.sha256((p.parent/'Build.java').read_bytes()).hexdigest()
    w.writerow([p.parent.name,m['stage'],len(m['windows']),m['windows'][-1][1],m['sha'],m['javac_s'],m['status']])
