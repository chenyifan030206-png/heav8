from pathlib import Path
from hashlib import sha256
import sys,re
job,step,dz,h,end=sys.argv[1:6]
mode=sys.argv[6] if len(sys.argv)>6 else "base"
assert mode in ["base","flux","dark","mix","mixdark","proj","projdark","wet","wetdark"]
assert re.fullmatch(r'LF[0-9]{2}',job)
base=Path('../../jobs/FS15/Build.java').read_bytes()
assert sha256(base).hexdigest()=='c874ba5ed1deaa0f1ba90d19a78e76bf87b7c508a3fea8efc7552c731c047547'
s=base.decode()
s=s[:s.index(' c.physics().create("spf"')]+Path('flow.java.in' if mode=='base' else 'wet.java.in' if mode.startswith('wet') else ('project.java.in' if mode.startswith('proj') else 'flux.java.in')).read_text()+'\n'+s[s.index(' c.physics().create("ht"'):]
cut=Path('../Flow03/cut.java.in').read_text().split(' m.param().set("cutK"')[0]
s=s.replace(' c.mesh().create("mesh1");',cut+' c.mesh().create("mesh1");')
s=s.replace('0.26[mm]+0.55',h+'[mm]+0.55')
if dz=='50':s=s.replace('0,0.025,0.05,0.0825,0.115','0,0.05,0.115')
else: assert dz=='25'
s=s.replace('0.001[s]',step+'[s]').replace('range(0,0.002,0.12)','range(0,0.002,'+end+')')
s=s.replace('{"comp1_p","500"},{"comp1_T","1500"},{"comp1_u","0.1"}','{"comp1_pL","1"},{"comp1_T","1500"},{"comp1_aL","1"},{"comp1_bL","1"},{"comp1_cL","1"},{"comp1_kL","1"}')
s=s.replace('"spf.U"','"speedL"').replace('"Z/1[mm]"}','"Z/1[mm]","aL","bL","cL","pL","kL"}')
if mode.startswith(('mix','proj','wet')):
    s=re.sub(r' v0.set\("gA",.*?;',' v0.set("gA","cPow");',s)
    s=s.replace(' c.mesh().create("mesh1");',Path('tracer.java.in' if mode.startswith('mix') else 'wet_tracer.java.in' if mode.startswith('wet') else 'project_tracer.java.in').read_text()+' c.mesh().create("mesh1");')
    s=s.replace('{"comp1_kL","1"}','{"comp1_kL","1"},{"comp1_cPow","1"}')
if mode.endswith('dark'):s=s.replace('{"Pabs","576[W]"}','{"Pabs","0[W]"}')
assert 'v0.set("hMob","hb");' in s and 'ctVol' in cut
d=Path('../../jobs')/job
d.mkdir()
f=d/'Build.java'
f.write_bytes(s.encode())
print(sha256(f.read_bytes()).hexdigest())
