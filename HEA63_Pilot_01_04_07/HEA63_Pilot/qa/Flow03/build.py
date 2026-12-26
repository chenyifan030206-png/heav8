from pathlib import Path
import sys,hashlib
name,step,layer,h,K=sys.argv[1:6]
base=Path('../../jobs/FS15/Build.java').read_bytes()
assert hashlib.sha256(base).hexdigest()=='c874ba5ed1deaa0f1ba90d19a78e76bf87b7c508a3fea8efc7552c731c047547'
s=base.decode()
new=Path('cut.java.in').read_text(encoding='utf-8-sig').replace('@K@',K)
s=s.replace(' c.mesh().create("mesh1");',new+'\n c.mesh().create("mesh1");')
s=s.replace('0.001[s]',step+'[s]').replace('0.26[mm]+0.55',h+'[mm]+0.55')
if layer=='50':s=s.replace('0,0.025,0.05,0.0825,0.115','0,0.05,0.115')
else:assert layer=='25'
assert 'cutTrace' in s and 'v0.set("hMob","hb")' in s and s.count('pTable(m,')==8
out=Path('../../jobs')/name;out.mkdir()
(out/'Build.java').write_bytes(s.encode())
print(hashlib.sha256(s.encode()).hexdigest())

