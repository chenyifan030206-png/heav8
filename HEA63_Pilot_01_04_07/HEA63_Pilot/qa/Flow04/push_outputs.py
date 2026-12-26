from pathlib import Path
import os,uuid,subprocess,sys,hashlib,time
root=Path.cwd()
base='refs/heads/codex/flow04'
env=dict(os.environ,GIT_INDEX_FILE=str(Path(os.environ['TEMP'])/(str(uuid.uuid4())+'.index')))
def g(*args):return subprocess.check_output(['git','-c','core.autocrlf=false',*args],env=env).decode().strip()
def remote():
 for j in range(10):
  try:return g('ls-remote','origin',base).split()[0]
  except subprocess.CalledProcessError:time.sleep(5)
 raise RuntimeError("remote temporarily unavailable")
parent=remote()
print('start',parent,flush=True)
def push(paths,label):
 global parent
 g('read-tree',parent)
 g('add','-f','--',*[str(p.absolute())for p in paths])
 diff=g('diff','--cached','--name-only',parent)
 if not diff:return
 for line in diff.splitlines():
    assert line.startswith(('HEA63_Pilot_01_04_07/HEA63_Pilot/jobs/LF','HEA63_Pilot_01_04_07/HEA63_Pilot/qa/Flow04/')),line
 tree=g('write-tree')
 new=g('commit-tree',tree,'-p',parent,'-m','Single-track '+label+' HOLD')
 for i in range(8):
    try:g('-c','http.postBuffer=268435456','push','origin',new+':'+base)
    except subprocess.CalledProcessError:pass
    ref=remote()
    if ref==new:break
    if ref!=parent:raise RuntimeError(ref)
    time.sleep(4)
 assert ref==new
 parent=new
 print('verified',label,new,flush=True)
import json
keep=[p for p in Path('.').glob('*') if p.is_file() and not p.name.startswith(('temp_','preview','SHA256SUMS','README.md'))]
for p in sorted(keep):
 if p.suffix=='.npz':push([p],p.name)
for ext in ['.mp4','.png']:
 push([p for p in keep if p.suffix==ext],ext)
push([p for p in keep if p.suffix not in ['.npz','.mp4','.png']],'diagnostics')
print('end',parent,flush=True)
