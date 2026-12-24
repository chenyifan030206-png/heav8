from pathlib import Path
import hashlib
files=Path('manifest.sha256').read_text(encoding='utf8').splitlines()
for line in files:
    key,name=line.split('  ',1)
    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=key:raise ValueError(name)
print(len(files),'files OK')
