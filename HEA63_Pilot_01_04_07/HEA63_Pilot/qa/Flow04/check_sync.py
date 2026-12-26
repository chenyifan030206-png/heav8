import subprocess,sys,hashlib
from pathlib import Path
ref=sys.argv[1];cwd=Path.cwd();project=cwd.parents[1]
def git(*a):return subprocess.check_output(['git',*a])
files=[]
for p in cwd.glob('*'):
    if p.is_file() and not p.name.startswith(('temp_','preview')):files.append(p)
for d in (project/'jobs').glob('LF*'):
    for p in d.glob('*'):
        if p.is_file() and (p.name in ['result.mph','Build.java','state.json','console.log','batch.log','submitted.sha256'] or p.match('patch*.mph') or (p.name.startswith('Build_') and p.suffix=='.mph' and not (d/'result.mph').exists())):files.append(p)
repo=Path(git('rev-parse','--show-toplevel').decode().strip())
tree={p.split(b'\t')[1].decode():p.split(b'\t')[0].split()[2].decode() for p in git('ls-tree','--full-tree','-r','-z',ref).split(b'\x00') if p}
total=0
for p in files:
    name=p.relative_to(repo).as_posix()
    raw=p.read_bytes();total+=len(raw)
    obj=hashlib.sha1(('blob %i'%len(raw)).encode()+b'\x00'+raw).hexdigest()
    assert obj==tree.get(name),(name,obj,tree.get(name))
assert git('ls-remote','origin','refs/heads/codex/flow04').split()[0].decode()==ref
print(len(files),'verified, bytes',total,'commit',ref)

