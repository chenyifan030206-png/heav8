from pathlib import Path
for k in ('manifest.py','check_sync.py','sync.ps1'):
 p=Path(k)
 s=p.read_text().replace("or (p.name.startswith('Build_')","or p.match('patch*.mph') or (p.name.startswith('Build_')").replace(" -or ($file.Name -like 'Build*.mph'"," -or $file.Name -like 'patch*.mph' -or ($file.Name -like 'Build*.mph'")
 p.write_text(s)
