from pathlib import Path
import csv,hashlib,json,re
root=Path(__file__).resolve().parents[1]
def sha(f):
    if not f.is_file():return ''
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
with (root/'qa/receipts.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow('job,bridge_state,java_sha256,mph_sha256,batch_sha256,console_sha256,folder_bytes,dof,solve_s,batch_s,peak_memory_log_MB'.split(','))
    for p in sorted((root/'jobs').iterdir()):
        if not (p/'state.json').exists():continue
        st=json.loads((p/'state.json').read_text())
        src=sha(p/'Build.java')
        assert st['sha256']==src==(p/'submitted.sha256').read_text().strip()
        if st['state'] in ['batch','compile','queued']:continue
        log=p/'batch.log'
        s=log.read_text(errors='replace') if log.exists() else ''
        def values(pattern):return '|'.join(re.findall(pattern,s))
        peak=max(map(int,re.findall(r'Memory: (\d+)/',s)),default='')
        w.writerow([p.name,st['state'],src,sha(p/'result.mph'),sha(log),sha(p/'console.log'),sum(x.stat().st_size for x in p.iterdir() if x.is_file()),values('求解的自由度数：(\\d+)'),values('求解时间：([0-9.]+) s'),values('总时间: ([0-9.]+) s'),peak])
