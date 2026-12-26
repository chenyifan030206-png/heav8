from pathlib import Path
import shutil
old=Path('../Flow02')
for f in ['harvest.py','metrics.py','interface.py','interfaces.py','compare.py','depth.py','section.py','render.py','audit_outputs.py','steps.py','ledger.py','sync.ps1','check_sync.py','manifest.py']:
    s=(old/f).read_text(encoding='utf-8-sig')
    if f in ('sync.ps1','check_sync.py','manifest.py','steps.py','ledger.py','audit_outputs.py'):
        s=s.replace('FS','CT').replace('Build_CT.mph','Build_FS.mph').replace('Flow02','Flow03').replace('flow02','flow03').replace('audit_leak.py,reference.json,old_diagnostics.csv','build.py,cut.java.in')
        if f=='steps.py':s=s.split('for job,ref in')[0]
    if f=='metrics.py':s=s.replace("job.endswith(\"off\")","job.endswith(\"off\")")
    Path(f).write_text(s,encoding='utf8')
for f in ['FS15.npz','FS15.csv','FS15_checks.csv','FS15_interface.csv']:
    shutil.copyfile(old/f,f)
shutil.copyfile('../Flow01/verify_read.py','verify_read.py')

