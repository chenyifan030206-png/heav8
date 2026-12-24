"""Local STDIO MCP adapter for trusted COMSOL 6.3 Java model files.
Not a sandbox. Review Build.java before authorizing submit, which executes Java.
One outstanding run per running bridge; one bridge per project.
"""
from pathlib import Path
from mcp.server.fastmcp import FastMCP
import hashlib, os, re, shutil, subprocess, sys, threading, json, time
BASE=Path(__file__).resolve().parent
JOBS=BASE/'jobs'
mcp=FastMCP('hea63')
lock=threading.Lock()
def binaries():
    home=Path(os.environ.get("COMSOL63_HOME",r"C:\Program Files\COMSOL\COMSOL63\Multiphysics" if os.name=="nt" else "/usr/local/comsol63/multiphysics"))
    if os.name=='nt':
        return [[str(home/'bin'/'win64'/('comsol'+x+'.exe'))] for x in ('compile','batch')]
    return [[str(home/'bin'/'comsol'),x] for x in ('compile','batch')]
def directory(job):
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',job): raise ValueError("invalid job id")
    p=JOBS/job
    if not p.is_dir() or p.resolve()!=p or p.is_symlink(): raise ValueError("create a fresh local jobs/ID folder")
    return p
def source(p):
    f=p/'Build.java'
    if not f.is_file() or f.resolve()!=f: raise ValueError("missing regular Build.java")
    return f.read_bytes()
def save(p,state,**kw):
    f=p/'state.tmp'
    f.write_text(json.dumps(dict(state=state,epoch=time.time(),**kw)),encoding='utf8')
    f.replace(p/'state.json')
def tail(f):
    if not f.is_file() or f.resolve()!=f: return ''
    with f.open('rb') as h:
        h.seek(max(0,f.stat().st_size-2400))
        return h.read().decode('utf8','replace')
@mcp.tool()
def preflight()->dict:
    """Show configured executables only. This checks paths, not version or licensing."""
    a,b=binaries()
    return dict(project=str(BASE),compiler=a,batch=b,found=all(Path(x[0]).is_file() for x in (a,b)),busy=lock.locked(),free_GiB=round(shutil.disk_usage(BASE).free/2**30,2))
@mcp.tool()
def inspect_job(job:str)->dict:
    """Get hash for a reviewed, trusted Java model in jobs/ID and check status."""
    p=directory(job)
    return dict(job=job,sha256=hashlib.sha256(source(p)).hexdigest(),files=sorted(q.name for q in p.iterdir())[:64],state=tail(p/'state.json'))
def work(p,sha):
    try:
        a,b=binaries()
        with (p/'console.log').open('xb') as log:
            for phase,cmd in [('compile',a+['Build.java']),('batch',b+['-inputfile','Build.class','-batchlog','batch.log'])]:
                if hashlib.sha256(source(p)).hexdigest()!=sha: raise ValueError("source changed")
                save(p,phase,sha256=sha)
                proc=subprocess.Popen(cmd,cwd=p,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,shell=False)
                save(p,phase,pid=proc.pid,sha256=sha)
                rc=proc.wait()
                if rc or not (p/'Build.class').is_file():
                    save(p,'failed',phase=phase,returncode=rc,sha256=sha)
                    return
        ok=(p/'result.mph').is_file() and (p/'result.mph').stat().st_size>0
        save(p,'needs_validation' if ok else 'missing_mph',sha256=sha)
    except Exception as exc:
        save(p,'error',error=str(exc),sha256=sha)
    finally:
        lock.release()
@mcp.tool()
def submit(job:str,sha256:str)->dict:
    """Compile and execute a trusted Java model on this computer. Only submit reviewed project code. Async. Do not retry without checking logs."""
    p=directory(job)
    if hashlib.sha256(source(p)).hexdigest()!=sha256: raise ValueError('hash mismatch')
    if not preflight()['found']: raise ValueError('configure COMSOL63_HOME')
    if not lock.acquire(False): raise ValueError('busy')
    try:
        if any(f.name!='Build.java' for f in p.iterdir()): raise ValueError('job directory must contain only Build.java before submission')
        with (p/'submitted.sha256').open('x') as f: f.write(sha256)
        save(p,'queued',sha256=sha256)
        threading.Thread(target=work,args=(p,sha256),daemon=True).start()
    except Exception:
        lock.release()
        raise
    return dict(job=job,state='submitted')
@mcp.tool()
def status(job:str)->dict:
    """Get stage, tails of COMSOL logs and output sizes for one job."""
    p=directory(job)
    return dict(job=job,state=tail(p/'state.json'),console=tail(p/'console.log'),batch=tail(p/'batch.log'),files={f.name:f.stat().st_size for f in list(p.iterdir())[:64] if f.is_file() and f.resolve()==f})
if __name__=='__main__':mcp.run(transport='stdio')
