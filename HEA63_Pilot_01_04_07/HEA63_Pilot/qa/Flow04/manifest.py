from pathlib import Path
import hashlib, re
root=Path('../../jobs')
files=[]
for p in Path('.').glob('*'):
    if p.is_file() and not p.name.startswith(('preview','temp_','SHA256SUMS')):files.append(p)
for d in root.glob('LF[0-9][0-9]*'):
    for p in d.glob('*'):
        if p.is_file() and (p.name in ['result.mph','Build.java','state.json','console.log','batch.log','submitted.sha256'] or p.match('patch*.mph') or (p.name.startswith('Build_') and p.suffix=='.mph' and not (d/'result.mph').exists())):files.append(p)
lines=[hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.as_posix() for p in sorted(files)]
Path('SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
for link in re.findall(r'\]\(([^)]+)\)',Path('README.md').read_text(encoding='utf8')):
    if not link.startswith("https://"):assert Path(link).exists(),link
print(len(lines),'files, report links checked')


