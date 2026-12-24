from pathlib import Path
import hashlib,sys
for folder in ['qa/FV2_01','qa/HX_01']:
 p=Path(folder)
 with (p/'validation.sha256').open('x',encoding='utf8') as f:
    for a in sorted(p.rglob('*')):
        if a.is_file() and a.name!='validation.sha256' and not set(a.parts)&{'deps','mpl','__pycache__'}:
            print(hashlib.sha256(a.read_bytes()).hexdigest(),a.relative_to(p).as_posix(),sep='  ',file=f)
 for line in (p/'validation.sha256').read_text().splitlines():
    sha,file=line.split('  ',1)
    assert hashlib.sha256((p/file).read_bytes()).hexdigest()==sha
 print(p,len((p/'validation.sha256').read_text().splitlines()))
