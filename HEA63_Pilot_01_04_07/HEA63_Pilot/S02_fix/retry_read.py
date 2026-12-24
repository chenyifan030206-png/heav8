"""Retry only the failed A02 cold export. Map the reader output path, keep parent unchanged."""
import run,verify,build,sys,asyncio,json
from pathlib import Path
root=Path.cwd()
parent=build.jobid('cold','A02')
old=parent+'_read'
j='R02_A02r_cold_read'
class RetryPath:
    def __init__(self,path):self.path=path
    def __truediv__(self,k):
        if self.path==root and k in ('jobs','qa'):return RetryPath(root/k)
        return self.path/(k.replace(old,j) if k in (old,old+'.jsonl') else k)
code=build.reader('cold',parent).encode()
assert (root/'jobs'/old/'Build.java').read_bytes()==code
p=root/'jobs'/j
if len(sys.argv)==1:
    build.generate(RetryPath(root),'cold','A02',True)
    print(j,build.digest(code))
elif sys.argv[1]=='--execute':
    assert (p/'Build.java').read_bytes()==code and not (root/'qa'/j).exists()
    asyncio.run(run.submit(root,j,code))
    r=verify.audit(RetryPath(root),'cold','A02',True)
    r['job']=j
    (root/'qa'/j/'report.json').write_text(json.dumps(r,indent=2,allow_nan=False))
    print(json.dumps(r,indent=2))
    sys.exit(2 if r['flags'] else 0)
